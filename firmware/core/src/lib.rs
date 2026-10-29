//! Logic for the ADC bridge, rev B, shared by the Pico firmware (`pico/`) and the PC tools
//! (`edidtool/`). Nothing here touches hardware: the state machine talks to the board through
//! the [`bridge::Hardware`] trait, so `cargo test` runs it against a simulated board.

#![no_std]

pub mod bridge;
pub mod config;
pub mod ddcci;
pub mod edid;
pub mod lines;
pub mod sync;
