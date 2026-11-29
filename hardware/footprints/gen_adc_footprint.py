"""Generate the KiCad footprint for the JAE DV3R035N11 right-angle ADC receptacle.

The geometry comes from Jason Olshefsky's BatchPCB Gerbers for his ADC adapter (Eagle, 2012). People built his board and used it with real ADC displays.
The pad-to-pin map comes from a trace of the copper on that board. ADC pins 9/19/10 and C1-C4 connect to VGA pins 12/15/14 and 3/2/13/1. Pins 1/2 connect to the centre of the power jack. Pins 6/16/20/23/26 and both C5 tails connect to ground.

Origin = pin 1. +x goes along a row toward pin 10, and +y goes toward the board edge (the KiCad y axis points down). The dimensions are in inches from the Gerbers, converted to mm.

  just hardware gen-footprint  (uv run --project hardware hardware/footprints/gen_adc_footprint.py)
"""

import os

IN = 25.4
P = 0.075 * IN  # 1.905 mm pitch and row spacing

# (pad name, x in, y in) relative to pin 1, y positive toward the board edge
pads = []
for n in range(1, 31):
  row, col = divmod(n - 1, 10)
  pads.append((str(n), col * 0.075, row * 0.075, "sig"))
pads += [
  ("C1", 0.80, 0.03, "ana"),  # analog blue
  ("C2", 0.90, 0.03, "ana"),  # analog green
  ("C3", 0.80, 0.13, "ana"),  # analog H sync
  ("C4", 0.90, 0.13, "ana"),  # analog red
  ("C5", 0.85, -0.02, "ana"),  # RGB/DDC return blade, rear tail
  ("C5", 0.85, 0.18, "ana"),  # RGB/DDC return blade, front tail
  ("S", -0.245, 0.11, "shell"),  # shell tabs, plated, ground
  ("S", 1.145, 0.11, "shell"),
  ("", 0.0, 0.285, "peg"),  # plastic locating pegs, non-plated
  ("", 0.90, 0.285, "peg"),
]
EDGE_Y = 0.385  # board edge / connector face, from pin 1
BODY_X0, BODY_X1, BODY_Y0 = -0.38, 1.28, -0.069

# drill / pad in mm. Jason used 0.0425" pads on 0.9 mm holes (0.09 mm ring). These pads are 1.2 mm, for a 0.15 mm ring. This leaves 0.70 mm between pads at the 1.905 mm pitch.
SPEC = {
  "sig": (0.90, 1.20),
  "ana": (0.70, 1.10),
  "shell": (1.70, 3.20),
  "peg": (2.00, 2.00),
}

NAME = "ADC_JAE_DV3R035N11_RA"


def mm(v):
  return round(v * IN, 4)


def footprint():
  out = [
    f'(footprint "{NAME}" (version 20221018) (generator "gen_adc_footprint.py") (layer "F.Cu")',
    (
      '  (descr "Apple Display Connector receptacle, right angle, JAE DV3R035N11 (Surplus Sales). '
      'Geometry from Jason Olshefsky ADC adapter Gerbers; pin map traced from its copper.")'
    ),
    '  (tags "ADC Apple Display Connector DVI right-angle")',
    "  (attr through_hole)",
    f'  (fp_text reference "REF**" (at {mm(0.45)} {mm(-0.16)}) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))',
    f'  (fp_text value "{NAME}" (at {mm(0.45)} {mm(EDGE_Y + 0.06)}) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))',
  ]
  x0, x1, y0, ye = mm(BODY_X0), mm(BODY_X1), mm(BODY_Y0), mm(EDGE_Y)
  for layer, w in (("F.Fab", 0.1), ("F.SilkS", 0.12)):
    out.append(
      f'  (fp_line (start {x0} {y0}) (end {x1} {y0}) (stroke (width {w}) (type solid)) (layer "{layer}"))'
    )
    out.append(
      f'  (fp_line (start {x0} {y0}) (end {x0} {ye}) (stroke (width {w}) (type solid)) (layer "{layer}"))'
    )
    out.append(
      f'  (fp_line (start {x1} {y0}) (end {x1} {ye}) (stroke (width {w}) (type solid)) (layer "{layer}"))'
    )
  out.append(
    f'  (fp_line (start {x0} {ye}) (end {x1} {ye}) (stroke (width 0.1) (type solid)) (layer "F.Fab"))'
  )
  out.append(
    f'  (fp_line (start {x0 - 2} {ye}) (end {x1 + 2} {ye}) (stroke (width 0.15) (type dash)) (layer "Dwgs.User"))'
  )
  out.append(
    f'  (fp_text user "BOARD EDGE = connector face" (at {mm(0.45)} {round(ye - 0.8, 3)}) (layer "Dwgs.User") '
    "(effects (font (size 0.8 0.8) (thickness 0.12))))"
  )
  cx0, cx1, cy0 = round(x0 - 0.25, 3), round(x1 + 0.25, 3), round(y0 - 0.25, 3)
  for a, b in (
    ((cx0, cy0), (cx1, cy0)),
    ((cx1, cy0), (cx1, ye)),
    ((cx1, ye), (cx0, ye)),
    ((cx0, ye), (cx0, cy0)),
  ):
    out.append(
      f'  (fp_line (start {a[0]} {a[1]}) (end {b[0]} {b[1]}) (stroke (width 0.05) (type solid)) (layer "F.CrtYd"))'
    )
  # pin 1 marker
  out.append(
    f'  (fp_circle (center {mm(-0.06)} {mm(-0.06)}) (end {mm(-0.06) + 0.25} {mm(-0.06)}) (stroke (width 0.12) (type solid)) (fill solid) (layer "F.SilkS"))'
  )
  for name, x, y, kind in pads:
    drill, size = SPEC[kind]
    if kind == "peg":
      out.append(
        f'  (pad "" np_thru_hole circle (at {mm(x)} {mm(y)}) (size {size} {size}) (drill {drill}) (layers "*.Cu" "*.Mask"))'
      )
    else:
      shape = "rect" if name == "1" else "circle"
      out.append(
        f'  (pad "{name}" thru_hole {shape} (at {mm(x)} {mm(y)}) (size {size} {size}) (drill {drill}) (layers "*.Cu" "*.Mask"))'
      )
  out.append(")")
  return "\n".join(out) + "\n"


# Jason's hole positions (inches, his board coordinates) for the self-check below.
JASON_PIN1 = (1.8685, 0.5785)
JASON_HOLES = {
  "sig": [(1.8685 + 0.075 * c, y) for y in (0.5785, 0.5035, 0.4285) for c in range(10)],
  "ana": [
    (2.6685, 0.4485),
    (2.7185, 0.3985),
    (2.7685, 0.4485),
    (2.7685, 0.5485),
    (2.7185, 0.5985),
    (2.6685, 0.5485),
  ],
  "shell": [(1.6235, 0.4685), (3.0135, 0.4685)],
  "peg": [(1.8685, 0.2935), (2.7685, 0.2935)],
}


def self_check():
  for kind, holes in JASON_HOLES.items():
    mine = sorted(
      (round(JASON_PIN1[0] + x, 4), round(JASON_PIN1[1] - y, 4)) for _, x, y, k in pads if k == kind
    )
    theirs = sorted((round(a, 4), round(b, 4)) for a, b in holes)
    assert mine == theirs, (kind, mine, theirs)
  assert round(JASON_PIN1[1] - EDGE_Y, 4) == 0.1935  # Jason's board edge
  return True


if __name__ == "__main__":
  self_check()
  here = os.path.dirname(os.path.abspath(__file__))
  lib = os.path.join(here, "..", "kicad", "AdcBridge.pretty")
  os.makedirs(lib, exist_ok=True)
  path = os.path.join(lib, NAME + ".kicad_mod")
  with open(path, "w") as f:
    f.write(footprint())
  print("self-check against Jason's drill file passed; wrote", os.path.relpath(path))
