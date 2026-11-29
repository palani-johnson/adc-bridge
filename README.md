# ADC bridge

Runs the Apple Studio Display 17" CRT (M7768, ADC connector) from a modern PC, for personal use. A store-bought DisplayPort-to-VGA cable makes the analog video, and a small hand-soldered 2-layer board (89 × 65 mm) joins that VGA signal, USB (through a USB-C breakout) and a 24 V brick to the display's ADC receptacle. A Raspberry Pi Pico on the board switches the display's power and sends the DDC/CI wake command (VCP 0xD6 = 0x01) when it sees video.

This is rev B. Rev A (custom DP chip, 4-layer, factory assembly) was dropped for cost and complexity; it is in git history under the `rev-a` tag (`git checkout rev-a -- archive`). How it works, the research behind it and every decision: `docs/DESIGN.md`.

## Status (29 Oct 2026)

Done:

- Schematic as code, 42 parts, 35 nets, ERC clean; every footprint checked against KiCad 10.
- Board placed, routed (Freerouting 2.2.4), poured and labelled by scripts. DRC: no errors, every pad connected, cosmetic notices only.
- Boards going to OSH Park (standard 2-layer, 1.6 mm, 1 oz); their previews of the uploaded board are in `hardware/order/oshpark/`.
- DP-male-to-VGA-male cable bought.
- Firmware for the Pico in Rust (Embassy); 43 tests pass on the PC, clippy clean, and the built firmware passes 4 smoke tests in the rp2040js emulator. Not yet run on a real Pico.

Next:

1. Test the DP-to-VGA cable: does the PC accept a 1600×1200@65 mode through it (175.5 MHz pixel clock)? If not, 1280×1024@75 is the fallback.
2. Order the parts in `hardware/order/parts_order.csv` (DigiKey upload format; its "Checked" column says which listings were confirmed). Swap anything DigiKey flags as unavailable.
3. Solder the board per `docs/SOLDERING.md` and bring it up per `docs/DESIGN.md`.

## Layout

```
justfile                      every command (`just` lists them, with the `hardware`, `firmware`
                              and `case` modules from hardware/, firmware/ and case/justfile)
ruff.toml                     ruff settings for the Python (hardware/, case/, reference/)
hardware/pyproject.toml       uv project for the schematic, footprint generator and checks
hardware/schematic/           adc_bridge.py: schematic as code (parts, nets, values, notes);
                              netlib.py: tiny netlist library (ERC, KiCad netlist, BOM);
                              check_footprints.py: every footprint exists, pads match pins
hardware/kicad/               KiCad 10 project and board, fp-lib-table, AdcBridge.pretty/ (the
                              ADC receptacle footprint)
hardware/layout/              board scripts on KiCad's Python: sync_netlist.py (update the board
                              from the netlist), place.py, freeroute.py (route, widen 24 V, pour
                              GND), silk.py (labels); place and freeroute start over each run
hardware/footprints/          generator for the ADC footprint (checked against Jason's drill file)
hardware/order/               parts_order.csv (DigiKey upload format), oshpark/ (OSH Park's
                              renders of the board as uploaded)
hardware/out/                 generated: adc_bridge.net, bom.csv, connections.md, DRC report
case/                         uv project: case.py, laser-cut 2 mm wood case modelled in build123d
                              from the board's connector positions; writes out/case_cut.svg (cut
                              sheet) and out/case.svg (drawing); adc-bridge-case.xs (xTool Studio)
firmware/Cargo.toml           cargo workspace for core/ and edidtool/ (pico/ builds separately)
firmware/core/                no_std library: config, DDC/CI, EDID, the state machine; tests/ run
                              it on the PC against a simulated board
firmware/pico/                the Pico program (Embassy): pins, PWM sync counter, I2C, ADC, USB log
firmware/edidtool/            PC-side: show / sanitise / build EDIDs with the firmware's EDID code
firmware/sim/                 the built firmware in the rp2040js emulator against a simulated
                              board (pnpm project; Node's test runner)
firmware/rustfmt.toml         rustfmt settings (2-space indent, 100 columns)
reference/                    Jason Olshefsky's ADC adapter Gerbers, footprint plot, scripts
                              (each declares its packages inline; `uv run` builds them)
```

## Commands

The firmware is Rust (tested with rustc and cargo 1.99.1 from rustup 1.29.2). It needs the RP2040 target, `rustup target add thumbv6m-none-eabi`, and [elf2uf2-rs](https://github.com/JoNil/elf2uf2-rs) on PATH to flash. The logic lives in `firmware/core`, a `no_std` library with no allocator, so the same code runs on the Pico and in `cargo test` on the PC; the state machine reaches the board only through a `Hardware` trait. `firmware/pico` binds that trait to the real pins with Embassy (`embassy-rp` 0.10.0).

`firmware/sim` runs the built firmware in [rp2040js](https://github.com/wokwi/rp2040js) 1.4.0 (needs Node.js, tested with 24.22.1, and pnpm, tested with 12.16.1: `cd firmware/sim && pnpm install` once). `just firmware sim` downloads Raspberry Pi's RP2040 boot ROM the first time (`sim-bootrom`). The simulated board corrects four places where rp2040js differs from the chip; `firmware/sim/board.js` documents each. It checks the Pico glue (pins, PWM sync counter, I2C, ADC) from outside; the USB log is not checked there.

The Python side has no top-level project. `hardware/` is a uv project (tested with uv 0.13.5); it installs `hardware/schematic/netlib.py` into its environment (editable) so `symcheck.py` can import it without touching Python's import path. `case/` is a separate uv project for the case script (build123d, sexpdata). The two reference scripts carry their dependencies inline (`# /// script`), so `uv run` builds a throwaway environment for each. Ruff runs through `uvx` (0.17.3) with `ruff.toml`.

Every command is a recipe in the `justfile` (needs [just](https://just.systems/man/en/), tested with 1.59.0); `just` lists them, including the `hardware`, `firmware` and `case` modules.

```
just check                    # netlist + BOM (fails on ERC errors), footprints, ruff, firmware
                              # tests, clippy and rustfmt
just fmt                      # format the Python with ruff and apply its safe fixes
just hardware board           # after a schematic change: netlist, sync, place, route, silk, drc
just hardware drc             # DRC summary; full report in hardware/out/drc.rpt
just hardware kicad           # open the project in KiCad
just firmware test            # 43 tests on the PC
just firmware sim             # the built firmware in the rp2040js emulator (4 smoke tests)
just firmware flash           # flash a Pico in BOOTSEL mode, then show its USB log
just firmware logs            # the USB log of a running Pico
just firmware uf2             # adc-bridge.uf2, to copy onto the BOOTSEL drive by hand
just firmware fmt             # rustfmt
just firmware edid show studio.bin
just case build               # laser-cut case: case/out/case_cut.svg and case/out/case.svg
```

`just hardware sync`, `place`, `route` and `silk` run the board steps one at a time. They need KiCad's own Python (the `pcbnew` module ships with KiCad 10, not PyPI; the `kicad_python` variable at the top of hardware/justfile) and the PCB editor closed. `route` also needs `freerouting` on PATH (AUR `freerouting-bin`; options: https://github.com/freerouting/freerouting/blob/master/docs/command_line_arguments.md).

`place` and `route` start over, so hand edits made in KiCad are lost. The `FIXES` and `HIGH_CURRENT` tables in `layout/freeroute.py` depend on the current placement and routing.

There is no KiCad schematic: `schematic/adc_bridge.py` is the schematic.

## Wiring off the board

- **24 V**: Mean Well GST160A24-R7B into a panel-mount Kycon KPJX-PM-4S-S DIN jack, one 20 AWG wire per cup to the J1 terminal block. Seen from the back with the two closer cups at the top, the right two cups are +24 V (red, to J1's right terminal) and the left two are ground (black, to the left terminal), per OnLogic's pinout for the same socket. Go by position, not pin numbers (Mean Well and Kycon number them differently), and confirm with a meter first. Diagram and steps: `docs/SOLDERING.md`, "Wiring the off-board parts". Fuse: 7.5 A mini blade.
- **Video**: PC DisplayPort → DP-male-to-VGA-male converter cable → J2. Set the PC to 1600×1200@65 or 1280×1024@75.
- **USB**: Adafruit 4090 USB-C breakout, data lines wired to J3: pin 2 D−, pin 3 D+, pin 4 GND (pin 1 VBUS unused).

## Firmware install

1. Hold the Pico's BOOTSEL button and plug its USB in; a drive named RPI-RP2 appears.
2. `just firmware flash`: builds, copies the UF2 to that drive, waits for the Pico to restart and shows its USB log. Without elf2uf2-rs, `just firmware uf2` writes `adc-bridge.uf2` to copy onto the drive by hand.
3. The log prints the start-up line (VIN, host +5 V), every state change and wake write, and a status line every 10 s. Holding either button for 5 s logs the display's EDID. `just firmware logs` reopens it later (the Pico shows up as `/dev/ttyACM0`).

Policy settings (sync window, timeouts, EDID policy) are in `firmware/core/src/config.rs`; the pin map and the watchdog switch are at the top of `firmware/pico/src/main.rs`.

Python and Rust both use 2-space indentation and 100-column lines; `just fmt` (ruff) and `just firmware fmt` (rustfmt) apply them.

## Credit

The ADC footprint is derived from Jason Olshefsky's ADC adapter Gerbers (https://jasondoesitall.com/adc/, copy in `reference/jason-olshefsky-gerbers/`). Credit him if this is published.
