//! A `fmt::Write` sink that sends each line to the `log` crate (the Pico's USB log).

use core::fmt;

/// Collects text and logs it at info level one line at a time. Lines longer than the buffer are
/// split.
pub struct LogLines {
  buf: [u8; 120],
  len: usize,
}

impl LogLines {
  pub const fn new() -> LogLines {
    LogLines { buf: [0; 120], len: 0 }
  }

  /// Logs whatever is left without a trailing newline.
  pub fn flush(&mut self) {
    if self.len > 0 {
      log::info!("{}", core::str::from_utf8(&self.buf[..self.len]).unwrap_or("?"));
      self.len = 0;
    }
  }
}

impl Default for LogLines {
  fn default() -> Self {
    Self::new()
  }
}

impl fmt::Write for LogLines {
  fn write_str(&mut self, s: &str) -> fmt::Result {
    for c in s.chars() {
      if c == '\n' {
        self.flush();
        continue;
      }
      let mut tmp = [0u8; 4];
      let bytes = c.encode_utf8(&mut tmp).as_bytes();
      if self.len + bytes.len() > self.buf.len() {
        self.flush();
      }
      self.buf[self.len..self.len + bytes.len()].copy_from_slice(bytes);
      self.len += bytes.len();
    }
    Ok(())
  }
}
