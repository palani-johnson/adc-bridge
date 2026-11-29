//! Sync-rate arithmetic for the Pico's edge counters.

/// H sync rate in kHz, from two readings of the free-running 16-bit edge counter of the PWM slice, `elapsed_us` apart. The counter can wrap one time between readings (at 83 kHz, a 100 ms step is approximately 8300 edges, much less than 65536).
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
