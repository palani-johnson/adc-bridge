"""Display controller for the ADC bridge, rev B (MicroPython on a Raspberry Pi Pico).

State machine, run at 10 Hz from main.py:

  OFF --host +5 V appears / sync appears / button--> SETTLING --settled--> STANDBY
   ^                                                                        |  ^
   |                                               H sync inside the window |  | sync lost: soft-off
   |                                                                        v  |
   +--- OFF_AFTER_S without sync, or host +5 V gone ----------------- WAKING --> ACTIVE
                                                                          |
                                                          no ACK at all   v
                                                                        FAULT (retry later)
  Either button toggles: on -> soft-off, 24 V cut, HELD_OFF; HELD_OFF/OFF -> power up again.

The wake is DDC/CI Set VCP 0xD6 = 0x01 written blind to 0x37 on the display's DDC pins. The
display gives no confirmation, so every attempt sends all WAKE_RETRIES writes.
"""

import time

import config as cfg
import ddcci
import machine
from syncmeter import HsyncMeter, VsyncCounter

OFF, SETTLING, STANDBY, WAKING, ACTIVE, HELD_OFF, FAULT = range(7)
NAMES = ("OFF", "SETTLING", "STANDBY", "WAKING", "ACTIVE", "HELD_OFF", "FAULT")
EDID_ADDR = 0x50


# ticks_ms() wraps (every 2**30 ms, ~12.4 days, on the RP2040) and is only meaningful through
# ticks_diff(), so seconds since boot are accumulated from the differences instead.
_ticks_last = time.ticks_ms()
_elapsed_ms = 0


def now_s():
  global _ticks_last, _elapsed_ms
  t = time.ticks_ms()
  _elapsed_ms += time.ticks_diff(t, _ticks_last)
  _ticks_last = t
  return _elapsed_ms / 1000.0


def log(*args):
  print("[%9.1f]" % now_s(), *args)


class Bridge:
  def __init__(self, wdt=None):
    P = machine.Pin
    self.wdt = wdt
    self.mon_en = P(cfg.PIN_MON_EN, P.OUT, value=0)
    self.led_a = P(cfg.PIN_LED_A, P.OUT, value=0)
    self.led_b = P(cfg.PIN_LED_B, P.OUT, value=0)
    self.softpwr = P(cfg.PIN_SOFTPWR, P.IN)  # external 10k pull-up
    self.btn = P(cfg.PIN_BTN, P.IN, P.PULL_UP)
    self.i2c_mon = machine.I2C(1, sda=P(cfg.PIN_MON_SDA), scl=P(cfg.PIN_MON_SCL), freq=50000)
    self.adc_vin = machine.ADC(cfg.ADC_VIN)
    self.adc_host = machine.ADC(cfg.ADC_HOST_5V)
    self.hsync = HsyncMeter(cfg.PIN_HSYNC)
    self.vsync = VsyncCounter(cfg.PIN_VSYNC)
    self.state = OFF
    self.t_state = now_s()
    self.t_seen = 0.0
    self.hk = 0.0
    self.vhz = 0.0
    self.attempt = 0
    self.acks = 0
    self.t_next = 0.0
    self.soft_off_sent = False
    self.host_was = False
    self.host_seen = False
    self.t_host_gone = None
    self.front_held = 0
    self.btn_held = 0
    self.tick = 0

  # ------------------------------------------------------------- measurements
  def volts(self, adc, scale):
    return adc.read_u16() * 3.3 / 65535 * scale

  def vin(self):
    return self.volts(self.adc_vin, cfg.VIN_SCALE)

  def host_volts(self):
    return self.volts(self.adc_host, cfg.HOST_5V_SCALE)

  def host_on(self):
    return self.host_volts() > cfg.HOST_5V_MIN_V

  def feed(self):
    if self.wdt:
      self.wdt.feed()

  def sleep_ms(self, ms):
    while ms > 0:
      step = min(ms, 500)
      time.sleep_ms(step)
      ms -= step
      self.feed()

  # ------------------------------------------------------------- display DDC
  def ddcci_write(self, payload):
    """Short writes with retries: the bus is shared with the PC's DP-to-VGA dongle."""
    for _ in range(3):
      try:
        self.i2c_mon.writeto(ddcci.DDCCI_ADDR, payload)
        return True
      except OSError:
        self.sleep_ms(60)
    return False

  def send_wake(self):
    ok = self.ddcci_write(ddcci.power_on())
    log(
      "wake %d/%d: VCP D6=01" % (self.attempt, cfg.WAKE_RETRIES),
      "sent" if ok else "NACK",
      "H=%.2f kHz" % self.hk,
    )
    return ok

  def send_soft_off(self):
    ok = self.ddcci_write(ddcci.power_off_soft())
    log("soft off: VCP D6=04", "sent" if ok else "NACK")
    return ok

  def read_edid(self):
    """The display's own EDID over DDC (needs 24 V on), or None."""
    for _ in range(3):
      try:
        return bytes(self.i2c_mon.readfrom_mem(EDID_ADDR, 0, 128))
      except OSError:
        self.sleep_ms(100)
    return None

  def show_edid(self):
    import edid

    raw = self.read_edid()
    if raw is None:
      print("display did not answer at 0x50 (is it powered?)")
      return None
    print("\n".join(edid.describe(raw)))
    return raw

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

  def power_up(self):
    self.power(True)
    self.soft_off_sent = False
    self.goto(SETTLING)

  def shut_down(self, state):
    """Soft-off (if the display is powered), cut 24 V."""
    if self.mon_en.value() and self.state in (WAKING, ACTIVE, FAULT):
      self.send_soft_off()
    self.power(False)
    self.goto(state)

  def start_wake(self):
    self.attempt, self.acks, self.t_next = 0, 0, now_s()
    self.soft_off_sent = False
    self.goto(WAKING)

  # ------------------------------------------------------------- buttons
  def press(self, pin, held_attr):
    """Returns 'short', 'long' or None; call at 10 Hz."""
    held = getattr(self, held_attr)
    long_ticks = int(cfg.LONG_PRESS_S * 10)
    if pin.value() == 0:
      setattr(self, held_attr, held + 1)
      return "long" if held + 1 == long_ticks else None
    setattr(self, held_attr, 0)
    return "short" if 0 < held < long_ticks else None

  # ------------------------------------------------------------- LEDs
  def leds(self, present, in_range):
    t = self.tick
    s = self.state
    self.led_a.value(1 if s == ACTIVE else (1 if s == STANDBY and t % 20 < 2 else 0))
    if s == FAULT:
      self.led_b.value(1 if t % 4 < 2 else 0)
    elif s in (SETTLING, WAKING):
      self.led_b.value(1 if t % 10 < 5 else 0)
    elif s == STANDBY and present and not in_range:
      self.led_b.value(1 if t % 10 in (0, 2) else 0)  # double blink: unsupported mode
    else:
      self.led_b.value(0)

  # ------------------------------------------------------------- main loop
  def boot(self):
    host = self.host_on()
    log(
      "ADC bridge rev B starting, VIN=%.1f V, host +5 V %s" % (self.vin(), "on" if host else "off")
    )
    self.host_was = self.host_seen = host
    self.t_seen = -cfg.SIGNAL_LOSS_S - 1
    if host:
      self.power_up()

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

    # host +5 V (VGA pin 9): rising edge powers the display, a lasting loss cuts it
    host = self.host_on()
    host_rose = host and not self.host_was
    self.host_was = host
    if host:
      self.host_seen = True
      self.t_host_gone = None
    elif self.host_seen and self.t_host_gone is None:
      self.t_host_gone = t
    if (
      cfg.HOST_LOSS_S
      and self.t_host_gone is not None
      and t - self.t_host_gone >= cfg.HOST_LOSS_S
      and self.mon_en.value()
    ):
      log("host +5 V gone")
      self.shut_down(OFF)

    for which in (self.press(self.softpwr, "front_held"), self.press(self.btn, "btn_held")):
      if which == "long":
        log("long press (no action)")
      elif which == "short":
        if self.mon_en.value():
          self.shut_down(HELD_OFF)
        else:
          self.power_up()
        return self.leds(present, in_range)

    s = self.state
    if s == OFF:
      if host_rose or present:
        self.power_up()
    elif s == HELD_OFF:
      if host_rose:
        self.power_up()
    elif s == SETTLING:
      if elapsed >= cfg.POWER_SETTLE_S:
        self.goto(STANDBY)
    elif s == STANDBY:
      if in_range:
        self.start_wake()
      elif cfg.OFF_AFTER_S and t - self.t_seen >= cfg.OFF_AFTER_S and elapsed >= cfg.OFF_AFTER_S:
        log("no video for %d s" % cfg.OFF_AFTER_S)
        self.shut_down(OFF)
    elif s == WAKING:
      if lost:
        self.lose_signal()
      elif present and not in_range:
        self.goto(STANDBY)  # host switched to a mode the CRT cannot sync
      elif self.attempt >= cfg.WAKE_RETRIES:
        self.goto(ACTIVE if self.acks else FAULT)
      elif in_range and t >= self.t_next:
        self.attempt += 1
        if self.send_wake():
          self.acks += 1
        self.t_next = t + cfg.WAKE_SPACING_S
    elif s == ACTIVE:
      if lost:
        self.lose_signal()
      elif present and not in_range:
        self.goto(STANDBY)
    elif s == FAULT:
      if lost:
        self.goto(STANDBY)
      elif elapsed >= cfg.FAULT_RETRY_S and in_range:
        self.start_wake()
    self.leds(present, in_range)

  def lose_signal(self):
    if not self.soft_off_sent:
      self.send_soft_off()
      self.soft_off_sent = True
    self.goto(STANDBY)

  def status(self):
    print(
      "state %s  H %.2f kHz  V %.1f Hz  VIN %.1f V  host +5 V %.2f V  display %s  wakes %d/%d"
      % (
        NAMES[self.state],
        self.hk,
        self.vhz,
        self.vin(),
        self.host_volts(),
        "ON" if self.mon_en.value() else "off",
        self.acks,
        self.attempt,
      )
    )

  def run(self):
    self.boot()
    while True:
      self.step()
      self.feed()
      time.sleep_ms(100)
