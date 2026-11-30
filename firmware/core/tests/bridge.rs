//! The display state machine on a simulated board (was tests/fake_machine.py).

use adc_bridge_core::bridge::{Bridge, Hardware, STEP_MS, State};
use adc_bridge_core::config::Config;
use adc_bridge_core::edid::{self, Edid, Policy};

const WAKE: [u8; 7] = [0x51, 0x84, 0x03, 0xD6, 0x00, 0x01, 0x6F];
const SOFT_OFF: [u8; 7] = [0x51, 0x84, 0x03, 0xD6, 0x00, 0x04, 0x6A];

/// The simulated world: clock, sync rate, host +5 V, buttons and the display on DDC.
struct Sim {
  t_ms: u64,
  hsync_khz: f32,
  /// H sync rate over the last step, as the PWM counter would measure it.
  measured_khz: f32,
  vsync_hz: f32,
  /// The real CRT: while it has no 24 V it holds H sync low, so the Pico measures 0 kHz. V sync gets through.
  crt_holds_h_low: bool,
  host_5v: bool,
  mon_en: bool,
  display_on: bool,
  display_answers: bool,
  /// Every DDC/CI packet the display ACKed.
  writes: Vec<Vec<u8>>,
  edid: Option<Edid>,
  front_pressed: bool,
  wake_pressed: bool,
  /// (green, amber) as last set.
  leds: (bool, bool),
  /// A flaky bus: this many DDC/CI writes fail before each one that gets through.
  fail_before_each: u32,
  failed_in_a_row: u32,
}

impl Sim {
  fn new() -> Sim {
    Sim {
      t_ms: 0,
      hsync_khz: 0.0,
      measured_khz: 0.0,
      vsync_hz: 0.0,
      crt_holds_h_low: false,
      host_5v: false,
      mon_en: false,
      display_on: false,
      display_answers: true,
      writes: Vec::new(),
      edid: None,
      front_pressed: false,
      wake_pressed: false,
      leds: (false, false),
      fail_before_each: 0,
      failed_in_a_row: 0,
    }
  }

  fn advance(&mut self, ms: u64) {
    self.t_ms += ms;
    let held_low = self.crt_holds_h_low && !self.mon_en;
    self.measured_khz = if held_low { 0.0 } else { self.hsync_khz };
    if !self.mon_en {
      self.display_on = false;
    }
  }

  fn answers(&self, addr: u8) -> bool {
    self.mon_en && self.display_answers && (addr == 0x37 || addr == 0x50)
  }

  fn wakes(&self) -> usize {
    self.writes.iter().filter(|w| **w == WAKE).count()
  }

  fn soft_offs(&self) -> usize {
    self.writes.iter().filter(|w| **w == SOFT_OFF).count()
  }
}

impl Hardware for Sim {
  fn set_display_power(&mut self, on: bool) {
    self.mon_en = on;
  }

  fn display_power(&self) -> bool {
    self.mon_en
  }

  fn set_leds(&mut self, green: bool, amber: bool) {
    self.leds = (green, amber);
  }

  fn front_button(&mut self) -> bool {
    // As on the board: the display's button gives a signal only while the display has 24 V.
    self.front_pressed && self.mon_en
  }

  fn wake_button(&mut self) -> bool {
    self.wake_pressed
  }

  fn vin_pin_volts(&mut self) -> f32 {
    24.0 / 11.0
  }

  fn host_pin_volts(&mut self) -> f32 {
    if self.host_5v { 5.0 * 15.0 / 25.0 } else { 0.0 }
  }

  fn i2c_write(&mut self, addr: u8, data: &[u8]) -> bool {
    if !self.answers(addr) {
      return false;
    }
    if addr == 0x37 && self.failed_in_a_row < self.fail_before_each {
      self.failed_in_a_row += 1;
      return false;
    }
    self.failed_in_a_row = 0;
    if addr == 0x37 && !data.is_empty() {
      self.writes.push(data.to_vec());
      if data == WAKE {
        self.display_on = true;
      } else if data == SOFT_OFF {
        self.display_on = false;
      }
    }
    true
  }

  fn i2c_write_read(&mut self, addr: u8, data: &[u8], buf: &mut [u8]) -> bool {
    let (true, Some(e)) = (self.answers(addr), self.edid) else { return false };
    let off = data.first().copied().unwrap_or(0) as usize;
    buf.copy_from_slice(&e[off..off + buf.len()]);
    true
  }

  fn delay_ms(&mut self, ms: u32) {
    self.advance(ms as u64);
  }
}

fn start(cfg: Config, host_5v: bool) -> (Bridge, Sim) {
  start_at(cfg, host_5v, 0)
}

fn start_at(cfg: Config, host_5v: bool, t_ms: u64) -> (Bridge, Sim) {
  let mut sim = Sim::new();
  sim.t_ms = t_ms;
  sim.host_5v = host_5v;
  let mut br = Bridge::new(cfg);
  br.boot(&mut sim, t_ms);
  (br, sim)
}

fn run(br: &mut Bridge, sim: &mut Sim, seconds: f32) {
  for _ in 0..(seconds * 10.0) as u32 {
    let (now, khz, hz) = (sim.t_ms, sim.measured_khz, sim.vsync_hz);
    br.step(sim, now, khz, hz);
    sim.advance(STEP_MS);
  }
}

#[derive(Clone, Copy)]
enum Button {
  Front,
  Wake,
}

fn press(br: &mut Bridge, sim: &mut Sim, b: Button) {
  let set = |sim: &mut Sim, v| match b {
    Button::Front => sim.front_pressed = v,
    Button::Wake => sim.wake_pressed = v,
  };
  set(sim, true);
  run(br, sim, 0.3);
  set(sim, false);
  run(br, sim, 0.2);
}

/// Sync in the window, 24 V on: after settling, every wake write goes out.
fn woken(cfg: &Config) -> f32 {
  (cfg.power_settle_ms + cfg.wake_spacing_ms * cfg.wake_retries as u64) as f32 / 1000.0 + 1.0
}

const CFG: Config = Config::DEFAULT;

#[test]
fn host_5v_powers_and_wakes() {
  let (mut br, mut sim) = start(CFG, true);
  assert!(sim.mon_en && br.state() == State::Settling);
  sim.hsync_khz = 80.0;
  run(&mut br, &mut sim, woken(&CFG));
  assert!(br.state() == State::Active && sim.display_on);
  assert_eq!(sim.wakes(), CFG.wake_retries as usize);
}

#[test]
fn sync_powers_display_when_off() {
  let (mut br, mut sim) = start(CFG, false);
  assert!(br.state() == State::Off && !sim.mon_en);
  sim.hsync_khz = 80.0;
  run(&mut br, &mut sim, woken(&CFG));
  assert!(br.state() == State::Active && sim.mon_en && sim.display_on);
}

#[test]
fn wake_button_powers_display_when_off() {
  let (mut br, mut sim) = start(CFG, false);
  press(&mut br, &mut sim, Button::Wake);
  assert!(sim.mon_en && br.state() == State::Settling);
  run(&mut br, &mut sim, CFG.power_settle_ms as f32 / 1000.0 + 0.5);
  assert!(br.state() == State::Standby && sim.wakes() == 0); // no sync yet, nothing sent
}

#[test]
fn front_button_never_turns_display_off() {
  let (mut br, mut sim) = start(CFG, true);
  sim.hsync_khz = 80.0;
  run(&mut br, &mut sim, woken(&CFG));
  press(&mut br, &mut sim, Button::Front);
  run(&mut br, &mut sim, 2.0);
  assert!(br.state() == State::Active && sim.mon_en && sim.display_on);
  assert_eq!(sim.soft_offs(), 0);
}

#[test]
fn front_button_wakes_from_fault_without_waiting_for_the_retry() {
  let (mut br, mut sim) = start(CFG, true);
  sim.display_answers = false;
  sim.hsync_khz = 80.0;
  run(&mut br, &mut sim, woken(&CFG) + 1.0);
  assert_eq!(br.state(), State::Fault);
  sim.display_answers = true;
  press(&mut br, &mut sim, Button::Front);
  // well before fault_retry_ms (30 s)
  run(&mut br, &mut sim, (CFG.wake_spacing_ms * CFG.wake_retries as u64) as f32 / 1000.0 + 1.0);
  assert!(br.state() == State::Active && sim.display_on);
}

#[test]
fn wake_only_in_window_and_retries_stop() {
  let (mut br, mut sim) = start(CFG, true);
  sim.hsync_khz = 48.4; // 1024x768@60: the CRT cannot sync it
  run(&mut br, &mut sim, 15.0);
  assert!(sim.writes.is_empty() && br.state() == State::Standby && sim.mon_en);
  sim.hsync_khz = 80.0;
  run(&mut br, &mut sim, (CFG.wake_spacing_ms * CFG.wake_retries as u64) as f32 / 1000.0 + 1.0);
  assert!(sim.wakes() == CFG.wake_retries as usize && br.state() == State::Active);
  run(&mut br, &mut sim, 20.0);
  assert_eq!(sim.wakes(), CFG.wake_retries as usize); // no more writes once done
}

#[test]
fn soft_off_once_on_signal_loss_then_rewake() {
  let (mut br, mut sim) = start(CFG, true);
  sim.hsync_khz = 80.0;
  run(&mut br, &mut sim, woken(&CFG));
  sim.hsync_khz = 0.0;
  run(&mut br, &mut sim, CFG.signal_loss_ms as f32 / 1000.0 + 5.0);
  assert!(sim.soft_offs() == 1 && br.state() == State::Standby && !sim.display_on);
  assert!(sim.mon_en); // 24 V stays on for now
  sim.hsync_khz = 80.0;
  run(&mut br, &mut sim, (CFG.wake_spacing_ms * CFG.wake_retries as u64) as f32 / 1000.0 + 1.0);
  assert!(br.state() == State::Active && sim.display_on);
  assert_eq!(sim.wakes(), 2 * CFG.wake_retries as usize);
}

#[test]
fn power_cut_after_idle_and_rewake() {
  let cfg = Config { off_after_ms: 60_000, ..CFG };
  let (mut br, mut sim) = start(cfg, true);
  sim.hsync_khz = 80.0;
  run(&mut br, &mut sim, woken(&cfg));
  sim.hsync_khz = 0.0;
  run(&mut br, &mut sim, 65.0);
  assert!(br.state() == State::Off && !sim.mon_en);
  run(&mut br, &mut sim, 10.0);
  assert_eq!(br.state(), State::Off); // host +5 V still on: no re-power
  sim.hsync_khz = 80.0;
  run(&mut br, &mut sim, woken(&cfg));
  assert!(br.state() == State::Active && sim.mon_en);
}

#[test]
fn vsync_powers_display_after_idle_cut_while_crt_holds_h_low() {
  // As measured on the board: the host +5 V stays on while the PC sleeps, and the unpowered CRT holds H sync low. Thus only V sync can show that the PC is awake again.
  let cfg = Config { off_after_ms: 60_000, ..CFG };
  let (mut br, mut sim) = start(cfg, true);
  sim.crt_holds_h_low = true;
  sim.hsync_khz = 80.0;
  sim.vsync_hz = 75.0;
  run(&mut br, &mut sim, woken(&cfg));
  assert_eq!(br.state(), State::Active);
  // PC sleeps: no sync, power cut after off_after_ms
  sim.hsync_khz = 0.0;
  sim.vsync_hz = 0.0;
  run(&mut br, &mut sim, 65.0);
  assert!(br.state() == State::Off && !sim.mon_en);
  // PC wakes: the dongle sends both syncs, but the Pico sees only V until the CRT has power
  sim.hsync_khz = 80.0;
  sim.vsync_hz = 75.0;
  run(&mut br, &mut sim, 0.5);
  assert!(br.state() == State::Settling && sim.mon_en);
  run(&mut br, &mut sim, woken(&cfg));
  assert!(br.state() == State::Active && sim.display_on);
  assert_eq!(sim.wakes(), 2 * cfg.wake_retries as usize);
}

#[test]
fn vsync_does_not_undo_held_off() {
  let (mut br, mut sim) = start(CFG, true);
  sim.hsync_khz = 80.0;
  sim.vsync_hz = 75.0;
  run(&mut br, &mut sim, woken(&CFG));
  press(&mut br, &mut sim, Button::Wake);
  run(&mut br, &mut sim, 10.0);
  assert!(br.state() == State::HeldOff && !sim.mon_en);
}

#[test]
fn timers_work_past_u32_milliseconds() {
  // A u32 millisecond clock would wrap after ~49.7 days; time here is a u64.
  let cfg = Config { off_after_ms: 60_000, ..CFG };
  let (mut br, mut sim) = start_at(cfg, true, u32::MAX as u64 - 30_000);
  sim.hsync_khz = 80.0;
  run(&mut br, &mut sim, woken(&cfg));
  sim.hsync_khz = 0.0;
  run(&mut br, &mut sim, 65.0);
  assert!(br.state() == State::Off && !sim.mon_en);
}

#[test]
fn power_cut_when_host_5v_goes_away() {
  let (mut br, mut sim) = start(CFG, true);
  sim.hsync_khz = 80.0;
  run(&mut br, &mut sim, woken(&CFG));
  sim.host_5v = false;
  sim.hsync_khz = 0.0;
  run(&mut br, &mut sim, CFG.host_loss_ms as f32 / 1000.0 - 1.0);
  assert!(sim.mon_en); // short dropouts are ignored
  run(&mut br, &mut sim, 2.0);
  assert!(br.state() == State::Off && !sim.mon_en);
  sim.host_5v = true;
  run(&mut br, &mut sim, 0.5);
  assert!(sim.mon_en && br.state() == State::Settling);
}

#[test]
fn button_toggles_off_and_back_on() {
  let (mut br, mut sim) = start(CFG, true);
  sim.hsync_khz = 80.0;
  run(&mut br, &mut sim, woken(&CFG));
  press(&mut br, &mut sim, Button::Wake);
  assert!(br.state() == State::HeldOff && !sim.mon_en);
  assert_eq!(sim.soft_offs(), 1);
  run(&mut br, &mut sim, 10.0);
  assert_eq!(br.state(), State::HeldOff); // sync alone does not undo it
  press(&mut br, &mut sim, Button::Wake);
  run(&mut br, &mut sim, woken(&CFG));
  assert!(br.state() == State::Active && sim.display_on);
}

#[test]
fn long_press_does_not_toggle() {
  let (mut br, mut sim) = start(CFG, true);
  sim.hsync_khz = 80.0;
  run(&mut br, &mut sim, woken(&CFG));
  sim.wake_pressed = true;
  run(&mut br, &mut sim, CFG.long_press_ms as f32 / 1000.0 + 1.0);
  sim.wake_pressed = false;
  run(&mut br, &mut sim, 0.5);
  assert!(br.state() == State::Active && sim.mon_en); // logged the EDID, nothing else
}

#[test]
fn fault_when_display_never_acks_then_retry() {
  let (mut br, mut sim) = start(CFG, true);
  sim.display_answers = false;
  sim.hsync_khz = 80.0;
  run(&mut br, &mut sim, woken(&CFG) + 5.0);
  assert_eq!(br.state(), State::Fault);
  sim.display_answers = true;
  run(&mut br, &mut sim, CFG.fault_retry_ms as f32 / 1000.0 + woken(&CFG));
  assert!(br.state() == State::Active && sim.display_on);
}

#[test]
fn reads_display_edid() {
  let (br, mut sim) = start(CFG, true);
  sim.edid = Some(edid::fallback(&Policy::DEFAULT));
  assert_eq!(br.read_edid(&mut sim), sim.edid);
}

// ---------------------------------------------------------------- LEDs

/// Steps for `seconds` and counts the steps each LED was on: (green, amber, steps).
fn leds_on(br: &mut Bridge, sim: &mut Sim, seconds: f32) -> (usize, usize, usize) {
  let (mut green, mut amber, mut steps) = (0, 0, 0);
  for _ in 0..(seconds * 10.0) as u32 {
    let (now, khz, hz) = (sim.t_ms, sim.measured_khz, sim.vsync_hz);
    br.step(sim, now, khz, hz);
    sim.advance(STEP_MS);
    green += sim.leds.0 as usize;
    amber += sim.leds.1 as usize;
    steps += 1;
  }
  (green, amber, steps)
}

#[test]
fn leds_waking_then_active() {
  let (mut br, mut sim) = start(CFG, true);
  sim.hsync_khz = 80.0;
  run(&mut br, &mut sim, 3.0);
  assert_eq!(br.state(), State::Waking);
  assert_eq!(leds_on(&mut br, &mut sim, 2.0), (0, 10, 20)); // amber blinks, half on
  run(&mut br, &mut sim, woken(&CFG));
  assert_eq!(br.state(), State::Active);
  assert_eq!(leds_on(&mut br, &mut sim, 2.0), (20, 0, 20)); // green solid
}

#[test]
fn leds_standby_blink_and_unsupported_mode() {
  let (mut br, mut sim) = start(CFG, true);
  run(&mut br, &mut sim, 3.0);
  assert_eq!(br.state(), State::Standby);
  assert_eq!(leds_on(&mut br, &mut sim, 4.0), (4, 0, 40)); // brief green blink every 2 s
  sim.hsync_khz = 48.4; // a mode the CRT cannot sync
  run(&mut br, &mut sim, 0.2);
  assert_eq!(leds_on(&mut br, &mut sim, 2.0), (2, 4, 20)); // amber double blink every second
}

#[test]
fn leds_fault_fast_flash() {
  let (mut br, mut sim) = start(CFG, true);
  sim.display_answers = false;
  sim.hsync_khz = 80.0;
  run(&mut br, &mut sim, woken(&CFG) + 5.0);
  assert_eq!(br.state(), State::Fault);
  assert_eq!(leds_on(&mut br, &mut sim, 2.0), (0, 10, 20)); // amber 2 steps on, 2 off
}

// ---------------------------------------------------------------- more state machine

#[test]
fn flaky_bus_retries_each_write() {
  // two failures before each write still gets every packet through (three tries per write)
  let (mut br, mut sim) = start(CFG, true);
  sim.fail_before_each = 2;
  sim.hsync_khz = 80.0;
  run(&mut br, &mut sim, woken(&CFG) + 2.0);
  assert!(br.state() == State::Active && sim.display_on);
  assert_eq!(sim.wakes(), CFG.wake_retries as usize);

  // three failures before each success: attempts 1, 3 and 5 use all three tries and the report is NACK. Attempts 2 and 4 pass on the first try. One ACK is sufficient for Active
  let (mut br, mut sim) = start(CFG, true);
  sim.fail_before_each = 3;
  sim.hsync_khz = 80.0;
  run(&mut br, &mut sim, woken(&CFG) + 2.0);
  assert!(br.state() == State::Active && sim.display_on);
  assert_eq!(sim.wakes(), 2);
}

#[test]
fn unsupported_mode_while_active_goes_to_standby_without_soft_off() {
  let (mut br, mut sim) = start(CFG, true);
  sim.hsync_khz = 80.0;
  run(&mut br, &mut sim, woken(&CFG));
  sim.hsync_khz = 48.4;
  run(&mut br, &mut sim, 2.0);
  assert!(br.state() == State::Standby && sim.mon_en);
  assert_eq!(sim.soft_offs(), 0);
  sim.hsync_khz = 80.0;
  run(&mut br, &mut sim, (CFG.wake_spacing_ms * CFG.wake_retries as u64) as f32 / 1000.0 + 1.0);
  assert!(br.state() == State::Active && sim.wakes() == 2 * CFG.wake_retries as usize);
}

#[test]
fn held_off_powers_up_when_the_pc_comes_back() {
  let (mut br, mut sim) = start(CFG, true);
  sim.hsync_khz = 80.0;
  run(&mut br, &mut sim, woken(&CFG));
  press(&mut br, &mut sim, Button::Wake);
  assert_eq!(br.state(), State::HeldOff);
  sim.host_5v = false;
  sim.hsync_khz = 0.0;
  run(&mut br, &mut sim, 5.0);
  assert!(br.state() == State::HeldOff && !sim.mon_en);
  sim.host_5v = true;
  run(&mut br, &mut sim, 0.5);
  assert!(br.state() == State::Settling && sim.mon_en);
}

#[test]
fn off_after_zero_never_cuts_power() {
  let cfg = Config { off_after_ms: 0, ..CFG };
  let (mut br, mut sim) = start(cfg, true);
  sim.hsync_khz = 80.0;
  run(&mut br, &mut sim, woken(&cfg));
  sim.hsync_khz = 0.0;
  run(&mut br, &mut sim, 40.0 * 60.0); // well past the default 30 min
  assert!(br.state() == State::Standby && sim.mon_en);
}

#[test]
fn host_loss_zero_ignores_host_5v() {
  let cfg = Config { host_loss_ms: 0, ..CFG };
  let (mut br, mut sim) = start(cfg, true);
  sim.hsync_khz = 80.0;
  run(&mut br, &mut sim, woken(&cfg));
  sim.host_5v = false;
  run(&mut br, &mut sim, 10.0);
  assert!(br.state() == State::Active && sim.mon_en);
}

#[test]
fn press_shorter_than_long_press_toggles() {
  let hold = (CFG.long_press_ms - STEP_MS) as f32 / 1000.0; // 4.9 s
  let (mut br, mut sim) = start(CFG, true);
  sim.hsync_khz = 80.0;
  run(&mut br, &mut sim, woken(&CFG));
  sim.wake_pressed = true;
  run(&mut br, &mut sim, hold);
  sim.wake_pressed = false;
  run(&mut br, &mut sim, 0.2);
  assert!(br.state() == State::HeldOff && !sim.mon_en);
}

#[test]
fn press_reaching_long_press_does_not_toggle() {
  let hold = CFG.long_press_ms as f32 / 1000.0; // exactly 5 s
  let (mut br, mut sim) = start(CFG, true);
  sim.hsync_khz = 80.0;
  run(&mut br, &mut sim, woken(&CFG));
  sim.wake_pressed = true;
  run(&mut br, &mut sim, hold);
  sim.wake_pressed = false;
  run(&mut br, &mut sim, 0.2);
  assert!(br.state() == State::Active && sim.mon_en);
}
