# ADC bridge

DisplayPort + USB-C + 24 V in, Apple Display Connector out, for the Apple Studio Display 17" CRT (M7768).
An RP2040 wakes the display itself (DDC/CI VCP 0xD6 = 0x01), keeps a sanitised EDID in an EEPROM,
and cuts the 24 V rail when the host has been gone for a while. Design notes, research and the
open items are in the project doc "ADC-to-DisplayPort Bridge for the Apple Studio Display 17" CRT".

## Layout

```
hardware/adc_bridge.py   schematic as code (parts, nets, values, notes)
hardware/netlib.py       tiny netlist library: ERC, KiCad netlist, BOM
hardware/out/            generated: adc_bridge.net, bom.csv, connections.md
firmware/                MicroPython for the RP2040 (copy all *.py to the board)
tools/edidtool.py        show / sanitise / build EDIDs with the firmware's code
tests/                   pytest: DDC/CI packet, EDID, and the state machine on a simulated board
docs/DESIGN.md           full design write-up
reference/               source material: Jason Olshefsky's Gerbers, analysis scripts
HANDOFF.md               status, decisions and next steps for a new session (start here)
```

## Commands (nushell or any shell)

```
uv run hardware/adc_bridge.py                 # regenerate netlist + BOM, fails on ERC errors
uv run --with pytest pytest -q tests          # 17 tests
uv run tools/edidtool.py show studio.bin
uv run tools/edidtool.py sanitize studio.bin clean.bin
```

KiCad project: `hardware/adc_bridge.kicad_pro`. Run these with KiCad's own Python (the
`pcbnew` module ships with KiCad, not PyPI) while the PCB editor is closed:

```
python3 hardware/sync_netlist.py    # update the board from out/adc_bridge.net (like File > Import > Netlist)
python3 hardware/place.py           # outline, holes and placement; starts over each run
```

Use KiCad 10 (the library pad names below were checked against 10.0.5 and 10.0.7). Add
`hardware/AdcBridge.pretty` as a footprint library, then import `hardware/out/adc_bridge.net`
in the PCB editor (File > Import > Netlist). Check footprints first with:

```
uv run hardware/check_footprints.py          # every footprint exists and its pads match the pins
```

Custom footprints in `AdcBridge.pretty`, each made by a script in `hardware/footprints/`:

- `ADC_JAE_DV3R035N11_RA`: the ADC receptacle. Geometry and pin map come from Jason
  Olshefsky's BatchPCB Gerbers; the generator checks every hole against his drill file.
- `DisplayPort_Molex_47272-0001_Horizontal`: the DP receptacle. Pads come from jorticus/DPSwitch
  (CERN-OHL-S v2), a built 4-layer DP switch using the same Molex part.

Both carry a dashed Dwgs.User line: put it on the board edge.

24 V comes in through a panel-mount Kycon KPJX-PM-4S power DIN jack wired to the J1 terminal
block. On the Mean Well GST160A R7B plug, pins 1 and 4 are +V and pins 2 and 3 are -V.

## Firmware install

The board's USB-C goes to the display, not the RP2040. Firmware goes in through the headers
with a Raspberry Pi Debug Probe: SWD on J7 (SWCLK, GND, SWDIO) and the console on the UART
header J6 (TX, RX, GND).

1. Install the tools once (CachyOS/Arch): `sudo pacman -S arm-none-eabi-gcc arm-none-eabi-newlib openocd`,
   and `uv tool install mpremote`.
2. Build MicroPython for this board and flash it over SWD: `bash tools/build_firmware.sh flash`.
   The board definition in `firmware/board/ADC_BRIDGE` is MicroPython's Pico board with the REPL
   moved to UART0 (GP0/GP1, 115200 baud) and USB turned off.
3. Copy `firmware/*.py` over the probe's UART: `mpremote connect /dev/ttyACM0 cp firmware/*.py :`
   (the probe's serial port may have another number).
4. For REPL debugging set `USE_WATCHDOG = False` in `config.py`, then Ctrl-C and `bridge.status()`.

Python files use 2-space indentation.
