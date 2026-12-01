# ADC bridge (rev A)

Rev A was not built. Work stopped because of its cost and complexity (a custom DP-to-VGA chip, a 4-layer board and factory assembly). Rev B, a simple board soldered by hand that operates the display, is on the [`rev-b` branch](https://github.com/palani-johnson/adc-bridge/tree/rev-b).

DisplayPort + USB-C + 24 V in, Apple Display Connector out, for the Apple Studio Display 17" CRT (M7768). An RP2040 wakes the display itself (DDC/CI VCP 0xD6 = 0x01), keeps a sanitised EDID in an EEPROM, and cuts the 24 V rail when the host has been gone for a while. The design notes, the research and the open items are in [`docs/DESIGN.md`](docs/DESIGN.md).

## Layout

- [`hardware/adc_bridge.py`](hardware/adc_bridge.py): schematic as code (parts, nets, values, notes).
- [`hardware/netlib.py`](hardware/netlib.py): small netlist library (ERC, KiCad netlist, BOM).
- [`hardware/out/`](hardware/out/): generated files: `adc_bridge.net`, `bom.csv`, `connections.md`.
- [`firmware/`](firmware/): MicroPython for the RP2040 (copy all `*.py` to the board).
- [`tools/edidtool.py`](tools/edidtool.py): show, sanitise and build EDIDs with the code of the firmware.
- [`tests/`](tests/): pytest for the DDC/CI packet, the EDID and the state machine on a simulated board.
- [`docs/DESIGN.md`](docs/DESIGN.md): the full design document.
- [`reference/`](reference/): source material: Jason Olshefsky's Gerbers and analysis scripts.

## Commands

- `uv run hardware/adc_bridge.py`: make the netlist and BOM again. Fails on ERC errors.
- `uv run --with pytest pytest -q tests`: the tests.
- `uv run tools/edidtool.py show studio.bin`: show an EDID file.
- `uv run tools/edidtool.py sanitize studio.bin clean.bin`: sanitise an EDID file.

KiCad project: `hardware/adc_bridge.kicad_pro`. Run these with the Python of KiCad (the `pcbnew` module comes with KiCad, not PyPI) while the PCB editor is closed:

- `python3 hardware/sync_netlist.py`: update the board from `out/adc_bridge.net` (like File > Import > Netlist).
- `python3 hardware/place.py`: outline, holes and placement. It starts again each run.

Use KiCad 10 (the library pad names below were checked against 10.0.5 and 10.0.7). Add `hardware/AdcBridge.pretty` as a footprint library, then import `hardware/out/adc_bridge.net` in the PCB editor (File > Import > Netlist). First, `uv run hardware/check_footprints.py` makes sure that every footprint exists and that its pads agree with the pins.

Custom footprints in `AdcBridge.pretty`, each made by a script in `hardware/footprints/`:

- `ADC_JAE_DV3R035N11_RA`: the ADC receptacle. Geometry and pin map come from Jason Olshefsky's BatchPCB Gerbers. The generator checks every hole against his drill file.
- `DisplayPort_Molex_47272-0001_Horizontal`: the DP receptacle. Pads come from [jorticus/DPSwitch](https://github.com/jorticus/DPSwitch) (CERN-OHL-S v2), a built 4-layer DP switch with the same Molex part.

Both have a dashed Dwgs.User line: put it on the board edge.

24 V comes in through a panel-mount Kycon KPJX-PM-4S power DIN jack wired to the J1 terminal block. On the Mean Well GST160A R7B plug, pins 1 and 4 are +V and pins 2 and 3 are −V.

## Firmware install

The USB-C of the board goes to the display, not the RP2040. Firmware goes in through the headers with a Raspberry Pi Debug Probe: SWD on J7 (SWCLK, GND, SWDIO) and the console on the UART header J6 (TX, RX, GND).

1. Install the tools one time (CachyOS/Arch): `sudo pacman -S arm-none-eabi-gcc arm-none-eabi-newlib openocd`, and `uv tool install mpremote`.
2. Build MicroPython for this board and flash it over SWD: `bash tools/build_firmware.sh flash`. The board definition in `firmware/board/ADC_BRIDGE` is MicroPython's Pico board with the REPL moved to UART0 (GP0/GP1, 115200 baud) and USB turned off.
3. Copy `firmware/*.py` over the UART of the probe: `mpremote connect /dev/ttyACM0 cp firmware/*.py :` (the serial port of the probe can have another number).
4. For REPL debugging, set `USE_WATCHDOG = False` in `config.py`, then push Ctrl-C and run `bridge.status()`.

Python files use 2-space indentation.

## License

MIT, see [`LICENSE`](LICENSE). These parts are not under that license:

- `reference/jason-olshefsky-gerbers/`: Jason Olshefsky's work.
- The DisplayPort footprint and `reference/dpswitch_47272_footprint_block.txt`: from jorticus/DPSwitch, under CERN-OHL-S v2.
