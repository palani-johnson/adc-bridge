use adc_bridge_core::sync::{hsync_khz, vsync_hz};

fn close(a: f32, b: f32) -> bool {
  (a - b).abs() < 0.01
}

#[test]
fn hsync_rate_from_counter_steps() {
  // 81.25 kHz over a 100 ms step is 8125 edges
  assert!(close(hsync_khz(1000, 9125, 100_000), 81.25));
  // and over a step that ran a little long
  assert!(close(hsync_khz(0, 8125, 100_500), 80.846));
}

#[test]
fn hsync_rate_across_counter_wrap() {
  // the 16-bit counter wraps between readings: 65000 -> 7589 is 8125 edges
  assert!(close(hsync_khz(65_000, 7_589, 100_000), 81.25));
}

#[test]
fn hsync_rate_without_signal_or_time() {
  assert_eq!(hsync_khz(4242, 4242, 100_000), 0.0);
  assert_eq!(hsync_khz(0, 8125, 0), 0.0);
}

#[test]
fn vsync_rate_including_wrap() {
  assert!(close(vsync_hz(0, 650, 10_000_000), 65.0));
  assert!(close(vsync_hz(u32::MAX - 99, 550, 10_000_000), 65.0));
  assert_eq!(vsync_hz(0, 650, 0), 0.0);
}
