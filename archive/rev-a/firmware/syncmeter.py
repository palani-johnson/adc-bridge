"""Horizontal-sync frequency meter using an RP2040 PWM slice as an edge counter.

GPIO7 is channel B of PWM slice 3. With DIVMODE = rising edge of B, the slice counter
advances once per HSYNC edge, so counts over a gate time give the frequency directly.
Register map: RP2040 datasheet, PWM chapter (base 0x40050000, 0x14 bytes per slice).
"""
import machine
import time

PWM_BASE = 0x40050000
EN_REG = PWM_BASE + 0xA0
DIVMODE_RISE = 2


class HsyncMeter:
  def __init__(self, gpio):
    if gpio & 1 == 0:
      raise ValueError("HSYNC must be on an odd GPIO (PWM channel B)")
    self.slice = (gpio >> 1) & 7
    base = PWM_BASE + 0x14 * self.slice
    self.csr, self.div, self.ctr, self.top = base, base + 0x04, base + 0x08, base + 0x10
    machine.Pin(gpio, machine.Pin.ALT, alt=machine.Pin.ALT_PWM)
    machine.mem32[self.csr] = 0
    machine.mem32[self.div] = 1 << 4      # integer divider 1
    machine.mem32[self.top] = 0xFFFF
    machine.mem32[self.ctr] = 0
    machine.mem32[self.csr] = (DIVMODE_RISE << 4) | 1
    self.last = 0
    self.t_last = time.ticks_us()

  def khz(self):
    """Average edge rate since the previous call, in kHz. Call at least every 0.5 s."""
    now = time.ticks_us()
    c = machine.mem32[self.ctr] & 0xFFFF
    dt = time.ticks_diff(now, self.t_last)
    n = (c - self.last) & 0xFFFF
    self.last, self.t_last = c, now
    if dt <= 0:
      return 0.0
    return n * 1000.0 / dt


class VsyncCounter:
  def __init__(self, gpio):
    self.n = 0
    self.t_last = time.ticks_ms()
    self.pin = machine.Pin(gpio, machine.Pin.IN)
    self.pin.irq(trigger=machine.Pin.IRQ_RISING, handler=self._edge)

  def _edge(self, _):
    self.n += 1

  def hz(self):
    now = time.ticks_ms()
    dt = time.ticks_diff(now, self.t_last)
    n, self.n = self.n, 0
    self.t_last = now
    return n * 1000.0 / dt if dt > 0 else 0.0
