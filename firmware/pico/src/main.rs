//! ADC bridge firmware for the Raspberry Pi Pico (RP2040), rev B board.
//!
//! Connects the pins of the board to the state machine in `adc-bridge-core` and steps it at 10 Hz. The log goes to the USB port of the Pico as a serial device (any terminal, any baud rate). The log gets a status line each 10 s. A long press on a button logs the EDID of the display.
//!
//! Pin map (must match the gpio map in hardware/schematic/adc_bridge.py):
//!
//! | GPIO | Use |
//! | --- | --- |
//! | GP2 / GP3 | I2C1 SDA / SCL -> BSS138 shifters -> display DDC (5 V, shared with the VGA cable) |
//! | GP7 | H sync, PWM slice 3 channel B as an edge counter |
//! | GP8 | V sync |
//! | GP9 | MON_EN: high = 24 V to the display |
//! | GP11 | Display front button (ADC pin 13), active low, external 10k pull-up |
//! | GP13 / GP14 | Green (display active) / amber (status, fault) LED |
//! | GP15 | On-board WAKE button, active low |
//! | GP26 / ADC0 | Host +5 V (VGA pin 9) through 10k/15k |
//! | GP27 / ADC1 | 24 V input through 100k/10k |

#![no_std]
#![no_main]

use adc_bridge_core::bridge::{Bridge, Hardware, STEP_MS};
use adc_bridge_core::config::Config;
use adc_bridge_core::sync;
use embassy_executor::Spawner;
use embassy_rp::adc::{self, Adc, Channel};
use embassy_rp::bind_interrupts;
use embassy_rp::gpio::{Input, Level, Output, Pull};
use embassy_rp::i2c::{self, I2c};
use embassy_rp::peripherals::{I2C1, USB};
use embassy_rp::pwm::{self, InputMode, Pwm};
use embassy_rp::usb::{self, Driver};
use embassy_rp::watchdog::Watchdog;
use embassy_time::{Duration, Instant, Ticker, Timer, block_for};
use embassy_usb_logger::ReceiverHandler;
use panic_reset as _;
use portable_atomic::{AtomicBool, AtomicU32, Ordering};

bind_interrupts!(struct Irqs {
  USBCTRL_IRQ => usb::InterruptHandler<USB>;
});

/// Hardware watchdog: resets the Pico if the main loop stalls for this long.
const USE_WATCHDOG: bool = true;
const WATCHDOG_PERIOD: Duration = Duration::from_secs(8);
/// DDC runs at 50 kHz; the bus has its own 4.7k pull-ups, so the Pico's are off.
const I2C_HZ: u32 = 50_000;

static VSYNC_EDGES: AtomicU32 = AtomicU32::new(0);

/// Text that the PC writes to the USB serial port to restart the Pico in BOOTSEL mode. Thus `just firmware flash` can flash a running Pico without the BOOTSEL button.
const BOOTSEL_COMMAND: &[u8] = b"bootsel";
/// Text that the PC writes to the USB serial port to get one sync pad scan (`just firmware sync-check`).
const PADS_COMMAND: &[u8] = b"pads";

/// Set by the `pads` command; the main loop does one pad scan and clears it.
static PADS_REQUESTED: AtomicBool = AtomicBool::new(false);

/// Receives data from the PC on the USB serial port of the logger.
struct Commands;

fn contains(data: &[u8], command: &[u8]) -> bool {
  data.windows(command.len()).any(|w| w == command)
}

impl ReceiverHandler for Commands {
  async fn handle_data(&self, data: &[u8]) {
    if contains(data, BOOTSEL_COMMAND) {
      // The ROM function restarts the chip into the USB bootloader (the RPI-RP2 drive) and does not return.
      embassy_rp::rom_data::reset_to_usb_boot(0, 0);
    }
    if contains(data, PADS_COMMAND) {
      PADS_REQUESTED.store(true, Ordering::Relaxed);
    }
  }

  fn new() -> Self {
    Self
  }
}

#[embassy_executor::task]
async fn logger_task(driver: Driver<'static, USB>) {
  embassy_usb_logger::run!(1024, log::LevelFilter::Info, driver, Commands);
}

/// Diagnostic for the sync inputs: reads the level of one GPIO directly from its pad, without the PWM counter or the edge task. It reads for `samples` loops and returns (rising edges, fraction of samples high, elapsed µs). The SIO input register shows the level of each pad, whatever peripheral the pin is assigned to (RP2040 datasheet, 2.3.1.2 "GPIO Control").
fn pad_scan(gpio: u32, samples: u32) -> (u32, f32, u64) {
  let mask = 1 << gpio;
  let sio = embassy_rp::pac::SIO;
  let (mut edges, mut high) = (0u32, 0u32);
  let mut last = sio.gpio_in(0).read() & mask != 0;
  let t0 = Instant::now();
  for _ in 0..samples {
    let now = sio.gpio_in(0).read() & mask != 0;
    edges += u32::from(now && !last);
    high += u32::from(now);
    last = now;
  }
  let us = (Instant::now() - t0).as_micros();
  (edges, high as f32 / samples as f32, us)
}

/// Level of one GPIO pad, read the same way as `pad_scan`.
fn pad_high(gpio: u32) -> bool {
  embassy_rp::pac::SIO.gpio_in(0).read() & (1 << gpio) != 0
}

/// Logs a pad scan of GP7 (H sync, about 3.4 ms: about 270 edges at 80 kHz) and GP8 (V sync, about 170 ms: about 13 edges at 75 Hz). GP8 has a working sync signal, so its line shows that the scan itself is correct. Only on the `pads` command, because the scan stops the main loop and the V sync count for about 170 ms.
fn log_sync_pads(pwm_count: u16) {
  let (h_edges, h_high, h_us) = pad_scan(7, 20_000);
  let (v_edges, v_high, v_us) = pad_scan(8, 1_000_000);
  let level = |gpio| if pad_high(gpio) { "high" } else { "LOW" };
  log::info!(
    "pads: GP7 {h_edges} edges, high {:.1} % in {h_us} us (PWM counter {pwm_count})  GP8 {v_edges} edges, high {:.1} % in {v_us} us  GP11 front {}  GP15 wake {}",
    h_high * 100.0,
    v_high * 100.0,
    level(11),
    level(15)
  );
}

/// Counts V sync edges (about 65 per second) for the status line.
#[embassy_executor::task]
async fn vsync_task(mut pin: Input<'static>) {
  loop {
    pin.wait_for_rising_edge().await;
    VSYNC_EDGES.fetch_add(1, Ordering::Relaxed);
  }
}

struct Board {
  mon_en: Output<'static>,
  led_green: Output<'static>,
  led_amber: Output<'static>,
  front: Input<'static>,
  wake: Input<'static>,
  i2c: I2c<'static, I2C1, i2c::Blocking>,
  adc: Adc<'static, adc::Blocking>,
  adc_host: Channel<'static>,
  adc_vin: Channel<'static>,
  watchdog: Option<Watchdog>,
}

impl Board {
  fn feed(&mut self) {
    if let Some(w) = &mut self.watchdog {
      w.feed(WATCHDOG_PERIOD);
    }
  }
}

fn pin_volts(adc: &mut Adc<'static, adc::Blocking>, ch: &mut Channel<'static>) -> f32 {
  // 12-bit reading against the 3.3 V reference
  adc.blocking_read(ch).map_or(0.0, |raw| raw as f32 * 3.3 / 4095.0)
}

impl Hardware for Board {
  fn set_display_power(&mut self, on: bool) {
    self.mon_en.set_level(Level::from(on));
  }

  fn display_power(&self) -> bool {
    self.mon_en.is_set_high()
  }

  fn set_leds(&mut self, green: bool, amber: bool) {
    self.led_green.set_level(Level::from(green));
    self.led_amber.set_level(Level::from(amber));
  }

  fn front_button(&mut self) -> bool {
    self.front.is_low()
  }

  fn wake_button(&mut self) -> bool {
    self.wake.is_low()
  }

  fn vin_pin_volts(&mut self) -> f32 {
    pin_volts(&mut self.adc, &mut self.adc_vin)
  }

  fn host_pin_volts(&mut self) -> f32 {
    pin_volts(&mut self.adc, &mut self.adc_host)
  }

  fn i2c_write(&mut self, addr: u8, data: &[u8]) -> bool {
    self.i2c.blocking_write(addr, data).is_ok()
  }

  fn i2c_write_read(&mut self, addr: u8, data: &[u8], buf: &mut [u8]) -> bool {
    self.i2c.blocking_write_read(addr, data, buf).is_ok()
  }

  fn delay_ms(&mut self, ms: u32) {
    let mut left = ms;
    while left > 0 {
      let step = left.min(500);
      block_for(Duration::from_millis(step as u64));
      left -= step;
      self.feed();
    }
  }
}

fn now_ms() -> u64 {
  Instant::now().as_millis()
}

#[embassy_executor::main]
async fn main(spawner: Spawner) {
  let p = embassy_rp::init(Default::default());
  spawner.spawn(logger_task(Driver::new(p.USB, Irqs)).unwrap());
  spawner.spawn(vsync_task(Input::new(p.PIN_8, Pull::None)).unwrap());

  let mut i2c_cfg = i2c::Config::default();
  i2c_cfg.frequency = I2C_HZ;
  i2c_cfg.sda_pullup = false;
  i2c_cfg.scl_pullup = false;
  let hsync = Pwm::new_input(
    p.PWM_SLICE3,
    p.PIN_7,
    Pull::None,
    InputMode::RisingEdge,
    pwm::Config::default(),
  );

  let mut board = Board {
    mon_en: Output::new(p.PIN_9, Level::Low),
    led_green: Output::new(p.PIN_13, Level::Low),
    led_amber: Output::new(p.PIN_14, Level::Low),
    front: Input::new(p.PIN_11, Pull::None),
    wake: Input::new(p.PIN_15, Pull::Up),
    i2c: I2c::new_blocking(p.I2C1, p.PIN_3, p.PIN_2, i2c_cfg),
    adc: Adc::new_blocking(p.ADC, adc::Config::default()),
    adc_host: Channel::new_pin(p.PIN_26, Pull::None),
    adc_vin: Channel::new_pin(p.PIN_27, Pull::None),
    watchdog: None,
  };
  if USE_WATCHDOG {
    let mut w = Watchdog::new(p.WATCHDOG);
    w.start(WATCHDOG_PERIOD);
    board.watchdog = Some(w);
  }

  // Give a connected PC a moment to open the USB serial port so the start-up lines show.
  Timer::after_millis(1_500).await;
  board.feed();

  let mut bridge = Bridge::new(Config::DEFAULT);
  bridge.boot(&mut board, now_ms());

  let mut ticker = Ticker::every(Duration::from_millis(STEP_MS));
  let (mut h_last, mut h_t) = (hsync.counter(), Instant::now());
  let (mut v_last, mut v_t) = (VSYNC_EDGES.load(Ordering::Relaxed), Instant::now());
  let (mut vs_last, mut vs_t) = (v_last, v_t);
  let mut steps: u32 = 0;
  loop {
    ticker.next().await;

    // H sync: edges counted by the PWM slice since the last step.
    let (count, t) = (hsync.counter(), Instant::now());
    let khz = sync::hsync_khz(h_last, count, (t - h_t).as_micros());
    (h_last, h_t) = (count, t);
    // V sync over the same step (about 7 edges at 75 Hz), for the power-up check.
    let (edges, t) = (VSYNC_EDGES.load(Ordering::Relaxed), Instant::now());
    let v_step_hz = sync::vsync_hz(vs_last, edges, (t - vs_t).as_micros());
    (vs_last, vs_t) = (edges, t);

    bridge.step(&mut board, now_ms(), khz, v_step_hz);
    board.feed();

    steps = steps.wrapping_add(1);
    if steps.is_multiple_of(100) {
      let (edges, t) = (VSYNC_EDGES.load(Ordering::Relaxed), Instant::now());
      let hz = sync::vsync_hz(v_last, edges, (t - v_t).as_micros());
      (v_last, v_t) = (edges, t);
      log::info!("{}  V {hz:.1} Hz", bridge.status(&mut board));
    }

    if PADS_REQUESTED.swap(false, Ordering::Relaxed) {
      log_sync_pads(hsync.counter());
      board.feed();
      // The V edge task did not run during the scan: start the next step's V measurement after it.
      (vs_last, vs_t) = (VSYNC_EDGES.load(Ordering::Relaxed), Instant::now());
    }
  }
}
