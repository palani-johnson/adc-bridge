"""EDID 1.3 helpers for the Studio Display bridge. Pure Python (MicroPython + CPython).

sanitize() keeps only timings the fixed-frequency CRT can sync (about 80 kHz horizontal)
and rewrites the range-limits descriptor so hosts cannot invent other modes.
fallback() builds a minimal EDID with the two VESA modes known to work.

On rev B the board does not change the EDID the PC sees. These helpers serve
tools/edidtool.py (build an EDID override for the PC) and bridge.show_edid() on the board.
"""

HEADER = b"\x00\xff\xff\xff\xff\xff\xff\x00"

# Horizontal window in kHz and a pixel-clock ceiling for the DP-to-VGA dongle's DAC.
H_MIN_KHZ = 78.0
H_MAX_KHZ = 83.0
V_MIN_HZ = 60
V_MAX_HZ = 160
PCLK_MAX_MHZ = 180

# Experimental policy, normally set from config.py through configure().
ALLOW_INTERLACED = False   # keep interlaced DTDs that sit inside the H window
EXTRA_MODES = ()           # mode tuples (see below) added to the EDID after the preferred mode
MAX_DTDS = 3               # the fourth descriptor slot always holds the range limits

# Mode tuple: (name, pclk kHz, hact, hblank, hfp, hsync, vact, vblank, vfp, vsync[, interlaced])
# For an interlaced mode the vertical numbers are per field, as in the EDID itself.
# VESA DMT modes at ~80 kHz:
DMT_1600x1200_65 = ("1600x1200@65", 175500, 1600, 560, 64, 192, 1200, 50, 1, 3)
DMT_1280x1024_75 = ("1280x1024@75", 135000, 1280, 408, 16, 144, 1024, 42, 1, 3)

# Standard-timing entries (width, height, refresh) allowed to stay in the EDID.
ALLOWED_STD = ((1600, 1200, 65), (1280, 1024, 75))


def checksum_ok(block):
  return len(block) >= 128 and sum(block[:128]) & 0xFF == 0


def fix_checksum(block):
  block[127] = (256 - (sum(block[:127]) & 0xFF)) & 0xFF


def header_ok(edid):
  return bytes(edid[:8]) == HEADER


def parse_dtd(d):
  """Decode an 18-byte detailed timing descriptor, or None if it is a display descriptor."""
  pclk_khz = (d[0] | (d[1] << 8)) * 10
  if pclk_khz == 0:
    return None
  hact = d[2] | ((d[4] & 0xF0) << 4)
  hblank = d[3] | ((d[4] & 0x0F) << 8)
  vact = d[5] | ((d[7] & 0xF0) << 4)
  vblank = d[6] | ((d[7] & 0x0F) << 8)
  htotal = hact + hblank
  vtotal = vact + vblank
  hfreq = pclk_khz / htotal if htotal else 0.0
  vfreq = hfreq * 1000.0 / vtotal if vtotal else 0.0
  return {"pclk_khz": pclk_khz, "hact": hact, "vact": vact, "htotal": htotal, "vtotal": vtotal,
          "hfreq_khz": hfreq, "vfreq_hz": vfreq, "interlaced": bool(d[17] & 0x80)}


def configure(allow_interlaced=False, pclk_max_mhz=180, extra_modes=()):
  """Apply the experimental-mode policy. Call once at start-up (bridge.py does, from config)."""
  global ALLOW_INTERLACED, PCLK_MAX_MHZ, EXTRA_MODES
  ALLOW_INTERLACED = bool(allow_interlaced)
  PCLK_MAX_MHZ = int(pclk_max_mhz)
  EXTRA_MODES = tuple(extra_modes)


def build_dtd(mode, width_mm=325, height_mm=244, flags=0x1E):
  """flags 0x1E = digital separate sync, +V, +H (what VESA DMT 1600x1200/1280x1024 use).
  An 11th tuple element that is true marks the mode interlaced (flag bit 7)."""
  _, pclk, hact, hbl, hfp, hs, vact, vbl, vfp, vs = mode[:10]
  if len(mode) > 10 and mode[10]:
    flags |= 0x80
  p = pclk // 10
  d = bytearray(18)
  d[0] = p & 0xFF
  d[1] = p >> 8
  d[2] = hact & 0xFF
  d[3] = hbl & 0xFF
  d[4] = ((hact >> 8) << 4) | (hbl >> 8)
  d[5] = vact & 0xFF
  d[6] = vbl & 0xFF
  d[7] = ((vact >> 8) << 4) | (vbl >> 8)
  d[8] = hfp & 0xFF
  d[9] = hs & 0xFF
  d[10] = ((vfp & 0x0F) << 4) | (vs & 0x0F)
  d[11] = ((hfp >> 8) << 6) | ((hs >> 8) << 4) | ((vfp >> 4) << 2) | (vs >> 4)
  d[12] = width_mm & 0xFF
  d[13] = height_mm & 0xFF
  d[14] = ((width_mm >> 8) << 4) | (height_mm >> 8)
  d[17] = flags
  return d


def text_descriptor(tag, text):
  d = bytearray(18)
  d[3] = tag
  raw = text.encode()[:13]
  if len(raw) < 13:
    raw = raw + b"\n" + b" " * (12 - len(raw))
  d[5:18] = raw
  return d


def range_descriptor():
  d = bytearray(18)
  d[3] = 0xFD
  d[5] = V_MIN_HZ
  d[6] = V_MAX_HZ
  d[7] = int(H_MIN_KHZ)
  d[8] = int(H_MAX_KHZ + 0.999)
  d[9] = (PCLK_MAX_MHZ + 9) // 10
  d[10] = 0x00
  d[11] = 0x0A
  for i in range(12, 18):
    d[i] = 0x20
  return d


def dummy_descriptor():
  d = bytearray(18)
  d[3] = 0x10
  return d


def decode_std(b1, b2, version_minor=3):
  if b1 == 0x01 and b2 == 0x01:
    return None
  w = (b1 + 31) * 8
  aspect = b2 >> 6
  if aspect == 0:
    h = w * 10 // 16 if version_minor >= 3 else w
  elif aspect == 1:
    h = w * 3 // 4
  elif aspect == 2:
    h = w * 4 // 5
  else:
    h = w * 9 // 16
  return (w, h, (b2 & 0x3F) + 60)


def encode_std(w, h, refresh):
  ratio = {(4, 3): 1, (5, 4): 2, (16, 9): 3, (16, 10): 0}
  aspect = 1
  for (a, b), code in ratio.items():
    if w * b == h * a:
      aspect = code
  return bytes([w // 8 - 31, (aspect << 6) | (refresh - 60)])


def in_window(t):
  return (t is not None and (ALLOW_INTERLACED or not t["interlaced"])
          and H_MIN_KHZ <= t["hfreq_khz"] <= H_MAX_KHZ and t["pclk_khz"] <= PCLK_MAX_MHZ * 1000)


def mode_label(t):
  return "%dx%d%s %.2f kHz %.1f Hz" % (t["hact"], t["vact"] * (2 if t["interlaced"] else 1),
                                       "i" if t["interlaced"] else "", t["hfreq_khz"], t["vfreq_hz"])


def extra_dtds(report):
  """DTDs for EXTRA_MODES that pass the window; the rest are reported and skipped."""
  out = []
  for m in EXTRA_MODES:
    d = build_dtd(m)
    t = parse_dtd(d)
    if in_window(t):
      out.append(d)
      report.append("added extra mode " + mode_label(t))
    else:
      report.append("skipped extra mode %s (outside window or interlaced not allowed)" % m[0])
  return out


def order_dtds(display, extras):
  """Preferred mode first, then the extras, then the display's other modes, at most MAX_DTDS.
  1280x1024@75 also lives in the established and standard timings, so it survives being bumped."""
  return (display[:1] + extras + display[1:])[:MAX_DTDS]


def sanitize(edid):
  """Return (new 128-byte EDID or None, list of report lines). None means use the fallback."""
  report = []
  if len(edid) < 128 or not header_ok(edid):
    return None, ["no valid EDID header"]
  if not checksum_ok(edid):
    report.append("base block checksum was wrong; continuing")
  e = bytearray(edid[:128])
  minor = e[19]

  # Established timings: keep only 1280x1024@75 (byte 0x24 bit 0).
  if e[0x23] or (e[0x24] & 0xFE) or e[0x25]:
    report.append("dropped established timings below 80 kHz")
  e[0x23] = 0
  e[0x24] &= 0x01
  e[0x25] = 0

  # Standard timings.
  for i in range(8):
    o = 0x26 + 2 * i
    std = decode_std(e[o], e[o + 1], minor)
    if std is None:
      continue
    if std in ALLOWED_STD:
      report.append("kept standard %dx%d@%d" % std)
    else:
      report.append("dropped standard %dx%d@%d" % std)
      e[o] = 0x01
      e[o + 1] = 0x01

  # Descriptors: keep in-window DTDs first (the first one is the preferred mode).
  dtds, others, have_range = [], [], False
  for i in range(4):
    o = 54 + 18 * i
    d = bytearray(e[o:o + 18])
    t = parse_dtd(d)
    if t is not None:
      label = mode_label(t)
      if in_window(t):
        dtds.append(d)
        report.append("kept DTD " + label)
      else:
        report.append("dropped DTD " + label)
    elif d[3] == 0xFD:
      have_range = True
      others.append(range_descriptor())
      report.append("rewrote range limits to %d-%d kHz" % (int(H_MIN_KHZ), int(H_MAX_KHZ + 0.999)))
    elif d[3] in (0xFC, 0xFF, 0xFE):
      others.append(d)
  if not dtds:
    return None, report + ["no usable detailed timing left"]
  if not have_range:
    others.insert(0, range_descriptor())
    report.append("added range limits")
  dtds = order_dtds(dtds, extra_dtds(report))
  slots = (dtds + others)[:4]
  while len(slots) < 4:
    slots.append(dummy_descriptor())
  for i, d in enumerate(slots):
    e[54 + 18 * i:54 + 18 * (i + 1)] = d

  e[24] |= 0x02  # preferred timing is DTD 1
  if e[126]:
    report.append("dropped %d extension block(s)" % e[126])
  e[126] = 0
  fix_checksum(e)
  return e, report


def pack_mfg(code):
  v = ((ord(code[0]) - 64) << 10) | ((ord(code[1]) - 64) << 5) | (ord(code[2]) - 64)
  return bytes([v >> 8, v & 0xFF])


def fallback():
  """Minimal analog EDID 1.3 with the two DMT modes that sync on the CRT."""
  e = bytearray(128)
  e[0:8] = HEADER
  e[8:10] = pack_mfg("XXX")       # placeholder vendor; the real one comes from the display
  e[10:12] = b"\x17\xad"           # product code (arbitrary)
  e[16] = 1                        # week
  e[17] = 2026 - 1990              # year
  e[18] = 1
  e[19] = 3
  e[20] = 0x08                     # analog, 0.7/0.3 V, separate sync
  e[21] = 32                       # cm
  e[22] = 24
  e[23] = 120                      # gamma 2.2
  e[24] = 0xE0 | 0x08 | 0x02       # DPMS standby/suspend/off, RGB colour, preferred = DTD 1
  e[25:35] = b"\xee\x91\xa3\x54\x4c\x99\x26\x0f\x50\x54"  # generic sRGB-like chromaticity
  e[0x24] = 0x01                   # established 1280x1024@75
  stds = encode_std(1600, 1200, 65) + encode_std(1280, 1024, 75)
  e[0x26:0x26 + 4] = stds
  for i in range(2, 8):
    e[0x26 + 2 * i] = 0x01
    e[0x26 + 2 * i + 1] = 0x01
  dtds = order_dtds([build_dtd(DMT_1600x1200_65), build_dtd(DMT_1280x1024_75)], extra_dtds([]))
  slots = dtds + [range_descriptor(), text_descriptor(0xFC, "Studio17 ADC")]
  for i, d in enumerate(slots[:4]):
    e[54 + 18 * i:54 + 18 * (i + 1)] = d
  e[126] = 0
  fix_checksum(e)
  return e


def describe(edid):
  lines = []
  if not header_ok(edid):
    return ["not an EDID"]
  v = (edid[8] << 8) | edid[9]
  mfg = "".join(chr(((v >> s) & 0x1F) + 64) for s in (10, 5, 0))
  lines.append("vendor %s product %04x year %d version 1.%d checksum %s" % (
    mfg, edid[10] | (edid[11] << 8), edid[17] + 1990, edid[19], "ok" if checksum_ok(edid) else "BAD"))
  for i in range(8):
    s = decode_std(edid[0x26 + 2 * i], edid[0x27 + 2 * i], edid[19])
    if s:
      lines.append("standard %dx%d@%d" % s)
  for i in range(4):
    d = edid[54 + 18 * i:72 + 18 * i]
    t = parse_dtd(d)
    if t:
      lines.append("DTD %s pclk %.2f MHz%s" % (
        mode_label(t), t["pclk_khz"] / 1000, "" if in_window(t) else "  (outside window)"))
    elif d[3] == 0xFD:
      lines.append("range V %d-%d Hz H %d-%d kHz pclk <= %d MHz" % (d[5], d[6], d[7], d[8], d[9] * 10))
    elif d[3] in (0xFC, 0xFE, 0xFF):
      lines.append("text %02x: %s" % (d[3], bytes(d[5:18]).decode("ascii", "replace").strip()))
  lines.append("extension blocks: %d" % edid[126])
  return lines
