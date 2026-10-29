# ADC bridge tasks. `just` lists them.

# KiCad's own Python: the pcbnew module ships with KiCad 10, not PyPI
kicad_python := "python3"
pcb := "hardware/adc_bridge.kicad_pcb"

# List the recipes
default:
  @just --list --unsorted

# Regenerate netlist, BOM and connection list; fails on ERC errors
netlist:
  uv run hardware/adc_bridge.py

# Check every footprint exists and its pads match the pins (default: /usr/share/kicad/footprints)
footprints *dir:
  uv run hardware/check_footprints.py {{dir}}

# Run the firmware tests
test:
  uv run --with pytest pytest -q -p no:cacheprovider tests

# Netlist, footprints and tests
check: netlist footprints test

# Update the board from the netlist (PCB editor must be closed)
sync:
  {{kicad_python}} hardware/sync_netlist.py

# Outline, holes and placement; starts the layout over
place:
  {{kicad_python}} hardware/place.py

# Route with Freerouting, widen 24 V, pour GND; starts the routing over
route:
  {{kicad_python}} hardware/freeroute.py

# Place the silkscreen labels
silk:
  {{kicad_python}} hardware/silk.py

# Run DRC and print the summary (full report in hardware/out/drc.rpt)
drc:
  @kicad-cli pcb drc --severity-all -o hardware/out/drc.rpt {{pcb}} > /dev/null 2>&1
  @grep '^\*\* Found' hardware/out/drc.rpt

# After a schematic change: netlist, then rebuild the whole board and check it
board: netlist sync place route silk drc

# Open the project in KiCad
kicad:
  kicad hardware/adc_bridge.kicad_pro

# Copy the firmware to a Pico running stock MicroPython
flash:
  uvx mpremote cp firmware/*.py :

# Open the Pico's REPL (Ctrl-C, then bridge.status())
repl:
  uvx mpremote

# EDID tool: just edid show FILE | sanitize IN OUT | fallback OUT
edid *args:
  uv run tools/edidtool.py {{args}}

# Compare the design's pins with KiCad symbols: just symcheck MCU_Module:RaspberryPi_Pico ...
symcheck *symbols:
  {{kicad_python}} reference/scripts/symcheck.py /usr/share/kicad/symbols hardware {{symbols}}
