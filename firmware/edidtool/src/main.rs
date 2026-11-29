//! EDID tool for the ADC bridge, for use on a PC. It uses the same EDID code as the Pico firmware (`adc-bridge-core`), with the policy from `core/src/config.rs`.

use std::fmt::Write as _;
use std::process::ExitCode;
use std::{env, fs};

use adc_bridge_core::config::EDID_POLICY;
use adc_bridge_core::edid;

const USAGE: &str = "\
usage:
  edidtool show EDID.bin
  edidtool sanitize IN.bin OUT.bin     # only the modes the CRT can sync
  edidtool fallback OUT.bin            # a minimal EDID with the two VESA modes

On Linux you can dump the display's EDID through the DP-to-VGA cable with
`cat /sys/class/drm/card*-DP-*/edid > studio.bin`. If the PC offers modes the CRT cannot sync,
load a sanitised copy as an EDID override (Linux: drm.edid_firmware=; Windows: CRU).";

fn describe(e: &[u8]) -> String {
  let mut s = String::new();
  edid::describe(e, &EDID_POLICY, &mut s).expect("writing to a String cannot fail");
  s
}

fn run(args: &[String]) -> Result<(), String> {
  let read = |p: &String| fs::read(p).map_err(|e| format!("{p}: {e}"));
  let write = |p: &String, data: &[u8]| fs::write(p, data).map_err(|e| format!("{p}: {e}"));
  match args {
    [cmd, input] if cmd == "show" => {
      print!("{}", describe(&read(input)?));
    }
    [cmd, input, output] if cmd == "sanitize" => {
      let mut report = String::new();
      let out = edid::sanitize(&read(input)?, &EDID_POLICY, &mut |n| {
        let _ = writeln!(report, "{n}");
      });
      print!("{report}");
      let out = out.unwrap_or_else(|| {
        println!("nothing usable; writing the fallback EDID instead");
        edid::fallback(&EDID_POLICY)
      });
      write(output, &out)?;
      print!("{}", describe(&out));
    }
    [cmd, output] if cmd == "fallback" => {
      let out = edid::fallback(&EDID_POLICY);
      write(output, &out)?;
      print!("{}", describe(&out));
    }
    _ => return Err(USAGE.to_string()),
  }
  Ok(())
}

fn main() -> ExitCode {
  let args: Vec<String> = env::args().skip(1).collect();
  match run(&args) {
    Ok(()) => ExitCode::SUCCESS,
    Err(e) => {
      eprintln!("{e}");
      ExitCode::from(2)
    }
  }
}
