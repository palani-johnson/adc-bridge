"""Minimal stand-in for MicroPython's `machine` and `time` so bridge.py runs under CPython.

A Board object holds the simulated world: sync frequency, host +5 V, the display on DDC.
"""

import sys
import types

WAKE = bytes([0x51, 0x84, 0x03, 0xD6, 0x00, 0x01, 0x6F])
SOFT_OFF = bytes([0x51, 0x84, 0x03, 0xD6, 0x00, 0x04, 0x6A])


class Board:
  def __init__(self):
    self.t_ms = 0
    self.hsync_khz = 0.0
    self.host_5v = False
    self.display_on = False
    self.display_answers = True
    self.writes = []  # every DDC/CI packet the display ACKed
    self.edid = None
    self.pins = {}
    self.hsync_count = 0

  def powered(self):
    return bool(self.pins.get(9))

  def wakes(self):
    return [w for w in self.writes if w == WAKE]

  def soft_offs(self):
    return [w for w in self.writes if w == SOFT_OFF]


B = Board()


class Pin:
  IN, OUT, ALT, PULL_UP, IRQ_RISING, ALT_PWM = 0, 1, 2, 3, 4, 5

  def __init__(self, n, mode=0, pull=None, value=None, alt=None):
    self.n = n
    if value is not None:
      B.pins[n] = value
    elif n in (11, 15):
      B.pins.setdefault(n, 1)  # buttons idle high

  def value(self, v=None):
    if v is None:
      return B.pins.get(self.n, 0)
    B.pins[self.n] = v

  def irq(self, trigger=None, handler=None):
    pass


class I2C:
  def __init__(self, bus, sda=None, scl=None, freq=None):
    self.bus = bus

  def _ok(self, addr):
    return self.bus == 1 and B.powered() and B.display_answers and addr in (0x37, 0x50)

  def writeto(self, addr, data):
    if not self._ok(addr):
      raise OSError(5)
    if addr == 0x37 and data:
      B.writes.append(bytes(data))
      if bytes(data) == WAKE:
        B.display_on = True
      elif bytes(data) == SOFT_OFF:
        B.display_on = False

  def readfrom_mem(self, addr, off, n):
    if not self._ok(addr) or B.edid is None:
      raise OSError(5)
    return bytes(B.edid[off : off + n])


class ADC:
  def __init__(self, ch):
    self.ch = ch

  def read_u16(self):
    v = 0.0
    if self.ch == 27:
      v = 24.0 / 11.0
    elif self.ch == 26:
      v = 5.0 * 15 / 25 if B.host_5v else 0.0
    return int(min(v, 3.3) / 3.3 * 65535)


class WDT:
  def __init__(self, timeout=0):
    pass

  def feed(self):
    pass


mem32 = {}

machine = types.ModuleType("machine")
machine.Pin, machine.I2C, machine.ADC, machine.WDT, machine.mem32 = Pin, I2C, ADC, WDT, mem32

# Ticks wrap like MicroPython's on the RP2040: modulo 2**30, compared only through ticks_diff
TICKS_PERIOD = 1 << 30

utime = types.ModuleType("time")
utime.ticks_ms = lambda: B.t_ms % TICKS_PERIOD
utime.ticks_us = lambda: B.t_ms * 1000 % TICKS_PERIOD
utime.ticks_diff = lambda a, b: (a - b + TICKS_PERIOD // 2) % TICKS_PERIOD - TICKS_PERIOD // 2


def _sleep_ms(ms):
  B.t_ms += ms
  B.hsync_count += int(B.hsync_khz * ms)
  if not B.powered():
    B.display_on = False


utime.sleep_ms = _sleep_ms

syncmeter = types.ModuleType("syncmeter")


class HsyncMeter:
  def __init__(self, gpio):
    self.last_t = B.t_ms
    self.last_c = B.hsync_count

  def khz(self):
    dt = B.t_ms - self.last_t
    n = B.hsync_count - self.last_c
    self.last_t, self.last_c = B.t_ms, B.hsync_count
    return n / dt if dt else 0.0


class VsyncCounter:
  def __init__(self, gpio):
    pass

  def hz(self):
    return 0.0


syncmeter.HsyncMeter, syncmeter.VsyncCounter = HsyncMeter, VsyncCounter


def install():
  sys.modules["machine"] = machine
  sys.modules["syncmeter"] = syncmeter
  return utime
