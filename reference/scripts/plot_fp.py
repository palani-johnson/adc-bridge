# /// script
# requires-python = ">=3.11"
# dependencies = ["matplotlib"]
# ///
import re
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Rectangle

src = Path(sys.argv[1]).read_text()
fig, ax = plt.subplots(figsize=(11, 4.2))
for m in re.finditer(
  r'\(pad "([^"]*)" (\w+) (\w+) \(at ([-\d.]+) ([-\d.]+)\) \(size ([\d.]+) [\d.]+\) \(drill ([\d.]+)\)',
  src,
):
  name, kind, shape, x, y, size, drill = m.groups()
  x, y, size, drill = float(x), -float(y), float(size), float(drill)
  col = "#bbb" if kind == "np_thru_hole" else "#d9a441"
  if shape == "rect":
    ax.add_patch(Rectangle((x - size / 2, y - size / 2), size, size, color=col))
  else:
    ax.add_patch(Circle((x, y), size / 2, color=col))
  ax.add_patch(Circle((x, y), drill / 2, color="white"))
  ax.text(x, y, name, ha="center", va="center", fontsize=6.5)
for m in re.finditer(
  r'\(fp_line \(start ([-\d.]+) ([-\d.]+)\) \(end ([-\d.]+) ([-\d.]+)\).*?\(layer "([^"]+)"\)', src
):
  x1, y1, x2, y2, layer = m.groups()
  if layer in ("F.SilkS", "Dwgs.User"):
    ax.plot(
      [float(x1), float(x2)],
      [-float(y1), -float(y2)],
      "k-" if layer == "F.SilkS" else "r--",
      lw=0.8,
    )
ax.text(11.4, -10.6, "board edge / connector face", color="r", ha="center", fontsize=8)
ax.set_aspect("equal")
ax.set_xlim(-13, 36)
ax.set_ylim(-12, 3)
ax.set_xlabel("mm (origin = pin 1)")
ax.set_title("ADC_JAE_DV3R035N11_RA, component side")
plt.tight_layout()
plt.savefig(sys.argv[2], dpi=140)
