//! EDID 1.3 helpers for the Studio Display bridge.
//!
//! [`sanitize`] keeps only the timings that the fixed-frequency CRT can sync (approximately 80 kHz horizontal). It also writes a new range-limits descriptor, so hosts cannot make other modes. [`fallback`] builds a minimal EDID with the two VESA modes that are known to operate.
//!
//! On rev B, the board does not change the EDID that the PC sees. These functions are for `edidtool` (which builds an EDID override for the PC) and for the EDID dump of the board.

use core::fmt;

pub const HEADER: [u8; 8] = [0x00, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0x00];

/// Horizontal window in kHz the CRT syncs.
pub const H_MIN_KHZ: f32 = 78.0;
pub const H_MAX_KHZ: f32 = 83.0;
pub const V_MIN_HZ: u8 = 60;
pub const V_MAX_HZ: u8 = 160;
/// The fourth descriptor slot always holds the range limits.
pub const MAX_DTDS: usize = 3;

pub type Edid = [u8; 128];
pub type Descriptor = [u8; 18];

/// A video mode. For an interlaced mode the vertical numbers are per field, as in the EDID.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Mode {
  pub name: &'static str,
  pub pclk_khz: u32,
  pub hact: u16,
  pub hblank: u16,
  pub hfp: u16,
  pub hsync: u16,
  pub vact: u16,
  pub vblank: u16,
  pub vfp: u16,
  pub vsync: u16,
  pub interlaced: bool,
}

impl Mode {
  #[allow(clippy::too_many_arguments)]
  pub const fn new(
    name: &'static str,
    pclk_khz: u32,
    hact: u16,
    hblank: u16,
    hfp: u16,
    hsync: u16,
    vact: u16,
    vblank: u16,
    vfp: u16,
    vsync: u16,
    interlaced: bool,
  ) -> Mode {
    Mode { name, pclk_khz, hact, hblank, hfp, hsync, vact, vblank, vfp, vsync, interlaced }
  }
}

/// VESA DMT modes at ~80 kHz.
pub const DMT_1600X1200_65: Mode =
  Mode::new("1600x1200@65", 175_500, 1600, 560, 64, 192, 1200, 50, 1, 3, false);
pub const DMT_1280X1024_75: Mode =
  Mode::new("1280x1024@75", 135_000, 1280, 408, 16, 144, 1024, 42, 1, 3, false);

/// Standard-timing entries (width, height, refresh) allowed to stay in the EDID.
pub const ALLOWED_STD: [(u16, u16, u8); 2] = [(1600, 1200, 65), (1280, 1024, 75)];

/// Experimental-mode policy (see `config::EDID_POLICY`).
#[derive(Clone, Copy, Debug)]
pub struct Policy<'a> {
  /// Keep interlaced DTDs that sit inside the H window.
  pub allow_interlaced: bool,
  /// Pixel-clock ceiling for the DP-to-VGA cable's DAC.
  pub pclk_max_mhz: u16,
  /// Modes added to the EDID after the preferred mode.
  pub extra_modes: &'a [Mode],
}

impl Policy<'static> {
  pub const DEFAULT: Policy<'static> =
    Policy { allow_interlaced: false, pclk_max_mhz: 180, extra_modes: &[] };
}

/// A decoded detailed timing descriptor.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Timing {
  pub pclk_khz: u32,
  pub hact: u32,
  pub vact: u32,
  pub htotal: u32,
  pub vtotal: u32,
  pub hfreq_khz: f32,
  pub vfreq_hz: f32,
  pub interlaced: bool,
}

impl fmt::Display for Timing {
  /// e.g. `1600x1200 81.25 kHz 65.0 Hz`; interlaced modes show the frame height and an `i`.
  fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
    let (lines, i) = if self.interlaced { (self.vact * 2, "i") } else { (self.vact, "") };
    write!(f, "{}x{}{} {:.2} kHz {:.1} Hz", self.hact, lines, i, self.hfreq_khz, self.vfreq_hz)
  }
}

/// What [`sanitize`] did, one note per step (the text matches the old Python tool's report).
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Note<'a> {
  NoHeader,
  BadChecksum,
  DroppedEstablished,
  KeptStd(u16, u16, u8),
  DroppedStd(u16, u16, u8),
  KeptDtd(Timing),
  DroppedDtd(Timing),
  RewroteRange,
  AddedRange,
  NoUsableTiming,
  AddedExtra(Timing),
  SkippedExtra(&'a str),
  DroppedExtensions(u8),
}

impl fmt::Display for Note<'_> {
  fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
    match self {
      Note::NoHeader => write!(f, "no valid EDID header"),
      Note::BadChecksum => write!(f, "base block checksum was wrong; continuing"),
      Note::DroppedEstablished => write!(f, "dropped established timings below 80 kHz"),
      Note::KeptStd(w, h, r) => write!(f, "kept standard {w}x{h}@{r}"),
      Note::DroppedStd(w, h, r) => write!(f, "dropped standard {w}x{h}@{r}"),
      Note::KeptDtd(t) => write!(f, "kept DTD {t}"),
      Note::DroppedDtd(t) => write!(f, "dropped DTD {t}"),
      Note::RewroteRange => {
        write!(f, "rewrote range limits to {}-{} kHz", range_h_min(), range_h_max())
      }
      Note::AddedRange => write!(f, "added range limits"),
      Note::NoUsableTiming => write!(f, "no usable detailed timing left"),
      Note::AddedExtra(t) => write!(f, "added extra mode {t}"),
      Note::SkippedExtra(name) => {
        write!(f, "skipped extra mode {name} (outside window or interlaced not allowed)")
      }
      Note::DroppedExtensions(n) => write!(f, "dropped {n} extension block(s)"),
    }
  }
}

/// A fixed-capacity list of descriptors (no allocator on the Pico).
#[derive(Clone, Copy)]
struct List {
  items: [Descriptor; 8],
  len: usize,
}

impl List {
  const fn new() -> List {
    List { items: [[0; 18]; 8], len: 0 }
  }

  /// Adds at the end; beyond capacity the descriptor is dropped (only four slots exist anyway).
  fn push(&mut self, d: Descriptor) {
    if self.len < self.items.len() {
      self.items[self.len] = d;
      self.len += 1;
    }
  }

  fn insert_first(&mut self, d: Descriptor) {
    let n = self.len.min(self.items.len() - 1);
    self.items.copy_within(0..n, 1);
    self.items[0] = d;
    self.len = n + 1;
  }

  fn as_slice(&self) -> &[Descriptor] {
    &self.items[..self.len]
  }
}

fn sum(bytes: &[u8]) -> u8 {
  bytes.iter().fold(0u8, |a, &b| a.wrapping_add(b))
}

pub fn checksum_ok(block: &[u8]) -> bool {
  block.len() >= 128 && sum(&block[..128]) == 0
}

pub fn fix_checksum(block: &mut Edid) {
  block[127] = 0u8.wrapping_sub(sum(&block[..127]));
}

pub fn header_ok(edid: &[u8]) -> bool {
  edid.len() >= 8 && edid[..8] == HEADER
}

/// Decodes an 18-byte detailed timing descriptor, or `None` for a display descriptor.
pub fn parse_dtd(d: &[u8]) -> Option<Timing> {
  let pclk_khz = (d[0] as u32 | (d[1] as u32) << 8) * 10;
  if pclk_khz == 0 {
    return None;
  }
  let hact = d[2] as u32 | ((d[4] as u32 & 0xF0) << 4);
  let hblank = d[3] as u32 | ((d[4] as u32 & 0x0F) << 8);
  let vact = d[5] as u32 | ((d[7] as u32 & 0xF0) << 4);
  let vblank = d[6] as u32 | ((d[7] as u32 & 0x0F) << 8);
  let htotal = hact + hblank;
  let vtotal = vact + vblank;
  let hfreq_khz = if htotal > 0 { pclk_khz as f32 / htotal as f32 } else { 0.0 };
  let vfreq_hz = if vtotal > 0 { hfreq_khz * 1000.0 / vtotal as f32 } else { 0.0 };
  Some(Timing {
    pclk_khz,
    hact,
    vact,
    htotal,
    vtotal,
    hfreq_khz,
    vfreq_hz,
    interlaced: d[17] & 0x80 != 0,
  })
}

/// A DTD for `mode`, 325 x 244 mm, digital separate sync +V +H (flags 0x1E, as in VESA DMT 1600x1200 and 1280x1024). Interlaced modes also set flag bit 7.
pub fn build_dtd(mode: &Mode) -> Descriptor {
  build_dtd_sized(mode, 325, 244, 0x1E)
}

pub fn build_dtd_sized(mode: &Mode, width_mm: u16, height_mm: u16, flags: u8) -> Descriptor {
  let flags = if mode.interlaced { flags | 0x80 } else { flags };
  let p = mode.pclk_khz / 10;
  let (hact, hbl, hfp, hs) = (mode.hact, mode.hblank, mode.hfp, mode.hsync);
  let (vact, vbl, vfp, vs) = (mode.vact, mode.vblank, mode.vfp, mode.vsync);
  let mut d = [0u8; 18];
  d[0] = p as u8;
  d[1] = (p >> 8) as u8;
  d[2] = hact as u8;
  d[3] = hbl as u8;
  d[4] = (((hact >> 8) << 4) | (hbl >> 8)) as u8;
  d[5] = vact as u8;
  d[6] = vbl as u8;
  d[7] = (((vact >> 8) << 4) | (vbl >> 8)) as u8;
  d[8] = hfp as u8;
  d[9] = hs as u8;
  d[10] = (((vfp & 0x0F) << 4) | (vs & 0x0F)) as u8;
  d[11] = (((hfp >> 8) << 6) | ((hs >> 8) << 4) | ((vfp >> 4) << 2) | (vs >> 4)) as u8;
  d[12] = width_mm as u8;
  d[13] = height_mm as u8;
  d[14] = (((width_mm >> 8) << 4) | (height_mm >> 8)) as u8;
  d[17] = flags;
  d
}

/// A display descriptor holding up to 13 characters of text (0xFC name, 0xFE text, 0xFF serial).
pub fn text_descriptor(tag: u8, text: &str) -> Descriptor {
  let mut d = [0u8; 18];
  d[3] = tag;
  let raw = &text.as_bytes()[..text.len().min(13)];
  d[5..5 + raw.len()].copy_from_slice(raw);
  if raw.len() < 13 {
    d[5 + raw.len()] = b'\n';
    for b in &mut d[6 + raw.len()..18] {
      *b = b' ';
    }
  }
  d
}

fn range_h_min() -> u8 {
  H_MIN_KHZ as u8
}

fn range_h_max() -> u8 {
  (H_MAX_KHZ + 0.999) as u8
}

pub fn range_descriptor(policy: &Policy) -> Descriptor {
  let mut d = [0u8; 18];
  d[3] = 0xFD;
  d[5] = V_MIN_HZ;
  d[6] = V_MAX_HZ;
  d[7] = range_h_min();
  d[8] = range_h_max();
  d[9] = policy.pclk_max_mhz.div_ceil(10) as u8;
  d[10] = 0x00;
  d[11] = 0x0A;
  for b in &mut d[12..18] {
    *b = 0x20;
  }
  d
}

pub fn dummy_descriptor() -> Descriptor {
  let mut d = [0u8; 18];
  d[3] = 0x10;
  d
}

/// Decodes a standard timing (two bytes) to (width, height, refresh), or `None` if unused.
pub fn decode_std(b1: u8, b2: u8, version_minor: u8) -> Option<(u16, u16, u8)> {
  if b1 == 0x01 && b2 == 0x01 {
    return None;
  }
  let w = (b1 as u16 + 31) * 8;
  let h = match b2 >> 6 {
    0 if version_minor >= 3 => w * 10 / 16,
    0 => w,
    1 => w * 3 / 4,
    2 => w * 4 / 5,
    _ => w * 9 / 16,
  };
  Some((w, h, (b2 & 0x3F) + 60))
}

pub fn encode_std(w: u16, h: u16, refresh: u8) -> [u8; 2] {
  let ratios = [((4, 3), 1), ((5, 4), 2), ((16, 9), 3), ((16, 10), 0)];
  let mut aspect = 1;
  for ((a, b), code) in ratios {
    if w * b == h * a {
      aspect = code;
    }
  }
  [(w / 8 - 31) as u8, (aspect << 6) | (refresh - 60)]
}

pub fn in_window(t: &Timing, policy: &Policy) -> bool {
  (policy.allow_interlaced || !t.interlaced)
    && (H_MIN_KHZ..=H_MAX_KHZ).contains(&t.hfreq_khz)
    && t.pclk_khz <= policy.pclk_max_mhz as u32 * 1000
}

/// DTDs for the policy's extra modes that pass the window; the rest are reported and skipped.
fn extra_dtds<'a>(policy: &Policy<'a>, note: &mut dyn FnMut(Note<'a>)) -> List {
  let mut out = List::new();
  for m in policy.extra_modes {
    let d = build_dtd(m);
    match parse_dtd(&d) {
      Some(t) if in_window(&t, policy) => {
        out.push(d);
        note(Note::AddedExtra(t));
      }
      _ => note(Note::SkippedExtra(m.name)),
    }
  }
  out
}

/// The preferred mode first, then the extra modes, then the other modes of the display, with a maximum of `MAX_DTDS`. 1280x1024@75 is also in the established and standard timings, thus it stays available if this list has no space for it.
fn order_dtds(display: &[Descriptor], extras: &List) -> List {
  let mut out = List::new();
  let rest = display.iter().take(1).chain(extras.as_slice()).chain(display.iter().skip(1));
  for d in rest.take(MAX_DTDS) {
    out.push(*d);
  }
  out
}

fn write_slots(e: &mut Edid, dtds: &List, others: &List) {
  let mut slots = dtds.as_slice().iter().chain(others.as_slice()).take(4);
  for i in 0..4 {
    let d = slots.next().copied().unwrap_or_else(dummy_descriptor);
    e[54 + 18 * i..72 + 18 * i].copy_from_slice(&d);
  }
}

/// Returns the clean 128-byte EDID, or `None` if nothing usable is left (then use [`fallback`]). `note` gets a report of each step.
pub fn sanitize<'a>(
  edid: &[u8],
  policy: &Policy<'a>,
  note: &mut dyn FnMut(Note<'a>),
) -> Option<Edid> {
  if edid.len() < 128 || !header_ok(edid) {
    note(Note::NoHeader);
    return None;
  }
  if !checksum_ok(edid) {
    note(Note::BadChecksum);
  }
  let mut e: Edid = [0; 128];
  e.copy_from_slice(&edid[..128]);
  let minor = e[19];

  // Established timings: keep only 1280x1024@75 (byte 0x24 bit 0).
  if e[0x23] != 0 || e[0x24] & 0xFE != 0 || e[0x25] != 0 {
    note(Note::DroppedEstablished);
  }
  e[0x23] = 0;
  e[0x24] &= 0x01;
  e[0x25] = 0;

  // Standard timings.
  for i in 0..8 {
    let o = 0x26 + 2 * i;
    let Some((w, h, r)) = decode_std(e[o], e[o + 1], minor) else { continue };
    if ALLOWED_STD.contains(&(w, h, r)) {
      note(Note::KeptStd(w, h, r));
    } else {
      note(Note::DroppedStd(w, h, r));
      e[o] = 0x01;
      e[o + 1] = 0x01;
    }
  }

  // Descriptors: keep in-window DTDs first (the first one is the preferred mode).
  let (mut dtds, mut others, mut have_range) = (List::new(), List::new(), false);
  for i in 0..4 {
    let mut d: Descriptor = [0; 18];
    d.copy_from_slice(&e[54 + 18 * i..72 + 18 * i]);
    if let Some(t) = parse_dtd(&d) {
      if in_window(&t, policy) {
        dtds.push(d);
        note(Note::KeptDtd(t));
      } else {
        note(Note::DroppedDtd(t));
      }
    } else if d[3] == 0xFD {
      have_range = true;
      others.push(range_descriptor(policy));
      note(Note::RewroteRange);
    } else if matches!(d[3], 0xFC | 0xFF | 0xFE) {
      others.push(d);
    }
  }
  if dtds.len == 0 {
    note(Note::NoUsableTiming);
    return None;
  }
  if !have_range {
    others.insert_first(range_descriptor(policy));
    note(Note::AddedRange);
  }
  let extras = extra_dtds(policy, note);
  write_slots(&mut e, &order_dtds(dtds.as_slice(), &extras), &others);

  e[24] |= 0x02; // preferred timing is DTD 1
  if e[126] != 0 {
    note(Note::DroppedExtensions(e[126]));
  }
  e[126] = 0;
  fix_checksum(&mut e);
  Some(e)
}

/// Packs a three-letter EISA manufacturer ID.
pub fn pack_mfg(code: [u8; 3]) -> [u8; 2] {
  let v = (((code[0] - 64) as u16) << 10) | (((code[1] - 64) as u16) << 5) | (code[2] - 64) as u16;
  v.to_be_bytes()
}

/// A minimal analog EDID 1.3 with the two DMT modes that sync on the CRT (plus the policy's extra modes).
pub fn fallback(policy: &Policy) -> Edid {
  let mut e: Edid = [0; 128];
  e[0..8].copy_from_slice(&HEADER);
  e[8..10].copy_from_slice(&pack_mfg(*b"XXX")); // placeholder vendor; the display has the real one
  e[10..12].copy_from_slice(&[0x17, 0xAD]); // product code (arbitrary)
  e[16] = 1; // week
  e[17] = (2026 - 1990) as u8; // year
  e[18] = 1;
  e[19] = 3;
  e[20] = 0x08; // analog, 0.7/0.3 V, separate sync
  e[21] = 32; // cm
  e[22] = 24;
  e[23] = 120; // gamma 2.2
  e[24] = 0xE0 | 0x08 | 0x02; // DPMS standby/suspend/off, RGB colour, preferred = DTD 1
  // generic sRGB-like chromaticity
  e[25..35].copy_from_slice(&[0xEE, 0x91, 0xA3, 0x54, 0x4C, 0x99, 0x26, 0x0F, 0x50, 0x54]);
  e[0x24] = 0x01; // established 1280x1024@75
  e[0x26..0x28].copy_from_slice(&encode_std(1600, 1200, 65));
  e[0x28..0x2A].copy_from_slice(&encode_std(1280, 1024, 75));
  for b in &mut e[0x2A..0x36] {
    *b = 0x01;
  }
  let display = [build_dtd(&DMT_1600X1200_65), build_dtd(&DMT_1280X1024_75)];
  let dtds = order_dtds(&display, &extra_dtds(policy, &mut |_| {}));
  let mut others = List::new();
  others.push(range_descriptor(policy));
  others.push(text_descriptor(0xFC, "Studio17 ADC"));
  write_slots(&mut e, &dtds, &others);
  e[126] = 0;
  fix_checksum(&mut e);
  e
}

/// Writes a human-readable summary of `edid`, one line per item, each ending in `\n`.
pub fn describe(edid: &[u8], policy: &Policy, out: &mut dyn fmt::Write) -> fmt::Result {
  if edid.len() < 128 || !header_ok(edid) {
    return writeln!(out, "not an EDID");
  }
  let v = u16::from_be_bytes([edid[8], edid[9]]);
  let mfg = [10, 5, 0].map(|s| (((v >> s) & 0x1F) as u8 + 64) as char);
  writeln!(
    out,
    "vendor {}{}{} product {:04x} year {} version 1.{} checksum {}",
    mfg[0],
    mfg[1],
    mfg[2],
    u16::from_le_bytes([edid[10], edid[11]]),
    edid[17] as u16 + 1990,
    edid[19],
    if checksum_ok(edid) { "ok" } else { "BAD" },
  )?;
  for i in 0..8 {
    if let Some((w, h, r)) = decode_std(edid[0x26 + 2 * i], edid[0x27 + 2 * i], edid[19]) {
      writeln!(out, "standard {w}x{h}@{r}")?;
    }
  }
  for i in 0..4 {
    let d = &edid[54 + 18 * i..72 + 18 * i];
    if let Some(t) = parse_dtd(d) {
      let note = if in_window(&t, policy) { "" } else { "  (outside window)" };
      writeln!(out, "DTD {t} pclk {:.2} MHz{note}", t.pclk_khz as f32 / 1000.0)?;
    } else if d[3] == 0xFD {
      writeln!(
        out,
        "range V {}-{} Hz H {}-{} kHz pclk <= {} MHz",
        d[5],
        d[6],
        d[7],
        d[8],
        d[9] as u16 * 10
      )?;
    } else if matches!(d[3], 0xFC | 0xFE | 0xFF) {
      write!(out, "text {:02x}: ", d[3])?;
      let text = &d[5..18];
      let start = text.iter().position(|b| !b.is_ascii_whitespace()).unwrap_or(text.len());
      let end = text.iter().rposition(|b| !b.is_ascii_whitespace()).map_or(start, |i| i + 1);
      for &b in &text[start..end] {
        let c = if b.is_ascii() { b as char } else { char::REPLACEMENT_CHARACTER };
        write!(out, "{c}")?;
      }
      writeln!(out)?;
    }
  }
  writeln!(out, "extension blocks: {}", edid[126])
}
