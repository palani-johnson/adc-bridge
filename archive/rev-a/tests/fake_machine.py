"""Minimal stand-in for MicroPython's `machine` and `time` so bridge.py runs under CPython.

A Board object holds the simulated world: sync frequency, display current, I2C devices.
"""
import sys
import types


class Board:
  def __init__(self):
    self.t_ms = 0
    self.hsync_khz = 0.0
    self.display_on = False
    self.wake_writes = []
    self.edid = None
    self.eeprom = bytearray(b"\xff" * 256)
    self.display_answers = True
    self.standby_amps = 0.3
    self.active_amps = 3.5
    self.pins = {}
    self.hsync_count = 0
    self.wake_needs = 1          # number of wake writes before the display obeys

  def amps(self):
    if not self.pins.get(9):
      return 0.0
    return self.active_amps if self.display_on else self.standby_amps


B = Board()


class Pin:
  IN, OUT, ALT, PULL_UP, IRQ_RISING, ALT_PWM = 0, 1, 2, 3, 4, 5

  def __init__(self, n, mode=0, pull=None, value=None, alt=None):
    self.n = n
    if value is not None:
      B.pins[n] = value
    elif n in (11, 15):
      B.pins.setdefault(n, 1)

  def value(self, v=None):
    if v is None:
      return B.pins.get(self.n, 0)
    B.pins[self.n] = v

  def irq(self, trigger=None, handler=None):
    pass


class I2C:
  def __init__(self, bus, sda=None, scl=None, freq=None):
    self.bus = bus

  def _powered(self):
    return bool(B.pins.get(9))

  def writeto(self, addr, data):
    if self.bus == 1:
      if not (self._powered() and B.display_answers and addr in (0x37, 0x50)):
        raise OSError(5)
      if addr == 0x37 and data:
        B.wake_writes.append(bytes(data))
        if bytes(data) == bytes([0x51, 0x84, 0x03, 0xD6, 0x00, 0x01, 0x6F]):
          if len(B.wake_writes) >= B.wake_needs:
            B.display_on = True
        elif bytes(data)[3:6] == b"\xd6\x00\x04":
          B.display_on = False
      return
    if addr != 0x50:
      raise OSError(5)

  def readfrom(self, addr, n):
    self.writeto(addr, b"")
    return bytes(n)

  def readfrom_mem(self, addr, off, n):
    if self.bus == 1:
      if not (self._powered() and B.display_answers and B.edid is not None and addr == 0x50):
        raise OSError(5)
      return bytes(B.edid[off:off + n])
    return bytes(B.eeprom[off:off + n])

  def writeto_mem(self, addr, off, data):
    if self.bus == 0 and addr == 0x50:
      if B.pins.get(6, 1):
        return                    # write-protected: silently ignored like the real part
      B.eeprom[off:off + len(data)] = data
      return
    raise OSError(5)


class ADC:
  def __init__(self, ch):
    self.ch = ch

  def read_u16(self):
    v = 0.0
    if self.ch == 27:
      v = 24.0 / 11.0
    elif self.ch == 29:
      v = B.amps() * 0.5
    elif self.ch == 28:
      v = 5.0 * 15 / 25
    return int(min(v, 3.3) / 3.3 * 65535)


class WDT:
  def __init__(self, timeout=0):
    pass

  def feed(self):
    pass


mem32 = {}

machine = types.ModuleType("machine")
machine.Pin, machine.I2C, machine.ADC, machine.WDT, machine.mem32 = Pin, I2C, ADC, WDT, mem32

utime = types.ModuleType("time")
utime.ticks_ms = lambda: B.t_ms
utime.ticks_us = lambda: B.t_ms * 1000
utime.ticks_diff = lambda a, b: a - b


def _sleep_ms(ms):
  B.t_ms += ms
  B.hsync_count += int(B.hsync_khz * ms)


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
