# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""EDID helper for the ADC bridge. Shares firmware/edid.py with the RP2040 code.

  uv run tools/edidtool.py show EDID.bin
  uv run tools/edidtool.py sanitize IN.bin OUT.bin     # only the modes the CRT can sync
  uv run tools/edidtool.py fallback OUT.bin            # a minimal EDID with the two VESA modes

On Linux you can dump the display's EDID through the DP-to-VGA dongle with
`cat /sys/class/drm/card*-DP-*/edid > studio.bin`. If the PC offers modes the CRT cannot sync,
load a sanitised copy as an EDID override (Linux: drm.edid_firmware=; Windows: CRU).
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "firmware"))
import config  # noqa: E402
import edid  # noqa: E402

# Same experimental-mode policy the board uses.
edid.configure(config.ALLOW_INTERLACED, config.PCLK_MAX_MHZ, config.EXTRA_MODES)


def main(argv):
  if len(argv) < 2:
    print(__doc__)
    return 2
  cmd = argv[1]
  if cmd == "show":
    data = open(argv[2], "rb").read()
    print("\n".join(edid.describe(data)))
  elif cmd == "sanitize":
    data = open(argv[2], "rb").read()
    out, report = edid.sanitize(data)
    print("\n".join(report))
    if out is None:
      print("nothing usable; writing the fallback EDID instead")
      out = edid.fallback()
    open(argv[3], "wb").write(bytes(out))
    print("\n".join(edid.describe(out)))
  elif cmd == "fallback":
    out = edid.fallback()
    open(argv[2], "wb").write(bytes(out))
    print("\n".join(edid.describe(out)))
  else:
    print(__doc__)
    return 2
  return 0


if __name__ == "__main__":
  sys.exit(main(sys.argv))
