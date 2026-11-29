//! The EDID code with random input. On the Pico, a panic resets the board. The EDID comes from the display or from a DDC bus with errors, and can contain any data. Thus nothing here can panic. The tests run with overflow checks, so an integer overflow is also a panic.

use adc_bridge_core::edid::{self, Edid, Policy};

/// xorshift64: deterministic, so a failure reproduces.
struct Rng(u64);

impl Rng {
  fn next(&mut self) -> u64 {
    self.0 ^= self.0 << 13;
    self.0 ^= self.0 >> 7;
    self.0 ^= self.0 << 17;
    self.0
  }

  fn edid(&mut self, with_header: bool) -> Edid {
    let mut e = [0u8; 128];
    for b in &mut e {
      *b = self.next() as u8;
    }
    if with_header {
      e[..8].copy_from_slice(&edid::HEADER);
    }
    e
  }
}

/// A plausible EDID: the fallback with random bytes in the timing, descriptor and extension fields. Thus more inputs pass the header and DTD checks.
fn mutated(rng: &mut Rng) -> Edid {
  let mut e = edid::fallback(&Policy::DEFAULT);
  for _ in 0..(rng.next() % 12 + 1) {
    let i = 0x23 + (rng.next() as usize % (127 - 0x23));
    e[i] = rng.next() as u8;
  }
  e
}

fn check_output(out: &Edid) {
  assert!(edid::checksum_ok(out));
  assert!(edid::header_ok(out));
  assert_eq!(out[126], 0, "extension blocks left in");
  for k in 0..4 {
    if let Some(t) = edid::parse_dtd(&out[54 + 18 * k..72 + 18 * k]) {
      assert!(edid::in_window(&t, &Policy::DEFAULT), "out-of-window DTD kept: {t}");
    }
  }
  let again = edid::sanitize(out, &Policy::DEFAULT, &mut |_| {});
  assert_eq!(again.as_ref(), Some(out), "sanitize is not idempotent");
}

#[test]
fn random_edids_never_panic_and_clean_output_is_valid() {
  let mut rng = Rng(0x9E37_79B9_7F4A_7C15);
  let mut cleaned = 0;
  for i in 0..20_000 {
    let e = match i % 3 {
      0 => rng.edid(false),
      1 => rng.edid(true),
      _ => mutated(&mut rng),
    };
    let mut text = String::new();
    edid::describe(&e, &Policy::DEFAULT, &mut text).unwrap();
    if let Some(out) = edid::sanitize(&e, &Policy::DEFAULT, &mut |_| {}) {
      check_output(&out);
      cleaned += 1;
    }
  }
  assert!(cleaned > 1_000, "only {cleaned} inputs reached a cleaned EDID");
}

#[test]
fn short_input_is_rejected_not_read_past() {
  for len in [0, 7, 8, 64, 127] {
    let mut e = vec![0u8; len];
    if len >= 8 {
      e[..8].copy_from_slice(&edid::HEADER);
    }
    assert!(edid::sanitize(&e, &Policy::DEFAULT, &mut |_| {}).is_none());
    let mut text = String::new();
    edid::describe(&e, &Policy::DEFAULT, &mut text).unwrap();
    assert_eq!(text, "not an EDID\n");
  }
}

#[test]
fn dtd_round_trip() {
  for m in [edid::DMT_1600X1200_65, edid::DMT_1280X1024_75] {
    let t = edid::parse_dtd(&edid::build_dtd(&m)).unwrap();
    assert_eq!(t.pclk_khz, m.pclk_khz);
    assert_eq!((t.hact, t.vact), (m.hact as u32, m.vact as u32));
    assert_eq!(t.htotal, (m.hact + m.hblank) as u32);
    assert_eq!(t.vtotal, (m.vact + m.vblank) as u32);
  }
}

#[test]
fn standard_timing_round_trip() {
  for (w, h, r) in edid::ALLOWED_STD {
    let [b1, b2] = edid::encode_std(w, h, r);
    assert_eq!(edid::decode_std(b1, b2, 3), Some((w, h, r)));
  }
}
