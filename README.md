# ADC bridge

This project lets a modern PC operate the Apple Studio Display 17" CRT (M7768, ADC connector). A store-bought DisplayPort-to-VGA cable makes the analog video. A small hand-soldered 2-layer board (89 × 65 mm) connects that VGA signal, USB (through a USB-C breakout) and a 24 V brick to the ADC receptacle of the display. A Raspberry Pi Pico on the board switches the power of the display. When the Pico sees video, it sends the DDC/CI wake command (VCP 0xD6 = 0x01).

![The Apple Studio Display 17" CRT showing this README from a modern PC through the ADC bridge](docs/img/display-running.jpg)

This is rev B. We stopped work on rev A (custom DP chip, 4-layer, factory assembly) because of its cost and complexity. Rev A is on the [`rev-a` branch](https://github.com/palani-johnson/adc-bridge/tree/rev-a). [`docs/DESIGN.md`](docs/DESIGN.md) tells how the design works and gives the research and the decisions.

Open work is in the [GitHub issues](https://github.com/palani-johnson/adc-bridge/issues).

## The board

The soldered board, with the Pico installed. The VGA socket and the J1 power terminal are on the back edge (top), and the ADC receptacle is on the front edge (bottom):

![The soldered rev B board](docs/img/board-soldered.jpg)

The OSH Park renders of the board as uploaded, top and bottom:

| Top                                                                              | Bottom                                                                                 |
| -------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------- |
| ![OSH Park render of the top of the board](hardware/order/oshpark/board_top.png) | ![OSH Park render of the bottom of the board](hardware/order/oshpark/board_bottom.png) |

## Compared with other ADC adapters

[Jason Olshefsky's ADC adapter](https://jasondoesitall.com/adc/) is the board that most builders copy. Its current design is dated 3 Apr 2012. In 2013 its files moved from BatchPCB to OSH Park with no change to the design, and later updates to the page add only the parts list and notes. It is a DVI-to-ADC board with VGA wired in parallel (he did not test the VGA path), and it is passive: wiring, a 1 kΩ pull-up, an optional diode and capacitors. It has no circuit to wake the display. In his own comments (up to Dec 2025), he says that his setup is "a bit flaky" and that he never got it to operate reliably. He saw the display turn off at random, which he related to the contact of the ADC connector and to temperature. A [TinkerDifferent user](https://tinkerdifferent.com/threads/anyone-interested-in-vga-dvi-to-adc-adapter.1908/) who built it from the OSH Park shared project found DVI pin 15 (a ground) connected to DVI pin 6 instead of to ground. Apple's DVI-to-ADC adapter and similar adapters are for the ADC LCDs. They have no analog pins and cannot operate this CRT. Other builds use the passive wiring with a bench supply, and send the wake command from the PC by hand.

What this board does differently:

- **It wakes the CRT itself.** The tube shows no picture until it gets DDC/CI VCP 0xD6 = 1. With a passive board, a tool on the PC must send this after each start and each sleep, and many tools fail because the display does not answer their capability probe first. Here the Pico sends the wake when H sync is in the 78–83 kHz window. No software on the PC is necessary, and any operating system works.
- **It switches the 24 V.** The Pico sends soft-off 2 s after the video stops and cuts the 24 V after 30 minutes. Host +5 V, V sync or the WAKE button turn the display on again.
- **It handles faults that a passive board cannot see.** An unpowered CRT holds H sync low, and the DP-to-VGA cable gives only approximately 3.2 V on its +5 V pin. The firmware powers up on V sync and uses a 2.5 V limit for host +5 V.
- **Its power supply has margin.** A 160 W brick (the 113 W peak is 4.7 A at 24 V), a 7.5 A fuse, a slow turn-on of the display switch and a clamp diode for the spike from the cable. Many builds use a 24 V 5 A barrel brick, which is at its limit.
- **Its ADC pinout is checked three ways:** published pinouts, the wiring of a working M7768 build, and a trace of the copper in Jason's Gerbers. The footprint is made from his drill file, and the script checks each hole against it.
- **It can be diagnosed.** The firmware is in Rust, with tests on the PC and in an emulator. It has a USB log, a scan of the sync pins, and flashing without the BOOTSEL button.
- **The PC side is documented** in [`pc/README.md`](pc/README.md): the native 1600×1200@64.33 mode, the EDID, an ICC profile that improves the black level, the geometry controls over USB, and a udev rule.

Limits of this board:

- The PC sees the EDID of the CRT only if the CRT has power when the cable reads it ([issue #1](https://github.com/palani-johnson/adc-bridge/issues/1)). A passive board with power that is always on does not have this problem.
- It has no reverse-polarity protection on the 24 V input ([issue #2](https://github.com/palani-johnson/adc-bridge/issues/2)).
- It has approximately 42 parts to solder by hand, so it costs more and takes more work than a passive board.
- The grounds of the PC and the display are shared, as on a passive board. Other builders saw a PowerBook and a G4 shut down when they connected this CRT to their VGA ports, and nobody found the cause.
- The video quality depends on the DP-to-VGA cable.

## Layout

- [`justfile`](justfile): every command. `just` lists them, with the `hardware`, `firmware`, `case` and `pc` modules from the `justfile` in each of those folders.
- [`ruff.toml`](ruff.toml): ruff settings for the Python in `hardware/`, `case/` and `reference/`.
- [`docs/`](docs/): [`DESIGN.md`](docs/DESIGN.md) (how the design works, the research and the decisions), [`SOLDERING.md`](docs/SOLDERING.md) (the soldering procedure), [`CONTINUITY.md`](docs/CONTINUITY.md) (the multimeter check before power-on) and [`rev-a/DESIGN.md`](docs/rev-a/DESIGN.md) (the design of rev A, which was not built).
- [`hardware/`](hardware/): uv project ([`pyproject.toml`](hardware/pyproject.toml)) for the schematic, the footprint generator and the checks.
  - [`schematic/`](hardware/schematic/): [`adc_bridge.py`](hardware/schematic/adc_bridge.py) is the schematic as code (parts, nets, values, notes). [`netlib.py`](hardware/schematic/netlib.py) is a small netlist library (ERC, KiCad netlist, BOM). [`check_footprints.py`](hardware/schematic/check_footprints.py) makes sure that each footprint exists and that its pads agree with the pins.
  - [`kicad/`](hardware/kicad/): the KiCad 10 project and board, `fp-lib-table`, and `AdcBridge.pretty/` (the ADC receptacle footprint).
  - [`layout/`](hardware/layout/): board scripts on the Python of KiCad. [`sync_netlist.py`](hardware/layout/sync_netlist.py) updates the board from the netlist, [`place.py`](hardware/layout/place.py) places the parts, [`freeroute.py`](hardware/layout/freeroute.py) routes, widens the 24 V tracks and pours GND, [`silk.py`](hardware/layout/silk.py) adds the labels, and [`pinmap.py`](hardware/layout/pinmap.py) draws the labelled pad maps of J2, J4 and the Pico for `docs/CONTINUITY.md`. `place` and `freeroute` start again each run.
  - [`footprints/`](hardware/footprints/): the generator for the ADC footprint, checked against the drill file of Jason Olshefsky's board.
  - [`order/`](hardware/order/): [`parts_order.csv`](hardware/order/parts_order.csv) (DigiKey upload format) and `oshpark/` (OSH Park's renders of the board as uploaded).
  - [`out/`](hardware/out/): generated files: `adc_bridge.net`, `bom.csv`, [`connections.md`](hardware/out/connections.md) and the DRC report.
- [`case/`](case/): uv project. [`case.py`](case/case.py) models the laser-cut 2 mm wooden case in build123d from the connector positions of the board. It writes `out/case_cut.svg` (cut sheet) and `out/case.svg` (drawing). `adc-bridge-case.xs` is the xTool Studio file.
- [`firmware/`](firmware/): cargo workspace ([`Cargo.toml`](firmware/Cargo.toml)) for `core/` and `edidtool/`. `pico/` builds separately. [`rustfmt.toml`](firmware/rustfmt.toml) sets a 2-space indent and 100 columns.
  - [`core/`](firmware/core/): `no_std` library with the config, DDC/CI, EDID and the state machine. Its `tests/` run it on the PC against a simulated board.
  - [`pico/`](firmware/pico/): the Pico program (Embassy): pins, PWM sync counter, I2C, ADC and USB log.
  - [`edidtool/`](firmware/edidtool/): PC tool to show, sanitise and build EDIDs with the EDID code of the firmware.
  - [`sim/`](firmware/sim/): the built firmware in the rp2040js emulator against a simulated board (pnpm project, Node's test runner).
- [`pc/`](pc/): uv project for the PC side of the display: its EDID, the ICC profile, the udev rule for its USB controls, the `studio-crt-config` package in [`src/studio_crt_config/`](pc/src/studio_crt_config/) (CLI and terminal UI for those controls), and the notes in [`pc/README.md`](pc/README.md).
- [`reference/`](reference/): the Gerbers of Jason Olshefsky's ADC adapter, a footprint plot and scripts. Each script declares its packages inline, so `uv run` builds them.

## Commands

The firmware is in Rust. It is tested with rustc and cargo 1.99.1 from rustup 1.29.2. To flash it, install the RP2040 target (`rustup target add thumbv6m-none-eabi`) and put [elf2uf2-rs](https://github.com/JoNil/elf2uf2-rs) on PATH. The logic is in `firmware/core`, a `no_std` library with no allocator. Thus the same code runs on the Pico and in `cargo test` on the PC. The state machine gets access to the board only through a `Hardware` trait. `firmware/pico` binds that trait to the real pins with Embassy (`embassy-rp` 0.10.0).

`firmware/sim` runs the built firmware in [rp2040js](https://github.com/wokwi/rp2040js) 1.4.0. It needs Node.js (tested with 24.22.1) and pnpm (tested with 12.16.1). Run `cd firmware/sim && pnpm install` one time. The first run of `just firmware sim` downloads the RP2040 boot ROM from Raspberry Pi (`sim-bootrom`). The simulated board corrects four differences between rp2040js and the chip. `firmware/sim/board.js` documents each difference. The emulator checks the Pico glue (pins, PWM sync counter, I2C, ADC) from outside. It does not check the USB log.

The Python side has no top-level project. `hardware/` is a uv project (tested with uv 0.13.5). It installs `hardware/schematic/netlib.py` into its environment (editable). Thus `symcheck.py` can import it, and no change to the Python import path is necessary. `case/` is a separate uv project for the case script (build123d, sexpdata). `pc/` is a uv package (`uv_build`, src layout) that installs the `studio-crt-config` command (Cyclopts, hidapi, Textual). The two reference scripts declare their dependencies inline (`# /// script`), so `uv run` makes a temporary environment for each. Ruff runs through `uvx` (0.17.3) with `ruff.toml`.

Each command is a recipe in the `justfile`. The recipes need [just](https://just.systems/man/en/) (tested with 1.59.0). `just` lists the recipes, with the `hardware`, `firmware`, `case` and `pc` modules.

- `just check`: netlist and BOM (fails on ERC errors), footprints, ruff, firmware tests, clippy and rustfmt.
- `just fmt`: format the Python with ruff and apply its safe fixes.
- `just hardware board`: after a schematic change, run netlist, sync, place, route, silk and DRC.
- `just hardware drc`: DRC summary. The full report is in `hardware/out/drc.rpt`.
- `just hardware kicad`: open the project in KiCad.
- `just firmware test`: the firmware tests on the PC.
- `just firmware sim`: smoke tests of the built firmware in the rp2040js emulator.
- `just firmware flash`: flash the Pico (a running Pico, or one in BOOTSEL mode), then show its USB log.
- `just firmware logs`: the USB log of a running Pico, also saved to `firmware/logs/`.
- `just firmware sync-check`: one scan of the H and V sync pins (GP7, GP8) of a running Pico.
- `just firmware uf2`: write `adc-bridge.uf2`, to copy onto the BOOTSEL drive by hand.
- `just firmware fmt`: rustfmt.
- `just firmware edid show studio.bin`: show an EDID file.
- `just case build`: the laser-cut case, `case/out/case_cut.svg` and `case/out/case.svg`.

`just hardware sync`, `place`, `route` and `silk` run the board steps one at a time. They need the Python that comes with KiCad, because the `pcbnew` module is part of KiCad 10 and is not on PyPI. The `kicad_python` variable at the top of `hardware/justfile` sets this Python. Close the PCB editor before these steps. `route` also needs `freerouting` on PATH (AUR `freerouting-bin`). Its options are in the [Freerouting command-line documentation](https://github.com/freerouting/freerouting/blob/master/docs/command_line_arguments.md).

`place` and `route` start again from the beginning. Thus they remove the changes made by hand in KiCad. The `FIXES` and `HIGH_CURRENT` tables in `hardware/layout/freeroute.py` are correct only for the current placement and routing.

There is no KiCad schematic. [`hardware/schematic/adc_bridge.py`](hardware/schematic/adc_bridge.py) is the schematic.

## Wiring off the board

- **24 V**: connect the Mean Well GST160A24-R7B to a panel-mount Kycon KPJX-PM-4S-S DIN jack. Connect one 20 AWG wire from each cup to the J1 terminal block. Look at the back of the jack, with the two cups that are nearer together at the top. The two cups on the right are +24 V (red, to the right terminal of J1). The two cups on the left are ground (black, to the left terminal). This agrees with the OnLogic pinout for the same socket. Use the positions, not the pin numbers, because Mean Well and Kycon number the pins differently. Measure with a meter first. The diagram and the steps are in ["Wiring the off-board parts" in `docs/SOLDERING.md`](docs/SOLDERING.md#wiring-the-off-board-parts). Fuse: 7.5 A mini blade.
- **Video**: PC DisplayPort → DP-male-to-VGA-male converter cable → J2. Set the PC to 1600×1200@64.33 (the preferred mode in the EDID of the CRT) or 1280×1024@75.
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
- A [post](https://www.reddit.com/r/crtgaming/s/Zv3QxbvVpf) and [comment](https://www.reddit.com/r/crtgaming/s/SQXAp7wYCA) by [u/crt09](https://www.reddit.com/user/crt09/) on [r/crtgaming](https://www.reddit.com/r/crtgaming/) were inspiration for this project.

## License

MIT, see [`LICENSE`](LICENSE). The files in `reference/jason-olshefsky-gerbers/` are Jason Olshefsky's work and are not part of this license.
