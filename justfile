# ADC bridge tasks. `just` lists them, including the hardware (hardware/justfile), firmware (firmware/justfile), case (case/justfile) and pc (pc/justfile) modules: `just hardware <recipe>`, `just firmware <recipe>`, `just case <recipe>`, `just pc <recipe>`.
#
# The firmware is in Rust (cargo, in firmware/). hardware/, case/ and pc/ are uv projects. The reference scripts declare their dependencies inline (# /// script).

mod hardware
mod firmware
mod case
mod pc

ruff := "uvx ruff@0.17.3"

# List the recipes
default:
  @just --list --unsorted --list-submodules

# Lint and check formatting of the Python with ruff (settings in ruff.toml)
lint:
  {{ruff}} check .
  {{ruff}} format --check .

# Format with ruff and apply its safe lint fixes
fmt:
  {{ruff}} check --fix .
  {{ruff}} format .

# Netlist, footprints, Python lint, firmware tests and lint
check: hardware::check lint firmware::test firmware::lint

# Trace copper connectivity in Jason's Gerbers: which holes share a net
trace dir="reference/jason-olshefsky-gerbers":
  uv run reference/scripts/trace.py {{dir}}

# Plot the ADC footprint to reference/adc_footprint_plot.png
plot-footprint:
  uv run reference/scripts/plot_fp.py hardware/kicad/AdcBridge.pretty/ADC_JAE_DV3R035N11_RA.kicad_mod reference/adc_footprint_plot.png

# Compare the design's pins with KiCad symbols: just symcheck MCU_Module:RaspberryPi_Pico ...
symcheck *symbols:
  uv run --project hardware reference/scripts/symcheck.py /usr/share/kicad/symbols hardware/schematic {{symbols}}
