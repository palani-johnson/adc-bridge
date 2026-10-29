import importlib
import sys

import ddcci
import edid
import fake_machine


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
  e[0x23] = 0xFF  # every old established mode
  e[0x26:0x28] = edid.encode_std(1024, 768, 60)  # 48 kHz: must go
  # DTD1 = 1024x768@60 (65 MHz, 48.4 kHz): must be dropped; DTD2 stays 1280x1024@75
  e[54:72] = edid.build_dtd(("1024x768@60", 65000, 1024, 320, 24, 136, 768, 38, 3, 6))
  e[126] = 1
  edid.fix_checksum(e)
  return bytes(e) + bytes(128)


def test_sanitize_drops_out_of_window_modes():
  out, report = edid.sanitize(_messy_edid())
  assert out is not None and edid.checksum_ok(out)
  assert out[0x23] == 0 and out[0x24] == 0x01 and out[0x25] == 0
  first = edid.parse_dtd(out[54:72]) or {}
  assert (first["hact"], first["vact"]) == (1280, 1024)  # promoted to preferred
  for i in range(4):
    t = edid.parse_dtd(out[54 + 18 * i : 72 + 18 * i])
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
def make_bridge():
  utime = fake_machine.install()
  B = fake_machine.B.__class__()
  fake_machine.B = B
  sys.modules["time"] = utime
  for mod in ("config", "bridge"):
    sys.modules.pop(mod, None)
  import bridge

  importlib.reload(bridge)
  import config

  return bridge, B, config


def run(br, B, seconds):
  for _ in range(int(seconds * 10)):
    br.step()
    sys.modules["time"].sleep_ms(100)


def press(br, B, pin):
  B.pins[pin] = 0
  run(br, B, 0.3)
  B.pins[pin] = 1
  run(br, B, 0.2)


def woken(bridge_mod, B, config):
  """Sync in the window, 24 V on: after settling, every wake write goes out."""
  return config.POWER_SETTLE_S + config.WAKE_SPACING_S * config.WAKE_RETRIES + 1


def test_host_5v_powers_and_wakes():
  bridge_mod, B, config = make_bridge()
  B.host_5v = True
  br = bridge_mod.Bridge()
  br.boot()
  assert B.pins[9] == 1 and br.state == bridge_mod.SETTLING
  B.hsync_khz = 80.0
  run(br, B, woken(bridge_mod, B, config))
  assert br.state == bridge_mod.ACTIVE and B.display_on
  assert len(B.wakes()) == config.WAKE_RETRIES


def test_sync_powers_display_when_off():
  bridge_mod, B, config = make_bridge()
  br = bridge_mod.Bridge()
  br.boot()
  assert br.state == bridge_mod.OFF and B.pins[9] == 0
  B.hsync_khz = 80.0
  run(br, B, woken(bridge_mod, B, config))
  assert br.state == bridge_mod.ACTIVE and B.pins[9] == 1 and B.display_on


def test_buttons_power_display_when_off():
  for pin in (11, 15):  # display front button, on-board WAKE
    bridge_mod, B, config = make_bridge()
    br = bridge_mod.Bridge()
    br.boot()
    press(br, B, pin)
    assert B.pins[9] == 1 and br.state == bridge_mod.SETTLING
    run(br, B, config.POWER_SETTLE_S + 0.5)
    assert br.state == bridge_mod.STANDBY and not B.wakes()  # no sync yet, nothing sent


def test_wake_only_in_window_and_retries_stop():
  bridge_mod, B, config = make_bridge()
  B.host_5v = True
  br = bridge_mod.Bridge()
  br.boot()
  B.hsync_khz = 48.4  # 1024x768@60: the CRT cannot sync it
  run(br, B, 15)
  assert not B.writes and br.state == bridge_mod.STANDBY and B.pins[9] == 1
  B.hsync_khz = 80.0
  run(br, B, config.WAKE_SPACING_S * config.WAKE_RETRIES + 1)
  assert len(B.wakes()) == config.WAKE_RETRIES and br.state == bridge_mod.ACTIVE
  run(br, B, 20)
  assert len(B.wakes()) == config.WAKE_RETRIES  # no more writes once done


def test_soft_off_once_on_signal_loss_then_rewake():
  bridge_mod, B, config = make_bridge()
  B.host_5v = True
  br = bridge_mod.Bridge()
  br.boot()
  B.hsync_khz = 80.0
  run(br, B, woken(bridge_mod, B, config))
  B.hsync_khz = 0.0
  run(br, B, config.SIGNAL_LOSS_S + 5)
  assert len(B.soft_offs()) == 1 and br.state == bridge_mod.STANDBY and not B.display_on
  assert B.pins[9] == 1  # 24 V stays on for now
  B.hsync_khz = 80.0
  run(br, B, config.WAKE_SPACING_S * config.WAKE_RETRIES + 1)
  assert br.state == bridge_mod.ACTIVE and B.display_on
  assert len(B.wakes()) == 2 * config.WAKE_RETRIES


def test_power_cut_after_idle_and_rewake():
  bridge_mod, B, config = make_bridge()
  config.OFF_AFTER_S = 60
  B.host_5v = True
  br = bridge_mod.Bridge()
  br.boot()
  B.hsync_khz = 80.0
  run(br, B, woken(bridge_mod, B, config))
  B.hsync_khz = 0.0
  run(br, B, 65)
  assert br.state == bridge_mod.OFF and B.pins[9] == 0
  run(br, B, 10)
  assert br.state == bridge_mod.OFF  # host +5 V still on: no re-power
  B.hsync_khz = 80.0
  run(br, B, woken(bridge_mod, B, config))
  assert br.state == bridge_mod.ACTIVE and B.pins[9] == 1


def test_timers_survive_ticks_wraparound():
  """ticks_ms wraps every 2**30 ms (~12.4 days); the idle power cut must still happen."""
  bridge_mod, B, config = make_bridge()
  B.t_ms = fake_machine.TICKS_PERIOD - 30_000  # wraps 30 s into the run
  bridge_mod = importlib.reload(bridge_mod)
  config.OFF_AFTER_S = 60
  B.host_5v = True
  br = bridge_mod.Bridge()
  br.boot()
  B.hsync_khz = 80.0
  run(br, B, woken(bridge_mod, B, config))
  B.hsync_khz = 0.0
  run(br, B, 65)
  assert br.state == bridge_mod.OFF and B.pins[9] == 0


def test_power_cut_when_host_5v_goes_away():
  bridge_mod, B, config = make_bridge()
  B.host_5v = True
  br = bridge_mod.Bridge()
  br.boot()
  B.hsync_khz = 80.0
  run(br, B, woken(bridge_mod, B, config))
  B.host_5v = False
  B.hsync_khz = 0.0
  run(br, B, config.HOST_LOSS_S - 1)
  assert B.pins[9] == 1  # short dropouts are ignored
  run(br, B, 2)
  assert br.state == bridge_mod.OFF and B.pins[9] == 0
  B.host_5v = True  # PC back on
  run(br, B, 0.5)
  assert B.pins[9] == 1 and br.state == bridge_mod.SETTLING


def test_button_toggles_off_and_back_on():
  bridge_mod, B, config = make_bridge()
  B.host_5v = True
  br = bridge_mod.Bridge()
  br.boot()
  B.hsync_khz = 80.0
  run(br, B, woken(bridge_mod, B, config))
  press(br, B, 11)
  assert br.state == bridge_mod.HELD_OFF and B.pins[9] == 0
  assert len(B.soft_offs()) == 1
  run(br, B, 10)
  assert br.state == bridge_mod.HELD_OFF  # sync alone does not undo it
  press(br, B, 15)
  run(br, B, woken(bridge_mod, B, config))
  assert br.state == bridge_mod.ACTIVE and B.display_on


def test_fault_when_display_never_acks_then_retry():
  bridge_mod, B, config = make_bridge()
  B.host_5v = True
  B.display_answers = False
  br = bridge_mod.Bridge()
  br.boot()
  B.hsync_khz = 80.0
  run(br, B, woken(bridge_mod, B, config) + 5)
  assert br.state == bridge_mod.FAULT
  B.display_answers = True
  run(br, B, config.FAULT_RETRY_S + woken(bridge_mod, B, config))
  assert br.state == bridge_mod.ACTIVE and B.display_on


def test_show_edid_reads_display():
  bridge_mod, B, _config = make_bridge()
  B.host_5v = True
  B.edid = edid.fallback()
  br = bridge_mod.Bridge()
  br.boot()
  assert br.read_edid() == bytes(edid.fallback())


# ---------------------------------------------------------------- experimental modes
I_MODE = ("1920x2160i@71", 202000, 1920, 605, 40, 176, 1080, 45, 2, 4, True)
P_MODE = ("1440x1080@71", 151600, 1440, 455, 32, 152, 1080, 45, 1, 3, False)


def _dtds(e):
  return [t for t in (edid.parse_dtd(e[54 + 18 * i : 72 + 18 * i]) for i in range(4)) if t]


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
    assert (d[0]["hact"], d[0]["vact"]) == (1600, 1200)  # preferred mode unchanged
    assert (d[1]["hact"], d[1]["vact"], d[1]["interlaced"]) == (1920, 1080, True)
    assert (d[2]["hact"], d[2]["vact"]) == (1440, 1080)
    assert len(d) == 3 and out[108 + 3] == 0xFD  # slot 4 is the range limits
    assert out[108 + 9] == 21  # range pclk 210 MHz
    assert out[0x24] & 0x01  # 1280x1024@75 still offered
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
