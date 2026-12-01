# ADC bridge

This project lets a modern PC operate the Apple Studio Display 17" CRT (M7768, ADC connector). A store-bought DisplayPort-to-VGA cable makes the analog video. A small hand-soldered 2-layer board (89 × 65 mm) connects that VGA signal, USB (through a USB-C breakout) and a 24 V brick to the ADC receptacle of the display. A Raspberry Pi Pico on the board switches the power of the display. When the Pico sees video, it sends the DDC/CI wake command (VCP 0xD6 = 0x01).

This is rev B. We stopped work on rev A (custom DP chip, 4-layer, factory assembly) because of its cost and complexity. Rev A is in git history under the `rev-a` tag (`git checkout rev-a -- archive`). [`docs/DESIGN.md`](docs/DESIGN.md) tells how the design works and gives the research and the decisions.

## Status (29 Nov 2026)

Done:

- Schematic as code: 42 parts, 35 nets, no ERC errors. Each footprint is checked against KiCad 10.
- Scripts placed, routed (Freerouting 2.2.4), poured and labelled the board. DRC: no errors, all pads connected, only cosmetic notices.
- The boards came from OSH Park (standard 2-layer, 1.6 mm, 1 oz). Their previews of the uploaded board are in [`hardware/order/oshpark/`](hardware/order/oshpark/).
- The parts in [`hardware/order/parts_order.csv`](hardware/order/parts_order.csv) and the DP-male-to-VGA-male cable are bought.
- One board is fully soldered, with the Pico installed ([`docs/SOLDERING.md`](docs/SOLDERING.md)), and checked with a multimeter ([`docs/CONTINUITY.md`](docs/CONTINUITY.md)).
- The laser-cut wooden case is modelled in build123d ([`case/`](case/)).
- The Pico firmware is in Rust (Embassy). 45 tests pass on the PC and clippy shows no warnings. The built firmware passes 4 smoke tests in the rp2040js emulator.
- The display operates on the board. The firmware runs on the real Pico and wakes the CRT at 1280×1024@75 (H sync 79.98 kHz). The display shows the PC desktop. Its USB hub, its HID device and a keyboard and mouse on it show in `lsusb`. After the screens sleep and the 24 V is cut, V sync powers the display again ([`docs/DESIGN.md`](docs/DESIGN.md#decisions-and-why)).
- `just firmware flash` flashes a running Pico without the BOOTSEL button.
- The display operates at its native 1600×1200@64.33 through the cable, with its own name and a colour profile made from its EDID. Its geometry controls operate over USB with usbmonctl. The cable gives the CRT's EDID only if the CRT is on when the cable reads it. See [`pc/README.md`](pc/README.md).
- The bring-up in [`docs/DESIGN.md`](docs/DESIGN.md#bring-up) is done, except two steps: step 2 (the TSR check without the Pico, because the Pico was already soldered) and step 4 (the 10 Ω load; the CRT was the first load). The front button of the display only wakes it; the WAKE button on the board turns it on or off.

Open work is in the [GitHub issues](https://github.com/palani-johnson/adc-bridge/issues).

## Layout

```
justfile                      every command (`just` lists them, with the `hardware`, `firmware`
                              and `case` modules from hardware/, firmware/ and case/justfile)
ruff.toml                     ruff settings for the Python (hardware/, case/, reference/)
hardware/pyproject.toml       uv project for the schematic, footprint generator and checks
hardware/schematic/           adc_bridge.py: schematic as code (parts, nets, values, notes);
                              netlib.py: small netlist library (ERC, KiCad netlist, BOM);
                              check_footprints.py: each footprint exists, pads match pins
hardware/kicad/               KiCad 10 project and board, fp-lib-table, AdcBridge.pretty/ (the
                              ADC receptacle footprint)
hardware/layout/              board scripts on KiCad's Python: sync_netlist.py (update the board
                              from the netlist), place.py, freeroute.py (route, widen 24 V, pour
                              GND), silk.py (labels); place and freeroute start again each run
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
firmware/edidtool/            PC side: show / sanitise / build EDIDs with the firmware's EDID code
firmware/sim/                 the built firmware in the rp2040js emulator against a simulated
                              board (pnpm project; Node's test runner)
firmware/rustfmt.toml         rustfmt settings (2-space indent, 100 columns)
pc/                           PC side of the display: its EDID, the ICC profile, the udev rule
                              for its USB controls, and the notes (pc/README.md)
reference/                    Jason Olshefsky's ADC adapter Gerbers, footprint plot, scripts
                              (each declares its packages inline; `uv run` builds them)
```

## Commands

The firmware is in Rust. It is tested with rustc and cargo 1.99.1 from rustup 1.29.2. To flash it, install the RP2040 target (`rustup target add thumbv6m-none-eabi`) and put [elf2uf2-rs](https://github.com/JoNil/elf2uf2-rs) on PATH. The logic is in `firmware/core`, a `no_std` library with no allocator. Thus the same code runs on the Pico and in `cargo test` on the PC. The state machine gets access to the board only through a `Hardware` trait. `firmware/pico` binds that trait to the real pins with Embassy (`embassy-rp` 0.10.0).

`firmware/sim` runs the built firmware in [rp2040js](https://github.com/wokwi/rp2040js) 1.4.0. It needs Node.js (tested with 24.22.1) and pnpm (tested with 12.16.1). Run `cd firmware/sim && pnpm install` one time. The first run of `just firmware sim` downloads the RP2040 boot ROM from Raspberry Pi (`sim-bootrom`). The simulated board corrects four differences between rp2040js and the chip. `firmware/sim/board.js` documents each difference. The emulator checks the Pico glue (pins, PWM sync counter, I2C, ADC) from outside. It does not check the USB log.

The Python side has no top-level project. `hardware/` is a uv project (tested with uv 0.13.5). It installs `hardware/schematic/netlib.py` into its environment (editable). Thus `symcheck.py` can import it, and no change to the Python import path is necessary. `case/` is a separate uv project for the case script (build123d, sexpdata). The two reference scripts declare their dependencies inline (`# /// script`), so `uv run` makes a temporary environment for each. Ruff runs through `uvx` (0.17.3) with `ruff.toml`.

Each command is a recipe in the `justfile`. The recipes need [just](https://just.systems/man/en/) (tested with 1.59.0). `just` lists the recipes, with the `hardware`, `firmware` and `case` modules.

```
just check                    # netlist + BOM (fails on ERC errors), footprints, ruff, firmware
                              # tests, clippy and rustfmt
just fmt                      # format the Python with ruff and apply its safe fixes
just hardware board           # after a schematic change: netlist, sync, place, route, silk, drc
just hardware drc             # DRC summary; full report in hardware/out/drc.rpt
just hardware kicad           # open the project in KiCad
just firmware test            # 45 tests on the PC
just firmware sim             # the built firmware in the rp2040js emulator (4 smoke tests)
just firmware flash           # flash a Pico in BOOTSEL mode, then show its USB log
just firmware logs            # the USB log of a running Pico
just firmware sync-check      # one scan of the H and V sync pins (GP7, GP8) of a running Pico
just firmware uf2             # adc-bridge.uf2, to copy onto the BOOTSEL drive by hand
just firmware fmt             # rustfmt
just firmware edid show studio.bin
just case build               # laser-cut case: case/out/case_cut.svg and case/out/case.svg
```

`just hardware sync`, `place`, `route` and `silk` run the board steps one at a time. They need the Python that comes with KiCad, because the `pcbnew` module is part of KiCad 10 and is not on PyPI. The `kicad_python` variable at the top of `hardware/justfile` sets this Python. Close the PCB editor before these steps. `route` also needs `freerouting` on PATH (AUR `freerouting-bin`). Its options are in the [Freerouting command-line documentation](https://github.com/freerouting/freerouting/blob/master/docs/command_line_arguments.md).

`place` and `route` start again from the beginning. Thus they remove the changes made by hand in KiCad. The `FIXES` and `HIGH_CURRENT` tables in `hardware/layout/freeroute.py` are correct only for the current placement and routing.

There is no KiCad schematic. [`hardware/schematic/adc_bridge.py`](hardware/schematic/adc_bridge.py) is the schematic.

## Wiring off the board

- **24 V**: connect the Mean Well GST160A24-R7B to a panel-mount Kycon KPJX-PM-4S-S DIN jack. Connect one 20 AWG wire from each cup to the J1 terminal block. Look at the back of the jack, with the two cups that are nearer together at the top. The two cups on the right are +24 V (red, to the right terminal of J1). The two cups on the left are ground (black, to the left terminal). This agrees with the OnLogic pinout for the same socket. Use the positions, not the pin numbers, because Mean Well and Kycon number the pins differently. Measure with a meter first. The diagram and the steps are in ["Wiring the off-board parts" in `docs/SOLDERING.md`](docs/SOLDERING.md#wiring-the-off-board-parts). Fuse: 7.5 A mini blade.
- **Video**: PC DisplayPort → DP-male-to-VGA-male converter cable → J2. Set the PC to 1600×1200@65 or 1280×1024@75.
- **USB**: Adafruit 4090 USB-C breakout. Connect its data lines to J3: pin 2 D−, pin 3 D+, pin 4 GND. Do not connect pin 1 (VBUS).

## Firmware install

1. Connect the USB cable of the Pico (the FIRMWARE hole in the case) to the PC.
2. Run `just firmware flash`. It builds the firmware and writes `bootsel` to the serial port of the Pico. The firmware then restarts the Pico as a drive with the name RPI-RP2. The recipe mounts that drive if the desktop does not, copies the UF2 file to it, waits for the Pico to restart and shows its USB log. Without elf2uf2-rs, `just firmware uf2` writes `adc-bridge.uf2`. Copy that file to the drive by hand.
   - The first flash, or a Pico whose firmware does not start: disconnect the 24 V and the USB cable, because the 24 V also supplies the Pico (through D3). Push and hold the BOOTSEL button, connect the USB cable, then release the button. The RPI-RP2 drive shows. Then run `just firmware flash`.
3. The log shows the start-up line (VIN, host +5 V), each state change and each wake write. It also shows a status line each 10 s. When one of the buttons is held for 5 s, the log shows the EDID of the display. `just firmware logs` opens the log again later. The Pico shows as `/dev/ttyACM0`.

The policy settings (sync window, timeouts, EDID policy) are in [`firmware/core/src/config.rs`](firmware/core/src/config.rs). The pin map and the watchdog switch are at the top of [`firmware/pico/src/main.rs`](firmware/pico/src/main.rs).

The Python and the Rust code both use 2-space indentation and lines of 100 columns. `just fmt` (ruff) and `just firmware fmt` (rustfmt) apply these settings.

## Credit

- The ADC footprint comes from the Gerbers of [Jason Olshefsky's ADC adapter](https://jasondoesitall.com/adc/), with a copy in [`reference/jason-olshefsky-gerbers/`](reference/jason-olshefsky-gerbers/).
- [A comment by u/crt09 on r/crtgaming](https://www.reddit.com/r/crtgaming/comments/smrb3f/comment/hvy52k0/) is part of the inspiration for this project.

## License

MIT, see [`LICENSE`](LICENSE). The files in `reference/jason-olshefsky-gerbers/` are Jason Olshefsky's work and are not part of this license.