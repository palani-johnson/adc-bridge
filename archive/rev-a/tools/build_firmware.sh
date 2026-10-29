#!/usr/bin/env bash
# Build MicroPython for the ADC bridge (REPL on the UART header, USB off) and optionally
# flash it over SWD with a Raspberry Pi Debug Probe.
#
#   bash tools/build_firmware.sh           # build only
#   bash tools/build_firmware.sh flash     # build, then program over SWD (header J7)
#
# Needs: git, cmake, make, python3, arm-none-eabi-gcc + newlib; openocd for flashing.
# Then copy the application over the UART console (Debug Probe UART on header J6):
#   mpremote connect /dev/ttyACM0 cp firmware/*.py :
set -euo pipefail

MP_VERSION="${MP_VERSION:-v1.29.0}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BOARD_DIR="$HERE/firmware/board/ADC_BRIDGE"
SRC="${XDG_CACHE_HOME:-$HOME/.cache}/adc-bridge/micropython-$MP_VERSION"
OUT="$HERE/firmware/build"

if [ ! -d "$SRC" ]; then
  git clone --depth 1 --branch "$MP_VERSION" https://github.com/micropython/micropython.git "$SRC"
fi
make -C "$SRC/mpy-cross" -j"$(nproc)"
make -C "$SRC/ports/rp2" BOARD_DIR="$BOARD_DIR" submodules
make -C "$SRC/ports/rp2" BOARD_DIR="$BOARD_DIR" -j"$(nproc)"

mkdir -p "$OUT"
cp "$SRC/ports/rp2/build-ADC_BRIDGE/firmware.elf" "$SRC/ports/rp2/build-ADC_BRIDGE/firmware.uf2" "$OUT/"
echo "built $OUT/firmware.elf (MicroPython $MP_VERSION)"

if [ "${1:-}" = "flash" ]; then
  openocd -f interface/cmsis-dap.cfg -f target/rp2040.cfg -c "adapter speed 5000" \
    -c "program $OUT/firmware.elf verify reset exit"
fi
