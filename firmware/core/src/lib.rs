//! Logic for the ADC bridge, rev B, for the Pico firmware (`pico/`) and the PC tools (`edidtool/`). Nothing here has access to the hardware: the state machine gets access to the board only through the [`bridge::Hardware`] trait. Thus `cargo test` runs it against a simulated board.

#![no_std]

pub mod bridge;
pub mod config;
pub mod ddcci;
pub mod edid;
pub mod lines;
pub mod sync;
