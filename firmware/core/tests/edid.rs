use adc_bridge_core::edid::{self, Mode, Note, Policy, Timing};

const DEFAULT: Policy = Policy::DEFAULT;

fn dtd_at(e: &[u8], slot: usize) -> Option<Timing> {
  edid::parse_dtd(&e[54 + 18 * slot..72 + 18 * slot])
}

fn dtds(e: &[u8]) -> Vec<Timing> {
  (0..4).filter_map(|i| dtd_at(e, i)).collect()
}

fn sanitize(e: &[u8], policy: &Policy) -> (Option<edid::Edid>, Vec<String>) {
  let mut report = Vec::new();
  let out = edid::sanitize(e, policy, &mut |n: Note| report.push(n.to_string()));
  (out, report)
}

#[test]
fn fallback_is_valid_and_in_window() {
  let e = edid::fallback(&DEFAULT);
  assert!(edid::header_ok(&e) && edid::checksum_ok(&e));
  let t1 = dtd_at(&e, 0).unwrap();
  let t2 = dtd_at(&e, 1).unwrap();
  assert_eq!((t1.hact, t1.vact), (1600, 1200));
  assert!((t1.hfreq_khz - 81.25).abs() < 0.01 && (t1.vfreq_hz - 65.0).abs() < 0.01);
  assert_eq!((t2.hact, t2.vact), (1280, 1024));
  assert!((t2.hfreq_khz - 79.976).abs() < 0.01 && (t2.vfreq_hz - 75.025).abs() < 0.01);
  assert!(edid::in_window(&t1, &DEFAULT) && edid::in_window(&t2, &DEFAULT));
  assert_eq!(e[126], 0);
}

/// The fallback, with old established modes, a 48 kHz standard timing, a 1024x768 preferred DTD and an extension block added at the end.
fn messy_edid() -> Vec<u8> {
  let mut e = edid::fallback(&DEFAULT);
  e[0x23] = 0xFF; // every old established mode
  e[0x26..0x28].copy_from_slice(&edid::encode_std(1024, 768, 60)); // 48 kHz: must go
  // DTD1 = 1024x768@60 (65 MHz, 48.4 kHz): must be dropped; DTD2 stays 1280x1024@75
  let m = Mode::new("1024x768@60", 65_000, 1024, 320, 24, 136, 768, 38, 3, 6, false);
  e[54..72].copy_from_slice(&edid::build_dtd(&m));
  e[126] = 1;
  edid::fix_checksum(&mut e);
  let mut out = e.to_vec();
  out.extend_from_slice(&[0; 128]);
  out
}

#[test]
fn sanitize_drops_out_of_window_modes() {
  let (out, report) = sanitize(&messy_edid(), &DEFAULT);
  let out = out.unwrap();
  assert!(edid::checksum_ok(&out));
  assert_eq!((out[0x23], out[0x24], out[0x25]), (0, 0x01, 0));
  let first = dtd_at(&out, 0).unwrap();
  assert_eq!((first.hact, first.vact), (1280, 1024)); // promoted to preferred
  for t in dtds(&out) {
    assert!(edid::in_window(&t, &DEFAULT));
  }
  assert_eq!(out[126], 0);
  assert!(report.iter().any(|r| r.contains("dropped DTD 1024x768")));
  assert!(report.iter().any(|r| r.contains("dropped standard 1024x768@60")));
}

#[test]
fn sanitize_rejects_garbage() {
  assert!(sanitize(&[0; 128], &DEFAULT).0.is_none());
}

#[test]
fn sanitize_without_usable_timing_falls_back() {
  let mut e = edid::fallback(&DEFAULT);
  let m = Mode::new("640x480@60", 25_175, 640, 160, 16, 96, 480, 45, 10, 2, false);
  e[54..72].copy_from_slice(&edid::build_dtd(&m));
  e[72..90].copy_from_slice(&edid::dummy_descriptor());
  edid::fix_checksum(&mut e);
  let (out, report) = sanitize(&e, &DEFAULT);
  assert!(out.is_none());
  assert!(report.contains(&"no usable detailed timing left".to_string()));
}

// ---------------------------------------------------------------- experimental modes
const I_MODE: Mode = Mode::new("1920x2160i@71", 202_000, 1920, 605, 40, 176, 1080, 45, 2, 4, true);
const P_MODE: Mode = Mode::new("1440x1080@71", 151_600, 1440, 455, 32, 152, 1080, 45, 1, 3, false);

#[test]
fn interlaced_rejected_by_default() {
  let t = edid::parse_dtd(&edid::build_dtd(&I_MODE)).unwrap();
  assert!(t.interlaced && !edid::in_window(&t, &DEFAULT));
}

#[test]
fn extra_modes_added_when_allowed() {
  let modes = [I_MODE, P_MODE];
  let policy = Policy { allow_interlaced: true, pclk_max_mhz: 205, extra_modes: &modes };
  let (out, report) = sanitize(&edid::fallback(&DEFAULT), &policy);
  let out = out.unwrap();
  assert!(edid::checksum_ok(&out));
  let d = dtds(&out);
  assert_eq!((d[0].hact, d[0].vact), (1600, 1200)); // preferred mode unchanged
  assert_eq!((d[1].hact, d[1].vact, d[1].interlaced), (1920, 1080, true));
  assert_eq!((d[2].hact, d[2].vact), (1440, 1080));
  assert_eq!(d.len(), 3);
  assert_eq!(out[108 + 3], 0xFD); // slot 4 is the range limits
  assert_eq!(out[108 + 9], 21); // range pclk 210 MHz
  assert_ne!(out[0x24] & 0x01, 0); // 1280x1024@75 still offered
  assert!(report.iter().any(|r| r.contains("added extra mode 1920x2160i")));
}

#[test]
fn interlaced_extra_skipped_without_flag() {
  let modes = [I_MODE];
  let policy = Policy { allow_interlaced: false, pclk_max_mhz: 205, extra_modes: &modes };
  let (out, report) = sanitize(&edid::fallback(&DEFAULT), &policy);
  assert!(dtds(&out.unwrap()).iter().all(|t| !t.interlaced));
  assert!(report.iter().any(|r| r.contains("skipped extra mode 1920x2160i")));
}
