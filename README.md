# ADC bridge

Runs the Apple Studio Display 17" CRT (M7768, ADC connector) from a modern PC. Rev B is the simple
version: a store-bought DisplayPort-to-VGA cable makes the video, and a small hand-soldered
2-layer board joins that VGA signal, USB (through a USB-C breakout) and a 24 V brick to the
display's ADC receptacle. A Raspberry Pi Pico on the board switches the display's power and
sends the DDC/CI wake command (VCP 0xD6 = 0x01) when it sees video.

Design notes, research and open items: `docs/DESIGN.md`. Status and next steps: `HANDOFF.md`.
Rev A (custom DP chip, 4-layer, factory assembly) is in `archive/rev-a/`.

## Layout

```
hardware/adc_bridge.py      schematic as code (parts, nets, values, notes)
hardware/netlib.py          tiny netlist library: ERC, KiCad netlist, BOM
hardware/out/               generated: adc_bridge.net, bom.csv, connections.md
hardware/parts_order.csv    shopping list with part numbers (DigiKey upload format)
hardware/adc_bridge.kicad_* KiCad 10 project and board (2 layers, 89 x 65 mm)
hardware/sync_netlist.py    update the board from the netlist (like File > Import > Netlist)
hardware/place.py           outline, holes and placement; starts over each run
hardware/freeroute.py       route with Freerouting, then GND pours; starts over each run
hardware/silk.py            place the silkscreen labels
hardware/AdcBridge.pretty/  ADC receptacle footprint (and the rev A DP footprint)
firmware/                   MicroPython for the Pico (copy all *.py to the board)
tools/edidtool.py           show / sanitise / build EDIDs on a PC
tests/                      pytest: DDC/CI packet, EDID, and the state machine on a simulated board
reference/                  source material: Jason Olshefsky's Gerbers, analysis scripts
```

## Commands

```
uv run hardware/adc_bridge.py                 # regenerate netlist + BOM, fails on ERC errors
uv run hardware/check_footprints.py           # every footprint exists and its pads match the pins
uv run --with pytest pytest -q tests          # firmware tests
uv run tools/edidtool.py show studio.bin
```

The board scripts need KiCad's own Python (the `pcbnew` module ships with KiCad 10, not PyPI)
and the PCB editor closed. `freeroute.py` also needs `freerouting` on PATH (AUR
`freerouting-bin`; options: https://github.com/freerouting/freerouting/blob/master/docs/command_line_arguments.md).

```
python3 hardware/sync_netlist.py
python3 hardware/place.py
python3 hardware/freeroute.py
python3 hardware/silk.py
```

## Wiring off the board

- **24 V**: Mean Well GST160A24-R7B into a panel-mount Kycon KPJX-PM-4S DIN jack, 18 AWG to the
  J1 terminal block. On the R7B plug, pins 1 and 4 are +V and pins 2 and 3 are −V: jack 1+4 to
  J1-1, 2+3 to J1-2. Fuse: 7.5 A mini blade.
- **Video**: PC DisplayPort → DP-male-to-VGA-male converter cable → J2. Set the PC to
  1600×1200@65 or 1280×1024@75.
- **USB**: a USB-C breakout with data lines wired to J3: pin 2 D−, pin 3 D+, pin 4 GND (pin 1
  VBUS unused).

## Firmware install

1. Hold the Pico's BOOTSEL button, plug its USB in, copy the stock MicroPython UF2 for the
   Raspberry Pi Pico onto the drive that appears.
2. Copy the firmware: `uv tool install mpremote`, then `mpremote cp firmware/*.py :`.
3. For REPL debugging set `USE_WATCHDOG = False` in `config.py`, then Ctrl-C and `bridge.status()`.

Python files use 2-space indentation.
