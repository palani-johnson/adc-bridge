# ADC bridge tasks. `just` lists them.

# KiCad's own Python for the board scripts: pcbnew ships with KiCad 10, not PyPI, so these
# run outside the uv environment. Everything else runs in it (pyproject.toml).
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
  uv run pytest -q

# Lint and check formatting with ruff
lint:
  uv run ruff check .
  uv run ruff format --check .

# Format with ruff and apply its safe lint fixes
fmt:
  uv run ruff check --fix .
  uv run ruff format .

# Netlist, footprints, tests and lint
check: netlist footprints test lint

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
  uv run mpremote cp firmware/*.py :

# Open the Pico's REPL (Ctrl-C, then bridge.status())
repl:
  uv run mpremote

# EDID tool: just edid show FILE | sanitize IN OUT | fallback OUT
edid *args:
  uv run tools/edidtool.py {{args}}

# Trace copper connectivity in Jason's Gerbers: which holes share a net (reference group)
trace dir="reference/jason-olshefsky-gerbers":
  uv run --group reference reference/scripts/trace.py {{dir}}

# Plot the ADC footprint to reference/adc_footprint_plot.png (reference group)
plot-footprint:
  uv run --group reference reference/scripts/plot_fp.py hardware/AdcBridge.pretty/ADC_JAE_DV3R035N11_RA.kicad_mod reference/adc_footprint_plot.png

# Compare the design's pins with KiCad symbols: just symcheck MCU_Module:RaspberryPi_Pico ...
symcheck *symbols:
  {{kicad_python}} reference/scripts/symcheck.py /usr/share/kicad/symbols hardware {{symbols}}
