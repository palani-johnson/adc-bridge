//! Policy settings. Edit to taste; the pin map lives in `pico/src/main.rs`.

use crate::edid::{Mode, Policy};

/// Timing and threshold policy for the display state machine.
#[derive(Clone, Copy, Debug)]
pub struct Config {
  /// 24 V input through 100k/10k.
  pub vin_scale: f32,
  /// VGA pin 9 (+5 V from the dongle) through 10k/15k.
  pub host_5v_scale: f32,
  /// Above this the PC (or the dongle) is on. The DP-to-VGA cable in use gives only 3.13–3.28 V on pin 9 (measured on the board, 29 Nov 2026), thus the limit is well below 5 V.
  pub host_5v_min_v: f32,
  /// Sync window the CRT accepts (kHz). Outside it the bridge does not send the wake command.
  pub h_min_khz: f32,
  pub h_max_khz: f32,
  /// Anything above this counts as "video present".
  pub h_present_khz: f32,
  /// V sync above this, in OFF, powers the display. An unpowered CRT holds H sync low, but V sync still gets through, so after the idle power cut only V sync shows that the PC is sending video again (measured on the board, 29 Nov 2026).
  pub v_present_hz: f32,
  /// After applying 24 V, before talking to the display.
  pub power_settle_ms: u64,
  /// Wake writes per attempt; the display gives no confirmation, so all are sent.
  pub wake_retries: u8,
  pub wake_spacing_ms: u64,
  /// When the display never ACKed a wake write, try again after this.
  pub fault_retry_ms: u64,
  /// No sync for this long = host asleep: send soft-off once.
  pub signal_loss_ms: u64,
  /// Cut 24 V after this long without sync (0 = never).
  pub off_after_ms: u64,
  /// Host +5 V gone this long = PC off: cut 24 V (0 = ignore host +5 V).
  pub host_loss_ms: u64,
  /// A press held this long is a long press (logs the display's EDID).
  pub long_press_ms: u64,
}

impl Config {
  pub const DEFAULT: Config = Config {
    vin_scale: 11.0,
    host_5v_scale: 25.0 / 15.0,
    host_5v_min_v: 2.5,
    h_min_khz: 78.0,
    h_max_khz: 83.0,
    h_present_khz: 10.0,
    v_present_hz: 40.0,
    power_settle_ms: 2_000,
    wake_retries: 5,
    wake_spacing_ms: 2_000,
    fault_retry_ms: 30_000,
    signal_loss_ms: 2_000,
    off_after_ms: 30 * 60 * 1_000,
    host_loss_ms: 3_000,
    long_press_ms: 5_000,
  };
}

impl Default for Config {
  fn default() -> Self {
    Self::DEFAULT
  }
}

/// EDID tools (`edidtool` on the PC, and the long-press EDID dump on the board). The board does not change the EDID that the PC sees. You can load a sanitised copy on the PC as an override.
///
/// `allow_interlaced` keeps interlaced timings that are in the H window. The EDID of the display has no interlaced timings, thus this setting is important mostly for `extra_modes`. Some DP-to-VGA cables pass an interlaced stream and some do not, so test the cable.
/// `pclk_max_mhz` is the maximum EDID pixel clock. Set it to the maximum of the DAC in the cable.
pub const EDID_POLICY: Policy<'static> =
  Policy { allow_interlaced: false, pclk_max_mhz: 180, extra_modes: EXTRA_MODES };

/// Modes that the EDID gets after the preferred mode (the EDID has space for two more). For interlaced modes, the vertical values are for each field. All of these modes are approximately 80 kHz horizontal.
pub const EXTRA_MODES: &[Mode] = &[
  // 4:3, 151.6 MHz:
  // Mode::new("1440x1080@71", 151_600, 1440, 455, 32, 152, 1080, 45, 1, 3, false),
  // needs allow_interlaced and pclk_max_mhz = 205:
  // Mode::new("1920x2160i@71", 202_000, 1920, 605, 40, 176, 1080, 45, 2, 4, true),
];
