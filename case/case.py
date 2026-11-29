"""Laser-cut wooden case for the ADC bridge board, modelled in build123d.

  just case build   (uv run --project case case/case.py)

One 3D model makes the two outputs: the cut sheet (case/out/case_cut.svg) and a hidden-line drawing (case/out/case.svg). The cut sheet shows each panel flat, with the kerf applied.

Construction, all 2 mm wood, nothing sticking out past the walls:
- The walls run SKIRT mm below the floor, so they are the stand; the floor is raised inside them.
  Its fingers go through slots in the walls: the only joints that show through.
- Every other edge is a flush finger joint: the four corners (glued) and the lid's four edges.
  The lid's fingers sit between fingers on the walls' top edges, so it is held sideways but lifts
  straight off (fuse, Pico); glue it too if it never needs to come off.
- Assembly order, so the walls go on around the board's connectors:
  1. Screw the board to the floor on stacks of spacer rings.
  2. Glue and slide the front and back walls on (the ADC and VGA connectors go through them).
  3. Glue and slide the side walls on from the sides. Their corner fingers pass between the
     front and back walls' fingers, which sit at other heights, so nothing jams.

To make a joint, the script gives one panel a tab and cuts the same tab out of the other panel (a boolean cut). Thus the slots always agree with the tabs. The hole positions come from the KiCad board. The heights are the constants below. They come from the part drawings where a drawing was read, and have the mark MEASURE where not.

Box coordinates (mm, right-handed): X to the right, Y from the inner face of the front wall toward the back, Z up from the top face of the floor. Board coordinates change to box coordinates as X = x - BOX_X0, Y = BOX_Y1 - y.

Sources:
- Kycon K61X-E15S-NJ drawing (VGA): flange 30.81 x 12.55 mm, bottom level with the board; D-shell
  16.33 x 7.90 mm; jackscrews 24.99 mm apart, hex 5.8 mm proud of the flange.
  https://www.kycon.com/Pub_Eng_Draw/K61X-E15S-NJ.pdf
- KiCad footprint: VGA mounting holes 4.94 mm from the board edge (Kycon: 5.00 to the flange's back).
- Kycon KPJX-PM-4S-S drawing (DIN jack): mounts behind the panel with two M2.5 screws from the
  front, 19.0 mm apart, screw length 6.60 mm + panel; body 14.7 x 25.7 mm, 10.15 mm deep.
  https://www.kycon.com/Pub_Eng_Draw/KPJX-PM-4S-S.pdf
- Adafruit 4090 board file (USB-C breakout): 20.32 x 13.97 mm, receptacle on a long edge, two
  2.5 mm holes 15.24 mm apart, 2.54 mm in from that edge.
  https://github.com/adafruit/Adafruit-USB-C-Downstream-Breakout
"""

import math
from pathlib import Path

import sexpdata
from build123d import (
  Axis,
  Box,
  Circle,
  Color,
  Compound,
  Cylinder,
  ExportSVG,
  FontStyle,
  Kind,
  Plane,
  Polygon,
  Pos,
  RectangleRounded,
  Text,
  Vector,
  extrude,
  fillet,
  offset,
)

HERE = Path(__file__).resolve().parent
PCB = HERE.parent / "hardware" / "kicad" / "adc_bridge.kicad_pcb"
CUT_OUT = HERE / "out" / "case_cut.svg"
DRAWING_OUT = HERE / "out" / "case.svg"

# --- Material and fit -------------------------------------------------------------------------
T = 2.0  # wood thickness. 2 mm keeps the VGA and ADC plugs engaging through the walls
KERF = 0.15  # width of the laser cut. Measure: cut a 20 mm square, kerf = 20 - its size
CLEARANCE = 0.1  # play in each joint (tab narrower than its slot by this much)
LID_CLEARANCE = 0.2  # play in the lid's finger joints, so it lifts off
LID_FINGER = 15.0  # rough length of each finger along the lid's edges
SKIRT = 6.0  # walls below the floor; hides the screw heads under it
TAB = 10.0  # length of the floor's fingers
CORNER_FINGERS = 5  # segments up each corner (odd: the side walls take both ends)

# --- Box (inside) -----------------------------------------------------------------------------
BAY = 24.0  # space left of the board for the USB-C breakout (back) and the DIN jack (left wall)
BOX_X0 = 100.0 - BAY  # board x of the left wall's inner face
BOX_Y1 = 165.0  # board y of the front wall's inner face: the ADC face, at the board's front edge
D = BOX_Y1 - 99.0  # back wall's inner face: 1 mm behind the board edge for the VGA flange
W = 189.0 + 1.0 - BOX_X0  # 1 mm clearance on the right
H = 30.0  # floor to lid: 6 mm rings + 1.6 mm board + ~21 mm for Q1 (TO-220) and C1 (10x16)
Z0 = -T - SKIRT  # bottom of the walls

# --- Heights (Z above the floor's top face) ---------------------------------------------------
BOARD_RINGS = 3  # spacer rings under each board corner (M3 screw + nut through the stack)
USBC_RINGS = 2  # under each of the USB-C breakout's two holes (M2)
SPARE_RINGS = 2  # extra of each size
RING_OD = {"M3": 7.0, "M2": 5.5}  # outer diameters: clear of R11 and the walls
M3_HOLE = 3.4
M2_HOLE = 2.4
M25_HOLE = 2.8
STANDOFF = BOARD_RINGS * T
PCB_T = 1.6
BOARD_TOP = STANDOFF + PCB_T
VGA_FLANGE = (30.81, 12.55)  # Kycon drawing; flange bottom on the board
VGA_Z = BOARD_TOP + VGA_FLANGE[1] / 2
PICO_USB_Z = BOARD_TOP + 2.54 + 1.0 + 1.5  # header spacer + Pico board + half the receptacle
ADC_SIZE = (40.0, 13.0)  # MEASURE: placeholder opening around the ADC receptacle's shell
ADC_Z = BOARD_TOP + 7.0  # MEASURE: shell centre above the board
USBC_STANDOFF = USBC_RINGS * T
USBC_Z = USBC_STANDOFF + PCB_T + 1.6
USBC_X = BAY / 2
DIN_Y = D - 26.0  # DIN jack centre along the left wall, clear of the USB-C breakout
DIN_Z = H / 2
DIN_HOLE = 12.4  # front boss is ~11.9 mm on the drawing (scaled, not dimensioned): test-fit
DIN_SCREW_PITCH = 19.0
USB_SLOT = (14.0, 8.5)  # plug overmould clearance, so the plug reaches through the wall
FONT = "DejaVu Sans"

# --- KiCad board ------------------------------------------------------------------------------


def footprints():
  """Reference -> list of (pad name, x, y) in board coordinates."""
  board = sexpdata.loads(PCB.read_text())
  sym = sexpdata.Symbol

  def child(node, key):
    return next((c for c in node if isinstance(c, list) and c and c[0] == sym(key)), None)

  out = {}
  for fp in board:
    if not (isinstance(fp, list) and fp and fp[0] == sym("footprint")):
      continue
    at = child(fp, "at")
    fx, fy = at[1], at[2]
    rot = math.radians(at[3]) if len(at) > 3 else 0.0
    ref = next(c[2] for c in fp if isinstance(c, list) and c[:2] == [sym("property"), "Reference"])
    pads = []
    for p in fp:
      if isinstance(p, list) and p and p[0] == sym("pad"):
        pa = child(p, "at")
        x, y = pa[1], pa[2]
        # pad offsets are in the footprint's frame; KiCad turns counter-clockwise on screen
        c, s = math.cos(rot), math.sin(rot)
        pads.append((str(p[1]), fx + x * c + y * s, fy - x * s + y * c))
    out[ref] = pads
  return out


def centre(pads, names=None):
  sel = [p for p in pads if names is None or p[0] in names]
  return (sum(p[1] for p in sel) / len(sel), sum(p[2] for p in sel) / len(sel))


def box_xy(pt):
  return (pt[0] - BOX_X0, BOX_Y1 - pt[1])


# --- Model ------------------------------------------------------------------------------------


def block(x0, x1, y0, y1, z0, z1):
  return Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * Box(x1 - x0, y1 - y0, z1 - z0)


def spans(length, fractions):
  return [(f * length - TAB / 2, f * length + TAB / 2) for f in fractions]


class Panel:
  """One flat part: a slab, the tabs that go into other panels, holes, and engraved labels. `view` is the plane of its outer face, with z out of the box and x to the right of a person who looks at that face. The cut sheet shows each panel in this view, so the labels read correctly."""

  def __init__(self, name, slab, view, clearance=CLEARANCE):
    self.name, self.slab, self.view, self.clearance = name, slab, view, clearance
    self.tabs, self.cutters, self.labels = [], [], []
    self.solid = None

  def hole(self, sketch):
    """Cut a 2D shape drawn in this panel's view plane (box coordinates on that plane) straight through the panel."""
    self.cutters.append(extrude(self.view * sketch, amount=-3 * T, both=True))

  def label(self, text, u, v, size, align="centre"):
    self.labels.append((text, u, v, size, align))


def build(fps):
  vga = box_xy(centre(fps["J2"], {"SH"}))
  pico_x = box_xy(centre(fps["A1"], {str(n) for n in range(1, 41)}))[0]
  adc = box_xy(centre(fps["J4"], {"S"}))
  led_act = box_xy(centre(fps["D4"]))
  led_status = box_xy(centre(fps["D5"]))
  wake = box_xy(centre(fps["SW1"]))
  mounts = [box_xy((p[1], p[2])) for ref in ("H1", "H2", "H3", "H4") for p in fps[ref]]
  usbc_holes = [(USBC_X + dx, D - 2.54) for dx in (-15.24 / 2, 15.24 / 2)]

  front = Panel(
    "front", block(0, W, -T, 0, Z0, H), Plane(origin=(0, -T, 0), x_dir=(1, 0, 0), z_dir=(0, -1, 0))
  )
  back = Panel(
    "back",
    block(0, W, D, D + T, Z0, H),
    Plane(origin=(W, D + T, 0), x_dir=(-1, 0, 0), z_dir=(0, 1, 0)),
  )
  left = Panel(
    "left",
    block(-T, 0, 0, D, Z0, H),
    Plane(origin=(-T, D, 0), x_dir=(0, -1, 0), z_dir=(-1, 0, 0)),
  )
  right = Panel(
    "right",
    block(W, W + T, 0, D, Z0, H),
    Plane(origin=(W + T, 0, 0), x_dir=(0, 1, 0), z_dir=(1, 0, 0)),
  )
  floor = Panel("floor", block(0, W, 0, D, -T, 0), Plane(origin=(0, 0, 0)))
  lid = Panel("lid", block(0, W, 0, D, H, H + T), Plane(origin=(0, 0, H + T)), LID_CLEARANCE)

  # Each edge strip (T x T, where two panels meet) is divided into fingers. Each finger belongs to one of the two panels. At the corners, for the full height with the lid thickness, the side walls get the even segments (both ends, thus also the top corner cubes). The front and back walls get the odd segments.
  seg = (H + T - Z0) / CORNER_FINGERS
  for i in range(CORNER_FINGERS):
    z0, z1 = Z0 + i * seg, Z0 + (i + 1) * seg
    for x0, x1 in ((-T, 0), (W, W + T)):
      for y0, y1 in ((-T, 0), (D, D + T)):
        if i % 2 == 0:
          owner = left if x0 < 0 else right
        else:
          owner = front if y0 < 0 else back
        owner.tabs.append(block(x0, x1, y0, y1, z0, z1))
  # Lid edges: the walls take the even segments (both ends, next to the corners), the lid the odd ones
  for length, walls in ((W, (front, back)), (D, (left, right))):
    n = round(length / LID_FINGER) // 2 * 2 + 1
    for i in range(n):
      a, b = i * length / n, (i + 1) * length / n
      for wall in walls:
        if wall is front:
          strip = block(a, b, -T, 0, H, H + T)
        elif wall is back:
          strip = block(a, b, D, D + T, H, H + T)
        elif wall is left:
          strip = block(-T, 0, a, b, H, H + T)
        else:
          strip = block(W, W + T, a, b, H, H + T)
        (wall if i % 2 == 0 else lid).tabs.append(strip)
  # floor: fingers through all four walls
  floor.tabs += [block(a, b, -T, 0, -T, 0) for a, b in spans(W, (0.2, 0.5, 0.8))]
  floor.tabs += [block(a, b, D, D + T, -T, 0) for a, b in spans(W, (0.2, 0.5, 0.8))]
  floor.tabs += [block(-T, 0, a, b, -T, 0) for a, b in spans(D, (0.3, 0.7))]
  floor.tabs += [block(W, W + T, a, b, -T, 0) for a, b in spans(D, (0.3, 0.7))]

  # back wall (its view plane: u = W - X, v = Z)
  u = W - vga[0]
  bot = 16.33 + 2.6 - 2 * (7.90 + 2.6) * math.tan(math.radians(10))  # D-shell + clearance
  top, h = 16.33 + 2.6, 7.90 + 2.6
  dsub = Polygon((-bot / 2, -h / 2), (bot / 2, -h / 2), (top / 2, h / 2), (-top / 2, h / 2))
  back.hole(Pos(u, VGA_Z) * fillet(dsub.vertices(), 1.5))
  for s in (-24.99 / 2, 24.99 / 2):
    back.hole(Pos(u + s, VGA_Z) * Circle(3.0))  # jackscrew hex passes through
  back.label("VGA IN", u, VGA_Z + 8.5, 3.2)
  back.hole(Pos(W - pico_x, PICO_USB_Z) * RectangleRounded(*USB_SLOT, 2.5))
  back.label("FIRMWARE", W - pico_x, PICO_USB_Z + 6.5, 2.6)
  back.hole(Pos(W - USBC_X, USBC_Z) * RectangleRounded(*USB_SLOT, 2.5))
  back.label("USB", W - USBC_X, USBC_Z + 6.5, 3.2)

  # left wall (u = D - Y, v = Z)
  u = D - DIN_Y
  left.hole(Pos(u, DIN_Z) * Circle(DIN_HOLE / 2))
  for s in (-DIN_SCREW_PITCH / 2, DIN_SCREW_PITCH / 2):
    left.hole(Pos(u, DIN_Z + s) * Circle(M25_HOLE / 2))
  left.label("24 V", u + 15, DIN_Z, 3.2, "left")

  # front wall (u = X, v = Z)
  front.hole(Pos(adc[0], ADC_Z) * RectangleRounded(*ADC_SIZE, 2.0))
  front.label("ADC", adc[0], ADC_Z + ADC_SIZE[1] / 2 + 3, 3.2)

  # lid and floor (u = X, v = Y)
  for (x, y), text in ((led_act, "ACTIVE"), (led_status, "STATUS")):
    lid.hole(Pos(x, y) * Circle(2.0))
    lid.label(text, x + 4, y, 2.6, "left")
  lid.hole(Pos(*wake) * Circle(1.75))
  lid.label("WAKE", wake[0], wake[1] - 5, 2.6)
  lid.label("ADC BRIDGE", W / 2, D - 12, 6.0)
  for x, y in mounts:
    floor.hole(Pos(x, y) * Circle(M3_HOLE / 2))
  for x, y in usbc_holes:
    floor.hole(Pos(x, y) * Circle(M2_HOLE / 2))
  floor.label("BACK  (this face up, inside)", W / 2, D - 6, 3.0)

  panels = [front, back, left, right, floor, lid]
  for p in panels:
    others = [t for q in panels if q is not p for t in q.tabs]
    solid = p.slab + p.tabs - others
    p.solid = solid - p.cutters if p.cutters else solid

  rings = []
  for x, y in mounts:
    rings += [ring(x, y, k, "M3", M3_HOLE) for k in range(BOARD_RINGS)]
  for x, y in usbc_holes:
    rings += [ring(x, y, k, "M2", M2_HOLE) for k in range(USBC_RINGS)]

  parts = board_parts(fps, vga, adc, pico_x)
  return panels, rings, parts


def ring(x, y, k, size, hole):
  r = RING_OD[size] / 2
  z = (k + 0.5) * T
  return Pos(x, y, z) * (Cylinder(r, T) - Cylinder(hole / 2, T))


def board_parts(fps, vga, adc, pico_x):
  """Rough blocks for the board and its bigger parts, for the drawing only."""
  vx, ax, bt = vga[0], adc[0], BOARD_TOP
  fw, fh = VGA_FLANGE
  parts = [
    block(BAY, BAY + 89.0, 0, D - 1.0, STANDOFF, bt),  # board
    block(vx - fw / 2, vx + fw / 2, D - 1.0, D, bt, bt + fh),  # VGA flange
    block(vx - 12, vx + 12, D - 9.9, D - 1.0, bt, bt + 11),  # VGA body
    block(ax - 21, ax + 21, 0, 11.5, bt, bt + 13),  # ADC receptacle
    block(pico_x - 10.5, pico_x + 10.5, D - 52.3, D - 1.3, bt + 2.54, bt + 3.54),  # Pico
    block(pico_x - 4, pico_x + 4, D - 5.6, D - 0.3, bt + 3.54, bt + 6.2),  # Pico USB
    block(USBC_X - 10.16, USBC_X + 10.16, D - 13.97, D, USBC_STANDOFF, USBC_STANDOFF + PCB_T),
    block(USBC_X - 4.5, USBC_X + 4.5, D - 7.3, D, USBC_STANDOFF + PCB_T, USBC_Z + 1.6),
    block(0, 10.15, DIN_Y - 7.35, DIN_Y + 7.35, DIN_Z - 12.85, DIN_Z + 12.85),  # DIN jack body
  ]
  for ref, (w, d, h) in (
    ("C1", (10, 10, 17.5)),
    ("Q1", (10.2, 4.6, 19.0)),
    ("U1", (11.6, 8.5, 10.2)),
    ("J1", (10.2, 9.8, 12.5)),
  ):
    x, y = box_xy(centre(fps[ref]))
    parts.append(block(x - w / 2, x + w / 2, y - d / 2, y + d / 2, bt, bt + h))
  return parts


# --- Cut sheet --------------------------------------------------------------------------------


def flat(p):
  """The outer face of the panel in the XY plane, as seen from outside, with the kerf and the joint clearance applied. The outline becomes larger by half the kerf, and each hole becomes smaller by the same distance."""
  normal = Axis(p.view.origin, p.view.z_dir)
  face = p.solid.faces().filter_by(normal).sort_by(normal)[-1]
  local = p.view.to_local_coords(face)
  return offset(local, amount=(KERF - p.clearance) / 2, kind=Kind.INTERSECTION).faces()[0]


def labels(p):
  out = []
  for text, u, v, size, align in p.labels:
    if align == "left":
      t = Text(text, size, font=FONT, font_style=FontStyle.BOLD, align=None)
      bb = t.bounding_box()
      out.append(Pos(u - bb.min.X, v - (bb.min.Y + bb.max.Y) / 2) * t)
    else:
      out.append(Pos(u, v) * Text(text, size, font=FONT, font_style=FontStyle.BOLD))
  return out


def write_cut_sheet(panels):
  gap = 4.0
  by = {p.name: p for p in panels}
  rows = [("lid", "floor"), ("front", "back"), ("left", "right")]
  cut, engrave = [], []
  y = 0.0
  x_end = 0.0
  for row in rows:
    x, row_h = 0.0, 0.0
    for name in row:
      p = by[name]
      face = flat(p)
      bb = face.bounding_box()
      move = Pos(x - bb.min.X, -y - bb.max.Y)
      cut.append(move * face)
      engrave += [move * t for t in labels(p)]
      x += bb.size.X + gap
      row_h = max(row_h, bb.size.Y)
    x_end = x
    y += row_h + gap

  # spacer rings in the free space right of the last row
  rings = [("M3", M3_HOLE)] * (4 * BOARD_RINGS + SPARE_RINGS)
  rings += [("M2", M2_HOLE)] * (2 * USBC_RINGS + SPARE_RINGS)
  pitch = max(RING_OD.values()) + 2.0
  top = y - gap - row_h
  per_col = int(row_h // pitch)
  for i, (size, hole) in enumerate(rings):
    shape = Circle(RING_OD[size] / 2 + KERF / 2) - Circle(hole / 2 - KERF / 2)
    cut.append(
      Pos(x_end + pitch / 2 + (i // per_col) * pitch, -top - pitch / 2 - (i % per_col) * pitch)
      * shape
    )

  svg = ExportSVG(margin=4.0, fit_to_stroke=False)
  svg.add_layer("cut", line_color=Color(1, 0, 0), fill_color=None, line_weight=0.1)
  svg.add_layer("engrave", line_color=None, fill_color=Color(0, 0, 0))
  for face in cut:
    svg.add_shape(face.wires(), layer="cut")
  svg.add_shape(engrave, layer="engrave")
  svg.write(CUT_OUT)
  size = Compound(cut).bounding_box().size
  return size.X, size.Y


# --- Drawing ----------------------------------------------------------------------------------


def write_drawing(panels, rings, parts):
  closed = [p.solid for p in panels] + rings + parts
  gap = 30.0
  shift = {"front": (0, -gap, 0), "back": (0, gap, 0), "left": (-gap, 0, 0)}
  shift |= {"right": (gap, 0, 0), "lid": (0, 0, 1.6 * gap)}
  exploded = [Pos(*shift.get(p.name, (0, 0, 0))) * p.solid for p in panels] + rings + parts
  views = [
    ("Closed, from the back left", closed, (-1, 1, 0.9)),
    ("Closed, from the front right", closed, (1, -1, 0.9)),
    (
      "Exploded: front and back slide on, then the sides; the lid lifts off",
      exploded,
      (1, -1, 0.9),
    ),
  ]
  svg = ExportSVG(margin=5.0, line_weight=0.25)
  svg.add_layer("visible", line_color=Color(0.1, 0.1, 0.1), line_weight=0.25)
  svg.add_layer("text", line_color=None, fill_color=Color(0.1, 0.1, 0.1))
  x = 0.0
  for title, shapes, look in views:
    model = Compound(shapes)
    centre_pt = model.bounding_box().center()
    eye = centre_pt + Vector(*look) * 1000
    visible, _hidden = model.project_to_viewport(eye, look_at=centre_pt)
    bb = Compound(visible).bounding_box()
    move = Pos(x - bb.min.X, -bb.max.Y)
    svg.add_shape([move * e for e in visible], layer="visible")
    svg.add_shape(Pos(x + bb.size.X / 2, 12) * Text(title, 5.0, font=FONT), layer="text")
    x += bb.size.X + 25.0
  svg.write(DRAWING_OUT)


def outside():
  return f"{W + 2 * T:.0f} x {D + 2 * T:.0f} x {H + T - Z0:.0f} mm (W x D x H), {T:g} mm wood"


def main():
  panels, rings, parts = build(footprints())
  sw, sh = write_cut_sheet(panels)
  write_drawing(panels, rings, parts)
  print(outside())
  print(f"cut sheet {sw:.0f} x {sh:.0f} mm -> {CUT_OUT}")
  print(f"drawing -> {DRAWING_OUT}")


if __name__ == "__main__":
  main()
