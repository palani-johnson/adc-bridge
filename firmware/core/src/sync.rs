//! Sync-rate arithmetic for the Pico's edge counters.

/// H sync rate in kHz from two readings of the PWM slice's free-running 16-bit edge counter
/// taken `elapsed_us` apart. The counter may wrap once between readings (at 83 kHz a 100 ms step
/// is about 8300 edges, far below 65536).
pub fn hsync_khz(prev: u16, now: u16, elapsed_us: u64) -> f32 {
  if elapsed_us == 0 {
    return 0.0;
  }
  now.wrapping_sub(prev) as f32 * 1000.0 / elapsed_us as f32
}

/// V sync rate in Hz from two readings of a 32-bit edge count taken `elapsed_us` apart.
pub fn vsync_hz(prev: u32, now: u32, elapsed_us: u64) -> f32 {
  if elapsed_us == 0 {
    return 0.0;
  }
  now.wrapping_sub(prev) as f32 * 1_000_000.0 / elapsed_us as f32
}
