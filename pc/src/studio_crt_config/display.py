"""The USB HID monitor controls of the display. The report ID is the VCP code."""

import time
from dataclasses import dataclass
from typing import Self

try:
  # The libusb backend in `hid` would take the device from the kernel driver.
  import hidraw as hid
except ImportError:
  import hid

VENDOR_ID = 0x05AC
PRODUCT_ID = 0x9213
EDID = 0x02
DEGAUSS = 0x01
SAVE = 0xB0
POWER = 0xD6
V_FREQ = 0xAE
POWER_STATES = {1: "on", 2: "sleep", 4: "off"}
# Each report starts with its value; all are 1 byte except these.
VALUE_BYTES = {V_FREQ: 2, EDID: 128}
# The display times out a GET_REPORT whose length is not a multiple of its 8-byte control packet. 136 also holds the EDID report.
READ_LENGTH = 136
# Requests with no gap between them sometimes time out (about 1 in 20, each after 5 s).
REQUEST_GAP = 0.02


@dataclass(frozen=True)
class Control:
  code: int
  name: str
  maximum: int


CONTROLS = (
  Control(0x12, "Contrast", 96),
  Control(0x20, "Horizontal position", 96),
  Control(0x30, "Vertical position", 96),
  Control(0x22, "Horizontal size", 96),
  Control(0x32, "Vertical size", 96),
  Control(0x24, "Pincushion", 96),
  Control(0x42, "Trapezoid (keystone)", 96),
  Control(0x40, "Parallelogram", 96),
  Control(0x44, "Rotation (tilt)", 255),
  Control(0x28, "Horizontal convergence", 255),
  Control(0x38, "Vertical convergence", 255),
)


class DisplayError(Exception):
  pass


class Display:
  """An open connection to the first Studio Display found."""

  def __init__(self) -> None:
    found = hid.enumerate(VENDOR_ID, PRODUCT_ID)
    if not found:
      raise DisplayError(
        "no Studio Display (05ac:9213) found. Is its USB connected and the display on?"
      )
    self._dev = hid.device()
    self._dev.open_path(found[0]["path"])
    self._last = 0.0

  def __enter__(self) -> Self:
    return self

  def __exit__(self, *_exc: object) -> None:
    self._dev.close()

  def _wait(self) -> None:
    time.sleep(max(0.0, self._last + REQUEST_GAP - time.monotonic()))
    self._last = time.monotonic()

  def _report(self, code: int) -> list[int]:
    self._wait()
    data = self._dev.get_feature_report(code, READ_LENGTH)
    if len(data) < 2:
      raise DisplayError(f"the display has no report {code:#04x}")
    return data

  def get(self, code: int) -> int:
    size = VALUE_BYTES.get(code, 1)
    return int.from_bytes(bytes(self._report(code)[1 : 1 + size]), "little")

  def set(self, code: int, value: int) -> None:
    data = [code, *value.to_bytes(VALUE_BYTES.get(code, 1), "little")]
    self._wait()
    if self._dev.send_feature_report(data) < 0:
      raise DisplayError(f"write of {code:#04x} failed: {self._dev.error()}")

  def edid(self) -> bytes:
    return bytes(self._report(EDID)[1 : 1 + VALUE_BYTES[EDID]])
