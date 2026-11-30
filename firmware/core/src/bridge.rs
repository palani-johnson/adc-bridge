//! Display controller for the ADC bridge, rev B.
//!
//! State machine, stepped at 10 Hz by the Pico's main loop:
//!
//! ```text
//!   Off --host +5 V appears / H or V sync appears / WAKE button--> Settling --settled--> Standby
//!    ^                                                                        |  ^
//!    |                                               H sync inside the window |  | sync lost: soft-off
//!    |                                                                        v  |
//!    +--- off_after without sync, or host +5 V gone ------------------- Waking --> Active
//!                                                                          |
//!                                                          no ACK at all   v
//!                                                                        Fault (retry later)
//!   A short press on the WAKE button (on the board) changes the state: on -> soft-off, 24 V cut, HeldOff; HeldOff/Off -> power up again.
//!   A short press on the front button of the display only wakes it (Standby or Fault with sync in the window). It never turns the display off, because it gives no signal while the 24 V is off.
//!   A long press on either button logs the EDID of the display.
//! ```
//!
//! The wake is DDC/CI Set VCP 0xD6 = 0x01, written to 0x37 on the DDC pins of the display without a check. The display sends no confirmation, thus each attempt sends all `wake_retries` writes.
//!
//! Time is milliseconds since boot as a `u64`: it does not wrap in any realistic uptime.

use core::fmt;

use crate::config::{Config, EDID_POLICY};
use crate::ddcci;
use crate::edid::{self, Edid};
use crate::lines::LogLines;

/// I2C address of the display's EDID EEPROM.
pub const EDID_ADDR: u8 = 0x50;
/// `Bridge::step` is called this often.
pub const STEP_MS: u64 = 100;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum State {
  Off,
  Settling,
  Standby,
  Waking,
  Active,
  HeldOff,
  Fault,
}

impl fmt::Display for State {
  fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
    f.write_str(match self {
      State::Off => "OFF",
      State::Settling => "SETTLING",
      State::Standby => "STANDBY",
      State::Waking => "WAKING",
      State::Active => "ACTIVE",
      State::HeldOff => "HELD_OFF",
      State::Fault => "FAULT",
    })
  }
}

/// The board, as the state machine sees it. The Pico implements it with real pins. The tests implement it with a simulated board.
pub trait Hardware {
  /// Switches the display's 24 V (MON_EN high = on).
  fn set_display_power(&mut self, on: bool);
  fn display_power(&self) -> bool;
  /// Green = display active, amber = status / fault.
  fn set_leds(&mut self, green: bool, amber: bool);
  /// Display front button (ADC pin 13): true while pressed.
  fn front_button(&mut self) -> bool;
  /// On-board WAKE button: true while pressed.
  fn wake_button(&mut self) -> bool;
  /// Voltage at the ADC pin of the 24 V input divider (0-3.3 V).
  fn vin_pin_volts(&mut self) -> f32;
  /// Voltage at the ADC pin of the host +5 V divider (0-3.3 V).
  fn host_pin_volts(&mut self) -> f32;
  /// Writes to `addr` on the display's DDC bus; false on NACK or bus error.
  fn i2c_write(&mut self, addr: u8, data: &[u8]) -> bool;
  /// Writes then reads with a repeated start; false on NACK or bus error.
  fn i2c_write_read(&mut self, addr: u8, data: &[u8], buf: &mut [u8]) -> bool;
  /// Waits without returning to the main loop (keeps the watchdog fed).
  fn delay_ms(&mut self, ms: u32);
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Press {
  Short,
  Long,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Button {
  /// The display's front button (ADC pin 13).
  Front,
  /// The WAKE button on the board.
  Wake,
}

/// One status line: state, sync, supplies, display power and wake count.
#[derive(Clone, Copy, Debug)]
pub struct Status {
  pub state: State,
  pub hsync_khz: f32,
  pub vin: f32,
  pub host_volts: f32,
  pub display_on: bool,
  pub acks: u8,
  pub attempt: u8,
}

impl fmt::Display for Status {
  fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
    write!(
      f,
      "state {}  H {:.2} kHz  VIN {:.1} V  host +5 V {:.2} V  display {}  wakes {}/{}",
      self.state,
      self.hsync_khz,
      self.vin,
      self.host_volts,
      if self.display_on { "ON" } else { "off" },
      self.acks,
      self.attempt,
    )
  }
}

pub struct Bridge {
  cfg: Config,
  state: State,
  t_state: u64,
  t_seen: Option<u64>,
  hk: f32,
  attempt: u8,
  acks: u8,
  t_next: u64,
  soft_off_sent: bool,
  host_was: bool,
  host_seen: bool,
  t_host_gone: Option<u64>,
  front_held: u32,
  btn_held: u32,
  tick: u32,
}

impl Bridge {
  pub fn new(cfg: Config) -> Bridge {
    Bridge {
      cfg,
      state: State::Off,
      t_state: 0,
      t_seen: None,
      hk: 0.0,
      attempt: 0,
      acks: 0,
      t_next: 0,
      soft_off_sent: false,
      host_was: false,
      host_seen: false,
      t_host_gone: None,
      front_held: 0,
      btn_held: 0,
      tick: 0,
    }
  }

  pub fn state(&self) -> State {
    self.state
  }

  pub fn config(&self) -> &Config {
    &self.cfg
  }

  // ------------------------------------------------------------- measurements
  fn vin(&self, hw: &mut impl Hardware) -> f32 {
    hw.vin_pin_volts() * self.cfg.vin_scale
  }

  fn host_volts(&self, hw: &mut impl Hardware) -> f32 {
    hw.host_pin_volts() * self.cfg.host_5v_scale
  }

  fn host_on(&self, hw: &mut impl Hardware) -> bool {
    self.host_volts(hw) > self.cfg.host_5v_min_v
  }

  // ------------------------------------------------------------- display DDC
  /// Short writes with retries: the bus is shared with the PC's DP-to-VGA cable.
  fn ddcci_write(&self, hw: &mut impl Hardware, payload: &[u8]) -> bool {
    for _ in 0..3 {
      if hw.i2c_write(ddcci::DDCCI_ADDR, payload) {
        return true;
      }
      hw.delay_ms(60);
    }
    false
  }

  fn send_wake(&mut self, hw: &mut impl Hardware) -> bool {
    let ok = self.ddcci_write(hw, &ddcci::power_on());
    log::info!(
      "wake {}/{}: VCP D6=01 {} H={:.2} kHz",
      self.attempt,
      self.cfg.wake_retries,
      if ok { "sent" } else { "NACK" },
      self.hk
    );
    ok
  }

  fn send_soft_off(&mut self, hw: &mut impl Hardware) -> bool {
    let ok = self.ddcci_write(hw, &ddcci::power_off_soft());
    log::info!("soft off: VCP D6=04 {}", if ok { "sent" } else { "NACK" });
    ok
  }

  /// The display's own EDID over DDC (needs 24 V on), or `None`.
  pub fn read_edid(&self, hw: &mut impl Hardware) -> Option<Edid> {
    for _ in 0..3 {
      let mut buf: Edid = [0; 128];
      if hw.i2c_write_read(EDID_ADDR, &[0], &mut buf) {
        return Some(buf);
      }
      hw.delay_ms(100);
    }
    None
  }

  /// Logs a description of the display's EDID.
  pub fn log_edid(&self, hw: &mut impl Hardware) {
    match self.read_edid(hw) {
      None => log::info!("display did not answer at 0x50 (is it powered?)"),
      Some(e) => {
        let mut out = LogLines::new();
        let _ = edid::describe(&e, &EDID_POLICY, &mut out);
        out.flush();
      }
    }
  }

  // ------------------------------------------------------------- power
  fn power(&mut self, hw: &mut impl Hardware, on: bool) {
    if hw.display_power() != on {
      let vin = self.vin(hw);
      log::info!("display 24 V {} VIN={vin:.1} V", if on { "ON" } else { "OFF" });
    }
    hw.set_display_power(on);
  }

  fn goto(&mut self, state: State, now: u64) {
    if state != self.state {
      log::info!("{} -> {}", self.state, state);
    }
    self.state = state;
    self.t_state = now;
  }

  fn power_up(&mut self, hw: &mut impl Hardware, now: u64) {
    self.power(hw, true);
    self.soft_off_sent = false;
    self.goto(State::Settling, now);
  }

  /// Soft-off (if the display is powered and may be awake), then cut 24 V.
  fn shut_down(&mut self, hw: &mut impl Hardware, state: State, now: u64) {
    if hw.display_power() && matches!(self.state, State::Waking | State::Active | State::Fault) {
      self.send_soft_off(hw);
    }
    self.power(hw, false);
    self.goto(state, now);
  }

  fn start_wake(&mut self, now: u64) {
    self.attempt = 0;
    self.acks = 0;
    self.t_next = now;
    self.soft_off_sent = false;
    self.goto(State::Waking, now);
  }

  fn lose_signal(&mut self, hw: &mut impl Hardware, now: u64) {
    if !self.soft_off_sent {
      self.send_soft_off(hw);
      self.soft_off_sent = true;
    }
    self.goto(State::Standby, now);
  }

  // ------------------------------------------------------------- buttons
  /// Called once per step: a short press on release, a long press once when the hold reaches `long_press_ms`.
  fn press(held: &mut u32, pressed: bool, long_ticks: u32) -> Option<Press> {
    if pressed {
      *held += 1;
      return (*held == long_ticks).then_some(Press::Long);
    }
    let was = *held;
    *held = 0;
    (0 < was && was < long_ticks).then_some(Press::Short)
  }

  // ------------------------------------------------------------- LEDs
  fn leds(&mut self, hw: &mut impl Hardware, present: bool, in_range: bool) {
    let t = self.tick;
    let s = self.state;
    let green = s == State::Active || (s == State::Standby && t % 20 < 2);
    let amber = match s {
      State::Fault => t % 4 < 2,
      State::Settling | State::Waking => t % 10 < 5,
      // double blink: a mode the CRT cannot sync
      State::Standby if present && !in_range => matches!(t % 10, 0 | 2),
      _ => false,
    };
    hw.set_leds(green, amber);
  }

  // ------------------------------------------------------------- main loop
  pub fn boot(&mut self, hw: &mut impl Hardware, now: u64) {
    let host = self.host_on(hw);
    let vin = self.vin(hw);
    log::info!(
      "ADC bridge rev B starting, VIN={vin:.1} V, host +5 V {}",
      if host { "on" } else { "off" }
    );
    self.host_was = host;
    self.host_seen = host;
    self.t_seen = None;
    self.t_state = now;
    if host {
      self.power_up(hw, now);
    }
  }

  /// One 10 Hz step. `now` is milliseconds since boot. `hsync_khz` and `vsync_hz` are the sync rates measured over the last step.
  pub fn step(&mut self, hw: &mut impl Hardware, now: u64, hsync_khz: f32, vsync_hz: f32) {
    let cfg = self.cfg;
    self.tick = self.tick.wrapping_add(1);
    self.hk = hsync_khz;
    let present = self.hk > cfg.h_present_khz;
    // Used only to power up from OFF: an unpowered CRT holds H sync low, but V sync gets through.
    let v_present = vsync_hz > cfg.v_present_hz;
    let in_range = (cfg.h_min_khz..=cfg.h_max_khz).contains(&self.hk);
    if present {
      self.t_seen = Some(now);
    }
    let since_seen = self.t_seen.map_or(u64::MAX, |t| now.saturating_sub(t));
    let lost = since_seen > cfg.signal_loss_ms;
    let elapsed = now.saturating_sub(self.t_state);

    // host +5 V (VGA pin 9): a rising edge powers the display, a lasting loss cuts it
    let host = self.host_on(hw);
    let host_rose = host && !self.host_was;
    self.host_was = host;
    if host {
      self.host_seen = true;
      self.t_host_gone = None;
    } else if self.host_seen && self.t_host_gone.is_none() {
      self.t_host_gone = Some(now);
    }
    let host_gone_for = self.t_host_gone.map(|t| now.saturating_sub(t));
    if cfg.host_loss_ms > 0
      && host_gone_for.is_some_and(|d| d >= cfg.host_loss_ms)
      && hw.display_power()
    {
      log::info!("host +5 V gone");
      self.shut_down(hw, State::Off, now);
    }

    let long_ticks = (cfg.long_press_ms / STEP_MS) as u32;
    let front = hw.front_button();
    let wake = hw.wake_button();
    let presses = [
      (Self::press(&mut self.front_held, front, long_ticks), Button::Front),
      (Self::press(&mut self.btn_held, wake, long_ticks), Button::Wake),
    ];
    for (p, button) in presses {
      match p {
        Some(Press::Long) => {
          log::info!("long press: display EDID");
          self.log_edid(hw);
        }
        Some(Press::Short) if button == Button::Front => {
          // The display's own button gives a signal only while the display has 24 V (board test, 29 Nov 2026). As an on/off switch it could turn the display off but not on again, so it only wakes.
          if matches!(self.state, State::Standby | State::Fault) && in_range {
            log::info!("front button: wake");
            self.start_wake(now);
          } else {
            log::info!("front button: no action in {}", self.state);
          }
        }
        Some(Press::Short) => {
          if hw.display_power() {
            self.shut_down(hw, State::HeldOff, now);
          } else {
            self.power_up(hw, now);
          }
          self.leds(hw, present, in_range);
          return;
        }
        None => {}
      }
    }

    match self.state {
      State::Off => {
        if host_rose || present || v_present {
          if v_present && !present && !host_rose {
            log::info!("V sync {vsync_hz:.0} Hz with no H sync: power up so the CRT passes H");
          }
          self.power_up(hw, now);
        }
      }
      State::HeldOff => {
        if host_rose {
          self.power_up(hw, now);
        }
      }
      State::Settling => {
        if elapsed >= cfg.power_settle_ms {
          self.goto(State::Standby, now);
        }
      }
      State::Standby => {
        if in_range {
          self.start_wake(now);
        } else if cfg.off_after_ms > 0
          && since_seen >= cfg.off_after_ms
          && elapsed >= cfg.off_after_ms
        {
          log::info!("no video for {} s", cfg.off_after_ms / 1000);
          self.shut_down(hw, State::Off, now);
        }
      }
      State::Waking => {
        if lost {
          self.lose_signal(hw, now);
        } else if present && !in_range {
          self.goto(State::Standby, now); // host switched to a mode the CRT cannot sync
        } else if self.attempt >= cfg.wake_retries {
          let next = if self.acks > 0 { State::Active } else { State::Fault };
          self.goto(next, now);
        } else if in_range && now >= self.t_next {
          self.attempt += 1;
          if self.send_wake(hw) {
            self.acks += 1;
          }
          self.t_next = now + cfg.wake_spacing_ms;
        }
      }
      State::Active => {
        if lost {
          self.lose_signal(hw, now);
        } else if present && !in_range {
          self.goto(State::Standby, now);
        }
      }
      State::Fault => {
        if lost {
          self.goto(State::Standby, now);
        } else if elapsed >= cfg.fault_retry_ms && in_range {
          self.start_wake(now);
        }
      }
    }
    self.leds(hw, present, in_range);
  }

  pub fn status(&self, hw: &mut impl Hardware) -> Status {
    Status {
      state: self.state,
      hsync_khz: self.hk,
      vin: self.vin(hw),
      host_volts: self.host_volts(hw),
      display_on: hw.display_power(),
      acks: self.acks,
      attempt: self.attempt,
    }
  }
}
