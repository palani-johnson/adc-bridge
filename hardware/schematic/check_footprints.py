"""Check that every footprint in the design exists and that its pad names match the part's pins.

  just hardware footprints                       # uses /usr/share/kicad/footprints
  just hardware footprints /path/to/footprints   # any KiCad 7-10 footprint folder

Rev A passes against the KiCad 10.0.5 library. KiCad 7 gives the USB-B and USB-C shield pads the names "5" and "S1", not "SH". Thus use KiCad 10, or change the names of those two pins.
"""

import contextlib
import io
import os
import re
import runpy
import sys
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))


def main(lib_root):
  with contextlib.redirect_stdout(io.StringIO()):
    g = runpy.run_path(os.path.join(HERE, "adc_bridge.py"), run_name="check")
  d = g["d"]
  problems = 0
  for fp in sorted({p.footprint for p in d.parts.values()}):
    lib, name = fp.split(":")
    root = (
      os.path.join(os.path.dirname(HERE), "kicad", "AdcBridge.pretty")
      if lib == "AdcBridge"
      else os.path.join(lib_root, lib + ".pretty")
    )
    path = os.path.join(root, name + ".kicad_mod")
    if not os.path.exists(path):
      print("missing footprint:", fp)
      problems += 1
      continue
    pads = set(re.findall(r'\(pad "?([^"\s)]*)"?\s', Path(path).read_text())) - {""}
    for p in d.parts.values():
      if p.footprint != fp:
        continue
      pins = {pin.num for pin in p.pins}
      if pins - pads:
        print(f"{p.ref} {fp}: pins with no pad {sorted(pins - pads)}")
        problems += 1
      if pads - pins:
        print(f"{p.ref} {fp}: pads with no pin {sorted(pads - pins)}")
        problems += 1
  print(f"{len(d.parts)} parts checked, {problems} problem(s)")
  return 1 if problems else 0


if __name__ == "__main__":
  sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "/usr/share/kicad/footprints"))
