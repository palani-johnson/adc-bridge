import importlib
import os
import sys

HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(HERE, "..", "firmware"))
sys.path.insert(0, HERE)

import ddcci  # noqa: E402
import edid  # noqa: E402
import fake_machine  # noqa: E402


# ---------------------------------------------------------------- DDC/CI
def test_wake_packet_bytes():
  # 0x6E^0x51^0x84^0x03^0xD6^0x00^0x01 = 0x6F
  assert ddcci.power_on() == bytes([0x51, 0x84, 0x03, 0xD6, 0x00, 0x01, 0x6F])


def test_soft_off_packet_bytes():
  assert ddcci.power_off_soft() == bytes([0x51, 0x84, 0x03, 0xD6, 0x00, 0x04, 0x6A])


def test_checksum_closes_to_zero():
  for code, value in ((0x10, 50), (0xD6, 1), (0x12, 0x1234)):
    pkt = ddcci.set_vcp(code, value)
    x = ddcci.DEST_WRITE
    for b in pkt:
      x ^= b
    assert x == 0


# ---------------------------------------------------------------- EDID
def test_fallback_is_valid_and_in_window():
  e = edid.fallback()
  assert edid.header_ok(e) and edid.checksum_ok(e)
  t1 = edid.parse_dtd(e[54:72])
  t2 = edid.parse_dtd(e[72:90])
  assert (t1["hact"], t1["vact"]) == (1600, 1200)
  assert abs(t1["hfreq_khz"] - 81.25) < 0.01 and abs(t1["vfreq_hz"] - 65.0) < 0.01
  assert (t2["hact"], t2["vact"]) == (1280, 1024)
  assert abs(t2["hfreq_khz"] - 79.976) < 0.01 and abs(t2["vfreq_hz"] - 75.025) < 0.01
  assert edid.in_window(t1) and edid.in_window(t2)
  assert e[126] == 0


def _messy_edid():
  e = bytearray(edid.fallback())
  e[0x23] = 0xFF                                    # every old established mode
  e[0x26:0x28] = edid.encode_std(1024, 768, 60)     # 48 kHz: must go
  # DTD1 = 1024x768@60 (65 MHz, 48.4 kHz): must be dropped; DTD2 stays 1280x1024@75
  e[54:72] = edid.build_dtd(("1024x768@60", 65000, 1024, 320, 24, 136, 768, 38, 3, 6))
  e[126] = 1
  edid.fix_checksum(e)
  return bytes(e) + bytes(128)


def test_sanitize_drops_out_of_window_modes():
  out, report = edid.sanitize(_messy_edid())
  assert out is not None and edid.checksum_ok(out)
  assert out[0x23] == 0 and out[0x24] == 0x01 and out[0x25] == 0
  first = edid.parse_dtd(out[54:72])
  assert (first["hact"], first["vact"]) == (1280, 1024)       # promoted to preferred
  for i in range(4):
    t = edid.parse_dtd(out[54 + 18 * i:72 + 18 * i])
    assert t is None or edid.in_window(t)
  assert out[126] == 0
  assert any("dropped DTD 1024x768" in r for r in report)
  assert any("dropped standard 1024x768@60" in r for r in report)


def test_sanitize_rejects_garbage():
  out, _ = edid.sanitize(bytes(128))
  assert out is None


def test_sanitize_without_usable_timing_falls_back():
  e = bytearray(edid.fallback())
  e[54:72] = edid.build_dtd(("640x480@60", 25175, 640, 160, 16, 96, 480, 45, 10, 2))
  e[72:90] = edid.dummy_descriptor()
  edid.fix_checksum(e)
  out, report = edid.sanitize(e)
  assert out is None and "no usable detailed timing left" in report


# ---------------------------------------------------------------- state machine
def make_bridge(display_edid=True):
  utime = fake_machine.install()
  B = fake_machine.B.__class__()
  fake_machine.B = B
  sys.modules["time"] = utime
  for mod in ("config", "bridge"):
    sys.modules.pop(mod, None)
  import bridge
  importlib.reload(bridge)
  B.edid = edid.fallback() if display_edid else None
  return bridge, B


def run(br, B, seconds):
  for _ in range(int(seconds * 10)):
    br.step()
    sys.modules["time"].sleep_ms(100)


def test_boot_writes_edid_and_wakes_on_sync():
  bridge_mod, B = make_bridge()
  br = bridge_mod.Bridge()
  br.boot()
  assert bytes(B.eeprom[:128]) == bytes(edid.fallback())   # sanitised copy of the display EDID
  assert B.pins[6] == 1                                     # write protect restored
  assert B.pins[10] == 0                                    # hot-plug released
  assert br.state == bridge_mod.NO_SIGNAL
  B.hsync_khz = 80.0
  run(br, B, 5)
  assert B.display_on
  assert br.state == bridge_mod.ACTIVE
  assert B.wake_writes[0] == ddcci.power_on()


def test_retries_until_display_obeys():
  bridge_mod, B = make_bridge()
  B.wake_needs = 3
  br = bridge_mod.Bridge()
  br.boot()
  B.hsync_khz = 80.0
  run(br, B, 15)
  assert br.state == bridge_mod.ACTIVE
  assert len(B.wake_writes) == 3


def test_no_wake_for_unsupported_mode():
  bridge_mod, B = make_bridge()
  br = bridge_mod.Bridge()
  br.boot()
  B.hsync_khz = 48.4          # 1024x768@60
  run(br, B, 10)
  assert not B.wake_writes
  assert br.state == bridge_mod.WAKING


def test_power_cut_after_idle_and_rewake():
  bridge_mod, B = make_bridge()
  import config
  config.OFF_AFTER_S = 60
  br = bridge_mod.Bridge()
  br.boot()
  B.hsync_khz = 80.0
  run(br, B, 5)
  assert br.state == bridge_mod.ACTIVE
  B.hsync_khz = 0.0
  B.display_on = False        # host asleep: the CRT drops to standby by itself
  run(br, B, 65)
  assert br.state == bridge_mod.OFF and B.pins[9] == 0
  B.hsync_khz = 80.0
  run(br, B, 8)
  assert br.state == bridge_mod.ACTIVE and B.pins[9] == 1


def test_front_button_toggles():
  bridge_mod, B = make_bridge()
  br = bridge_mod.Bridge()
  br.boot()
  B.hsync_khz = 80.0
  run(br, B, 5)
  B.pins[11] = 0
  run(br, B, 0.3)
  B.pins[11] = 1
  run(br, B, 0.3)
  assert br.state == bridge_mod.HELD_OFF and not B.display_on
  B.pins[11] = 0
  run(br, B, 0.3)
  B.pins[11] = 1
  run(br, B, 4)
  assert br.state == bridge_mod.ACTIVE and B.display_on


def test_display_without_edid_gets_fallback():
  bridge_mod, B = make_bridge(display_edid=False)
  br = bridge_mod.Bridge()
  br.boot()
  assert bytes(B.eeprom[:128]) == bytes(edid.fallback())


# ---------------------------------------------------------------- experimental modes
I_MODE = ("1920x2160i@71", 202000, 1920, 605, 40, 176, 1080, 45, 2, 4, True)
P_MODE = ("1440x1080@71", 151600, 1440, 455, 32, 152, 1080, 45, 1, 3, False)


def _dtds(e):
  return [t for t in (edid.parse_dtd(e[54 + 18 * i:72 + 18 * i]) for i in range(4)) if t]


def test_interlaced_rejected_by_default():
  edid.configure()
  t = edid.parse_dtd(edid.build_dtd(I_MODE))
  assert t["interlaced"] and not edid.in_window(t)


def test_extra_modes_added_when_allowed():
  try:
    edid.configure(True, 205, (I_MODE, P_MODE))
    out, report = edid.sanitize(edid.fallback())
    assert out is not None and edid.checksum_ok(out)
    d = _dtds(out)
    assert (d[0]["hact"], d[0]["vact"]) == (1600, 1200)         # preferred mode unchanged
    assert (d[1]["hact"], d[1]["vact"], d[1]["interlaced"]) == (1920, 1080, True)
    assert (d[2]["hact"], d[2]["vact"]) == (1440, 1080)
    assert len(d) == 3 and out[108 + 3] == 0xFD                   # slot 4 is the range limits
    assert out[108 + 9] == 21                                     # range pclk 210 MHz
    assert out[0x24] & 0x01                                      # 1280x1024@75 still offered
    assert any("added extra mode 1920x2160i" in r for r in report)
  finally:
    edid.configure()


def test_interlaced_extra_skipped_without_flag():
  try:
    edid.configure(False, 205, (I_MODE,))
    out, report = edid.sanitize(edid.fallback())
    assert all(not t["interlaced"] for t in _dtds(out))
    assert any("skipped extra mode 1920x2160i" in r for r in report)
  finally:
    edid.configure()


def test_wake_works_in_interlaced_mode():
  bridge_mod, B = make_bridge()
  br = bridge_mod.Bridge()
  br.boot()
  B.hsync_khz = 80.0          # 1920x2160i@71 runs at the same 80 kHz line rate
  run(br, B, 5)
  assert br.state == bridge_mod.ACTIVE and B.display_on
