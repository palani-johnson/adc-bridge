"""Display controller for the ADC bridge (MicroPython on RP2040).

State machine, run at 10 Hz from main.py:

  OFF --sync appears--> SETTLING --display ACKs I2C--> WAKING --current rises--> ACTIVE
   ^                                                     |  ^                      |
   |                                          retries out|  |sync returns          |sync lost
   |                                                     v  |                      v
   +------------- OFF_AFTER_S with no sync ------------ FAULT / NO_SIGNAL <--------+

The wake is DDC/CI Set VCP 0xD6 = 0x01 written blind to 0x37 on the display's DDC pins.
"""
import machine
import time

import config as cfg
import ddcci
import edid
from syncmeter import HsyncMeter, VsyncCounter

OFF, SETTLING, WAKING, ACTIVE, NO_SIGNAL, HELD_OFF, FAULT = range(7)
NAMES = ("OFF", "SETTLING", "WAKING", "ACTIVE", "NO_SIGNAL", "HELD_OFF", "FAULT")
EE_ADDR = 0x50
EDID_ADDR = 0x50


def now_s():
  return time.ticks_ms() / 1000.0


def log(*args):
  print("[%9.1f]" % now_s(), *args)


class Bridge:
  def __init__(self, wdt=None):
    P = machine.Pin
    self.wdt = wdt
    self.mon_en = P(cfg.PIN_MON_EN, P.OUT, value=0)
    self.hpd_low = P(cfg.PIN_HPD_FORCE_LOW, P.OUT, value=0)
    self.ee_wp = P(cfg.PIN_EE_WP, P.OUT, value=1)
    self.pc_pwr = P(cfg.PIN_PC_PWR, P.OUT, value=0)
    self.led_a = P(cfg.PIN_LED_A, P.OUT, value=0)
    self.led_b = P(cfg.PIN_LED_B, P.OUT, value=0)
    self.softpwr = P(cfg.PIN_SOFTPWR, P.IN)          # external 10k pull-up
    self.btn = P(cfg.PIN_BTN, P.IN, P.PULL_UP)
    self.i2c_mon = machine.I2C(1, sda=P(cfg.PIN_MON_SDA), scl=P(cfg.PIN_MON_SCL), freq=50000)
    self.i2c_a = machine.I2C(0, sda=P(cfg.PIN_BUSA_SDA), scl=P(cfg.PIN_BUSA_SCL), freq=100000)
    self.adc_led = machine.ADC(cfg.ADC_LED)
    self.adc_vin = machine.ADC(cfg.ADC_VIN)
    self.adc_vbus = machine.ADC(cfg.ADC_VBUS)
    self.adc_i = machine.ADC(cfg.ADC_ISENSE)
    self.hsync = HsyncMeter(cfg.PIN_HSYNC)
    self.vsync = VsyncCounter(cfg.PIN_VSYNC)
    self.state = OFF
    self.t_state = now_s()
    self.t_seen = 0.0
    self.hk = 0.0
    self.vhz = 0.0
    self.attempt = 0
    self.t_next = 0.0
    self.t_check = None
    self.i_idle = None
    self.i_threshold = cfg.I_ON_THRESHOLD_A
    self.front_held = 0
    self.btn_held = 0
    self.tick = 0
    self.edid_note = "not synced"
    edid.configure(getattr(cfg, "ALLOW_INTERLACED", False), getattr(cfg, "PCLK_MAX_MHZ", 180),
                   getattr(cfg, "EXTRA_MODES", ()))

  # ------------------------------------------------------------- measurements
  def volts(self, adc, scale):
    return adc.read_u16() * 3.3 / 65535 * scale

  def vin(self):
    return self.volts(self.adc_vin, cfg.VIN_SCALE)

  def amps(self):
    return self.volts(self.adc_i, cfg.AMPS_PER_VOLT)

  def led_pin_high(self):
    return self.volts(self.adc_led, cfg.LED_SCALE) > 2.5

  def host_usb(self):
    return self.volts(self.adc_vbus, cfg.VBUS_SCALE) > 4.0

  def feed(self):
    if self.wdt:
      self.wdt.feed()

  def sleep_ms(self, ms):
    while ms > 0:
      step = min(ms, 500)
      time.sleep_ms(step)
      ms -= step
      self.feed()

  # ------------------------------------------------------------- display I2C
  def probe(self, i2c, addr):
    try:
      i2c.writeto(addr, b"")
      return True
    except OSError:
      try:
        i2c.readfrom(addr, 1)
        return True
      except OSError:
        return False

  def ddcci_write(self, payload):
    for _ in range(3):
      try:
        self.i2c_mon.writeto(ddcci.DDCCI_ADDR, payload)
        return True
      except OSError:
        self.sleep_ms(60)
    return False

  def send_wake(self):
    ok = self.ddcci_write(ddcci.power_on())
    log("wake: VCP D6=01", "sent" if ok else "NACK", "H=%.2f kHz" % self.hk, "I=%.2f A" % self.amps())
    return ok

  def send_soft_off(self):
    ok = self.ddcci_write(ddcci.power_off_soft())
    log("soft off: VCP D6=04", "sent" if ok else "NACK")
    return ok

  # ------------------------------------------------------------- power
  def power(self, on):
    if bool(self.mon_en.value()) != on:
      log("display 24 V", "ON" if on else "OFF", "VIN=%.1f V" % self.vin())
    self.mon_en.value(1 if on else 0)

  def goto(self, state):
    if state != self.state:
      log(NAMES[self.state], "->", NAMES[state])
    self.state = state
    self.t_state = now_s()

  # ------------------------------------------------------------- EDID management
  def read_display_edid(self):
    for _ in range(3):
      try:
        return bytearray(self.i2c_mon.readfrom_mem(EDID_ADDR, 0, 128))
      except OSError:
        self.sleep_ms(100)
    return None

  def read_eeprom(self):
    try:
      return bytearray(self.i2c_a.readfrom_mem(EE_ADDR, 0, 128))
    except OSError:
      return None

  def write_eeprom(self, data):
    """Hold DP hot-plug low so the source stops reading EDID, write, verify, release."""
    self.hpd_low.value(1)
    self.sleep_ms(300)
    self.ee_wp.value(0)
    ok = True
    try:
      for off in range(0, 128, 8):
        self.i2c_a.writeto_mem(EE_ADDR, off, data[off:off + 8])
        for _ in range(20):                   # ACK polling, 24LC02B write cycle <= 5 ms
          time.sleep_ms(1)
          if self.probe(self.i2c_a, EE_ADDR):
            break
    except OSError as e:
      log("EEPROM write error", e)
      ok = False
    self.ee_wp.value(1)
    back = self.read_eeprom()
    ok = ok and back is not None and bytes(back) == bytes(data)
    self.sleep_ms(200)
    self.hpd_low.value(0)                      # host sees a re-plug and reads the new EDID
    log("EEPROM EDID", "written" if ok else "WRITE FAILED")
    return ok

  def sync_edid(self, force=False):
    """Display must have 24 V applied. Chooses an EDID and stores it if it differs."""
    chosen, note = None, "fallback"
    if cfg.EDID_SOURCE == "display":
      raw = self.read_display_edid()
      if raw is not None:
        chosen, report = edid.sanitize(raw)
        for line in report:
          log("edid:", line)
        if chosen is not None:
          note = "display (sanitised)"
      else:
        log("edid: display did not answer at 0x50")
    current = self.read_eeprom()
    if chosen is None:
      if current is not None and edid.header_ok(current) and edid.checksum_ok(current) and not force:
        self.edid_note = "kept existing EEPROM copy"
        log("edid: keeping existing EEPROM contents")
        return
      chosen = edid.fallback()
    if current is None or bytes(current) != bytes(chosen) or force:
      self.write_eeprom(chosen)
    self.edid_note = note
    log("edid source:", note)

  # ------------------------------------------------------------- wake confirmation
  def confirmed(self):
    i = self.amps()
    if self.i_threshold is None and self.i_idle is not None:
      self.i_threshold = self.i_idle + cfg.I_ON_MIN_DELTA_A
    if self.i_threshold is not None and i >= self.i_threshold:
      return True
    if self.led_pin_high():
      return True
    return False

  # ------------------------------------------------------------- buttons
  def front_button(self):
    """Returns 'short', 'long' or None for the display's own power button (ADC pin 13)."""
    if self.softpwr.value() == 0:
      self.front_held += 1
      if self.front_held == int(cfg.LONG_PRESS_S * 10):
        return "long"
      return None
    held, self.front_held = self.front_held, 0
    if 0 < held < int(cfg.LONG_PRESS_S * 10):
      return "short"
    return None

  def board_button(self):
    if self.btn.value() == 0:
      self.btn_held += 1
      if self.btn_held == 50:
        return "long"
      return None
    held, self.btn_held = self.btn_held, 0
    if 0 < held < 50:
      return "short"
    return None

  def pulse_pc(self):
    log("pulsing PC power switch")
    self.pc_pwr.value(1)
    time.sleep_ms(cfg.PC_PULSE_MS)
    self.pc_pwr.value(0)

  # ------------------------------------------------------------- LEDs
  def leds(self):
    t = self.tick
    s = self.state
    self.led_a.value(1 if s == ACTIVE else (1 if s in (NO_SIGNAL, HELD_OFF) and t % 20 < 2 else 0))
    if s == FAULT:
      self.led_b.value(1 if t % 4 < 2 else 0)
    elif s in (SETTLING, WAKING):
      in_range = cfg.H_MIN_KHZ <= self.hk <= cfg.H_MAX_KHZ
      if not in_range and self.hk > cfg.H_PRESENT_KHZ:
        self.led_b.value(1 if t % 10 in (0, 2) else 0)   # double blink: unsupported mode
      else:
        self.led_b.value(1 if t % 10 < 5 else 0)
    else:
      self.led_b.value(0)

  # ------------------------------------------------------------- main loop
  def boot(self):
    log("ADC bridge firmware starting, VIN=%.1f V, host USB %s" % (self.vin(), self.host_usb()))
    self.power(True)
    self.sleep_ms(int(cfg.POWER_SETTLE_S * 1000))
    t0 = now_s()
    while not self.probe(self.i2c_mon, EDID_ADDR) and now_s() - t0 < cfg.READY_TIMEOUT_S:
      self.sleep_ms(250)
    self.sync_edid()
    self.i_idle = self.amps()
    log("standby current %.2f A" % self.i_idle)
    self.goto(NO_SIGNAL)

  def step(self):
    self.tick += 1
    self.hk = self.hsync.khz()
    if self.tick % 10 == 0:
      self.vhz = self.vsync.hz()
    t = now_s()
    present = self.hk > cfg.H_PRESENT_KHZ
    in_range = cfg.H_MIN_KHZ <= self.hk <= cfg.H_MAX_KHZ
    if present:
      self.t_seen = t
    lost = t - self.t_seen > cfg.SIGNAL_LOSS_S
    elapsed = t - self.t_state

    fb = self.front_button()
    bb = self.board_button()
    if fb == "long" and cfg.BUTTON_LONG_PULSES_PC:
      self.pulse_pc()
    elif fb == "short":
      if self.state == ACTIVE:
        self.send_soft_off()
        self.goto(HELD_OFF)
      elif self.state == HELD_OFF or self.state in (OFF, NO_SIGNAL, FAULT):
        self.start_wake()
    if bb == "short":
      self.start_wake()
    elif bb == "long":
      log("re-learning EDID")
      self.power(True)
      self.sleep_ms(int(cfg.POWER_SETTLE_S * 1000))
      self.sync_edid(force=True)

    s = self.state
    if s == OFF:
      if present:
        self.start_wake()
    elif s == SETTLING:
      if elapsed >= cfg.POWER_SETTLE_S:
        if self.probe(self.i2c_mon, ddcci.DDCCI_ADDR) or self.probe(self.i2c_mon, EDID_ADDR):
          if self.i_idle is None:
            self.i_idle = self.amps()
          self.attempt, self.t_next, self.t_check = 0, t, None
          self.goto(WAKING)
        elif elapsed > cfg.READY_TIMEOUT_S:
          log("display never answered on DDC")
          self.goto(FAULT)
    elif s == WAKING:
      if lost:
        self.goto(NO_SIGNAL)
      elif not in_range:
        pass                                   # host is sending a mode the CRT cannot sync
      elif self.t_check is not None and t >= self.t_check:
        self.t_check = None
        if self.confirmed():
          log("display on, I=%.2f A" % self.amps())
          self.goto(ACTIVE)
        elif self.attempt >= cfg.WAKE_RETRIES:
          self.goto(FAULT)
        else:
          self.t_next = t + cfg.WAKE_SPACING_S
      elif self.t_check is None and t >= self.t_next:
        self.attempt += 1
        self.send_wake()
        self.t_check = t + cfg.WAKE_CONFIRM_S
    elif s == ACTIVE:
      if lost:
        self.goto(NO_SIGNAL)
    elif s == NO_SIGNAL:
      if present:
        self.start_wake()
      elif cfg.OFF_AFTER_S and elapsed >= cfg.OFF_AFTER_S and self.mon_en.value():
        self.send_soft_off()
        self.power(False)
        self.goto(OFF)
    elif s == HELD_OFF:
      if lost:
        self.goto(NO_SIGNAL)
    elif s == FAULT:
      if lost:
        self.goto(NO_SIGNAL)
      elif elapsed > 30:
        self.start_wake()
    self.leds()

  def start_wake(self):
    if not self.mon_en.value():
      self.power(True)
      self.goto(SETTLING)
    else:
      self.attempt, self.t_next, self.t_check = 0, now_s(), None
      self.goto(WAKING)

  def status(self):
    print("state %s  H %.2f kHz  V %.1f Hz  VIN %.1f V  I %.2f A  idle %s  thr %s  host USB %s  EDID %s" % (
      NAMES[self.state], self.hk, self.vhz, self.vin(), self.amps(), self.i_idle, self.i_threshold,
      self.host_usb(), self.edid_note))

  def run(self):
    self.boot()
    while True:
      self.step()
      self.feed()
      time.sleep_ms(100)
