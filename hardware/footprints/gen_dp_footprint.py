# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Generate the KiCad footprint for the Molex 47272-0001 / 47272-0024 DisplayPort receptacle
(full size, right angle, SMT, 20 contacts at 0.5 mm in one row, 4 plated shell tabs, 1 peg).

Geometry is copied from the footprint in jorticus/DPSwitch (CERN-OHL-S v2, KiCad 5, 2021),
a built 4-layer DisplayPort switch that used three 47272 receptacles. Its pads came from the
SamacSys / Library Loader model of 47272-0024. In that board the edge sits 1.0 mm in front
of the body outline, which is where the Dwgs.User edge line is drawn here.

Origin = footprint centre. +y runs toward the connector mouth (board edge).

  uv run hardware/footprints/gen_dp_footprint.py
"""
import os

NAME = "DisplayPort_Molex_47272-0001_Horizontal"

# signal pads: pin n at x = 5.5 - 0.5*(n-1), y = -6.36, 0.28 x 2.4 mm
SIG_Y, SIG_W, SIG_L = -6.36, 0.28, 2.4
SIG = [(str(n), round(5.5 - 0.5 * (n - 1), 3), SIG_Y) for n in range(1, 21)]
# shell tabs (plated, pad "S") and the plastic peg (non-plated)
SHELL = [(-8.25, -3.76, 1.7734, 2.66), (8.25, -3.76, 1.7734, 2.66),
         (-8.25, 3.02, 1.321, 1.982), (8.25, 3.02, 1.321, 1.982)]
PEG = (0.0, 3.8, 1.45)
BODY = (-8.45, -5.9, 8.45, 8.1)
EDGE_Y = 9.1


def footprint():
  x0, y0, x1, y1 = BODY
  o = [f'(footprint "{NAME}" (version 20221018) (generator "gen_dp_footprint.py") (layer "F.Cu")',
       '  (descr "DisplayPort receptacle, Molex 47272-0001/-0024, right angle SMT. Pads from jorticus/DPSwitch '
       '(CERN-OHL-S v2), originally SamacSys 47272-0024.")',
       '  (tags "DisplayPort DP receptacle Molex 47272")',
       '  (attr smd)',
       f'  (fp_text reference "REF**" (at 0 {y0 - 2.6}) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))',
       f'  (fp_text value "{NAME}" (at 0 {y1 + 2.2}) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))']
  for a, b in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
    o.append(f'  (fp_line (start {a[0]} {a[1]}) (end {b[0]} {b[1]}) (stroke (width 0.1) (type solid)) (layer "F.Fab"))')
  # silk: rear corners clear of the pad row, sides from the front shell tabs forward
  for a, b in (((x1, y0), (5.9, y0)), ((x0, y0), (-4.4, y0)), ((x1, 5.1), (x1, y1)), ((x0, 5.1), (x0, y1)),
               ((x0, y1), (x1, y1))):
    o.append(f'  (fp_line (start {a[0]} {a[1]}) (end {b[0]} {b[1]}) (stroke (width 0.12) (type solid)) (layer "F.SilkS"))')
  o.append(f'  (fp_circle (center 5.5 -8.0) (end 5.7 -8.0) (stroke (width 0.12) (type solid)) (fill solid) (layer "F.SilkS"))')
  for a, b in (((-10.58, -9.1), (10.58, -9.1)), ((10.58, -9.1), (10.58, 9.1)), ((10.58, 9.1), (-10.58, 9.1)),
               ((-10.58, 9.1), (-10.58, -9.1))):
    o.append(f'  (fp_line (start {a[0]} {a[1]}) (end {b[0]} {b[1]}) (stroke (width 0.05) (type solid)) (layer "F.CrtYd"))')
  o.append(f'  (fp_line (start -12 {EDGE_Y}) (end 12 {EDGE_Y}) (stroke (width 0.15) (type dash)) (layer "Dwgs.User"))')
  o.append(f'  (fp_text user "BOARD EDGE" (at 0 {EDGE_Y - 0.8}) (layer "Dwgs.User") (effects (font (size 0.8 0.8) (thickness 0.12))))')
  for n, x, y in SIG:
    o.append(f'  (pad "{n}" smd rect (at {x} {y}) (size {SIG_W} {SIG_L}) (layers "F.Cu" "F.Paste" "F.Mask"))')
  for x, y, drill, size in SHELL:
    o.append(f'  (pad "S" thru_hole circle (at {x} {y}) (size {size} {size}) (drill {drill}) (layers "*.Cu" "*.Mask"))')
  x, y, drill = PEG
  o.append(f'  (pad "" np_thru_hole circle (at {x} {y}) (size {drill} {drill}) (drill {drill}) (layers "*.Cu" "*.Mask"))')
  o.append(")")
  return "\n".join(o) + "\n"


def self_check():
  xs = [x for _, x, _ in SIG]
  assert len(SIG) == 20 and all(abs((a - b) - 0.5) < 1e-9 for a, b in zip(xs, xs[1:]))
  assert SIG_W < 0.5 - 0.2                     # >= 0.2 mm copper gap between signal pads
  return True


if __name__ == "__main__":
  self_check()
  here = os.path.dirname(os.path.abspath(__file__))
  path = os.path.join(here, "..", "AdcBridge.pretty", NAME + ".kicad_mod")
  with open(path, "w") as f:
    f.write(footprint())
  print("wrote", os.path.relpath(path))
