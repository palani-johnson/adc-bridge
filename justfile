# ADC bridge tasks. `just` lists them; `just firmware` lists the firmware's (firmware/justfile).
#
# The firmware is Rust (cargo, in firmware/). hardware/ is a uv project; its recipes run with
# --project so the scripts get its environment. The reference scripts declare their own
# dependencies inline (# /// script). The board scripts run on KiCad's own Python: pcbnew ships
# with KiCad 10, not PyPI.

mod firmware

kicad_python := "python3"
pcb := "hardware/adc_bridge.kicad_pcb"
ruff := "uvx ruff@0.17.3"

# List the recipes
default:
  @just --list --unsorted --list-submodules

# Regenerate netlist, BOM and connection list; fails on ERC errors
netlist:
  uv run --project hardware hardware/adc_bridge.py

# Check every footprint exists and its pads match the pins (default: /usr/share/kicad/footprints)
footprints *dir:
  uv run --project hardware hardware/check_footprints.py {{dir}}

# Lint and check formatting of the Python with ruff (settings in ruff.toml)
lint:
  {{ruff}} check .
  {{ruff}} format --check .

# Format with ruff and apply its safe lint fixes
fmt:
  {{ruff}} check --fix .
  {{ruff}} format .

# Netlist, footprints, Python lint, firmware tests and lint
check: netlist footprints lint firmware::test firmware::lint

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

# Trace copper connectivity in Jason's Gerbers: which holes share a net
trace dir="reference/jason-olshefsky-gerbers":
  uv run reference/scripts/trace.py {{dir}}

# Plot the ADC footprint to reference/adc_footprint_plot.png
plot-footprint:
  uv run reference/scripts/plot_fp.py hardware/AdcBridge.pretty/ADC_JAE_DV3R035N11_RA.kicad_mod reference/adc_footprint_plot.png

# Compare the design's pins with KiCad symbols: just symcheck MCU_Module:RaspberryPi_Pico ...
symcheck *symbols:
  uv run --project hardware reference/scripts/symcheck.py /usr/share/kicad/symbols hardware {{symbols}}
