# ADC bridge

Runs the Apple Studio Display 17" CRT (M7768, ADC connector) from a modern PC, for personal use.
A store-bought DisplayPort-to-VGA cable makes the analog video, and a small hand-soldered 2-layer
board (89 × 65 mm) joins that VGA signal, USB (through a USB-C breakout) and a 24 V brick to the
display's ADC receptacle. A Raspberry Pi Pico on the board switches the display's power and sends
the DDC/CI wake command (VCP 0xD6 = 0x01) when it sees video.

This is rev B. Rev A (custom DP chip, 4-layer, factory assembly) was dropped for cost and
complexity; it is in git history under the `rev-a` tag (`git checkout rev-a -- archive`).
How it works, the research behind it and every decision: `docs/DESIGN.md`.

## Status (29 Oct 2026)

Done:

- Schematic as code, 42 parts, 35 nets, ERC clean; every footprint checked against KiCad 10.
- Board placed, routed (Freerouting 2.2.4), poured and labelled by scripts. DRC: no errors,
  every pad connected, cosmetic notices only.
- Boards going to OSH Park (standard 2-layer, 1.6 mm, 1 oz); their previews of the uploaded
  board are in `hardware/oshpark/`.
- DP-male-to-VGA-male cable bought.
- Firmware for the Pico (stock MicroPython); 20 tests pass.

Next:

1. Test the DP-to-VGA cable: does the PC accept a 1600×1200@65 mode through it (175.5 MHz pixel
   clock)? If not, 1280×1024@75 is the fallback.
2. Order the parts in `hardware/parts_order.csv` (DigiKey upload format; its "Checked" column
   says which listings were confirmed). Swap anything DigiKey flags as unavailable.
3. Solder the board (the two SOT-23 BSS138s first) and bring it up per `docs/DESIGN.md`.

## Layout

```
justfile                      every command (`just` lists them)
pyproject.toml, uv.lock       the uv project: dependencies, pytest and ruff settings
hardware/adc_bridge.py        schematic as code (parts, nets, values, notes)
hardware/netlib.py            tiny netlist library: ERC, KiCad netlist, BOM
hardware/check_footprints.py  every footprint exists and its pads match the pins
hardware/out/                 generated: adc_bridge.net, bom.csv, connections.md
hardware/parts_order.csv      shopping list with part numbers (DigiKey upload format)
hardware/adc_bridge.kicad_*   KiCad 10 project and board
hardware/sync_netlist.py      update the board from the netlist (like File > Import > Netlist)
hardware/place.py             outline, holes and placement; starts over each run
hardware/freeroute.py         route with Freerouting, widen 24 V, pour GND; starts over each run
hardware/silk.py              place the silkscreen labels
hardware/AdcBridge.pretty/    ADC receptacle footprint
hardware/footprints/          generator for that footprint (checked against Jason's drill file)
hardware/oshpark/             OSH Park's renders of the board as uploaded
firmware/                     MicroPython for the Pico (copy all *.py to the board)
tests/                        pytest: DDC/CI packet, EDID, the state machine on a simulated board
tools/edidtool.py             show / sanitise / build EDIDs on a PC
reference/                    Jason Olshefsky's ADC adapter Gerbers, footprint plot, scripts
```

## Commands

The repo is one uv project (`pyproject.toml`, `uv.lock`; tested with uv 0.13.5): `uv sync`
sets up pytest, mpremote and ruff, `uv sync --group reference` adds shapely and matplotlib for the
reference scripts. Every command is a recipe in the `justfile` (needs
[just](https://just.systems/man/en/), tested with 1.59.0); `just` lists them.

```
just check          # netlist + BOM (fails on ERC errors), footprint check, 20 tests, ruff
just fmt            # format with ruff and apply its safe fixes
just board          # after a schematic change: netlist, sync, place, route, silk, drc
just drc            # DRC summary; full report in hardware/out/drc.rpt
just kicad          # open the project in KiCad
just flash          # copy the firmware to the Pico
just repl           # the Pico's REPL
just edid show studio.bin
```

`just sync`, `place`, `route` and `silk` run the board steps one at a time. They need KiCad's
own Python (the `pcbnew` module ships with KiCad 10, not PyPI; the `kicad_python` variable at
the top of the justfile) and the PCB editor closed. `route` also needs `freerouting` on PATH
(AUR `freerouting-bin`; options: https://github.com/freerouting/freerouting/blob/master/docs/command_line_arguments.md).

`place` and `route` start over, so hand edits made in KiCad are lost. The `FIXES` and
`HIGH_CURRENT` tables in `freeroute.py` depend on the current placement and routing.

There is no KiCad schematic: `adc_bridge.py` is the schematic.

## Wiring off the board

- **24 V**: Mean Well GST160A24-R7B into a panel-mount Kycon KPJX-PM-4S-S DIN jack, 18 AWG to the
  J1 terminal block. On the R7B plug, pins 1 and 4 are +V and pins 2 and 3 are −V: jack 1+4 to
  J1-1, 2+3 to J1-2. Fuse: 7.5 A mini blade.
- **Video**: PC DisplayPort → DP-male-to-VGA-male converter cable → J2. Set the PC to
  1600×1200@65 or 1280×1024@75.
- **USB**: Adafruit 4090 USB-C breakout, data lines wired to J3: pin 2 D−, pin 3 D+, pin 4 GND
  (pin 1 VBUS unused).

## Firmware install

1. Hold the Pico's BOOTSEL button, plug its USB in, copy the stock MicroPython UF2 for the
   Raspberry Pi Pico onto the drive that appears.
2. Copy the firmware: `just flash` (mpremote from the uv environment).
3. For REPL debugging set `USE_WATCHDOG = False` in `config.py`, then `just repl`, Ctrl-C and
   `bridge.status()`.

Python files use 2-space indentation and 100-column lines; `just fmt` applies them (ruff).

## Credit

The ADC footprint is derived from Jason Olshefsky's ADC adapter Gerbers
(https://jasondoesitall.com/adc/, copy in `reference/jason-olshefsky-gerbers/`). Credit him if
this is published.
