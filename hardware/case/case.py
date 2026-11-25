# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy>=2.3", "matplotlib>=3.10"]
# ///
"""Laser-cut wooden case for the ADC bridge board: cut sheet (SVG) and an isometric render (PNG).

  just hardware case   (uv run hardware/case/case.py)

Six panels of one wood thickness (T). The four walls join at the corners with finger joints and
stand on the base with tabs in slots (glue these). The lid drops onto tabs on the wall tops and
lifts off for the fuse and the Pico. The board sits on stacks of wooden spacer rings (cut on the
same sheet), held by a screw and nut through base, rings and board:
  board corners: 3 rings (6 mm), M3 x 12 mm screw + M3 nut
  USB-C breakout: 2 rings (4 mm), M2 x 10 mm screw + M2 nut
Screw lengths: 2 mm base + rings + 1.6 mm board + nut. Thicker or thinner plywood (2 mm sheets
vary by a few tenths) moves the board up or down by that much per ring.

Positions come from the KiCad board (connector pads), so the holes follow the layout. Heights do
not: KiCad has no 3D data here, so they are the constants below, from the part drawings where a
drawing was read and marked MEASURE where not. Cut the walls in cardboard first and check them
against the soldered board.

Box coordinates (mm): X to the right, Y from the back wall's inner face toward the front, Z up from
the base's top face. Board coordinates map as X = x - BOX_X0, Y = y - BOX_Y0 (KiCad y points to
the front edge).

Sources:
- Kycon K61X-E15S-NJ drawing (VGA): flange 30.81 x 12.55 mm, bottom level with the board; D-shell
  16.33 x 7.90 mm; jackscrews 24.99 mm apart, hex standing 5.8 mm proud of the flange.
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
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
PCB = HERE.parent / "kicad" / "adc_bridge.kicad_pcb"
SVG_OUT = HERE.parent / "out" / "case_cut.svg"
PNG_OUT = HERE.parent.parent / "docs" / "img" / "case.png"

# --- Material and fit -------------------------------------------------------------------------
T = 2.0  # wood thickness. 2 mm keeps the VGA and ADC plugs engaging through the front/back walls
KERF = 0.15  # width of the laser cut; joints are drawn this much tighter. Test on scrap.
LID_SLOP = 0.15  # extra room in the lid slots so the lid lifts off
FINGERS = 5  # segments along each vertical corner (odd)
TAB = 10.0  # length of the wall tabs into base and lid
LIP = 3.0  # base and lid stick out this far past the walls, so their slots are closed

# --- Box (inner) ------------------------------------------------------------------------------
BAY = 24.0  # space left of the board for the USB-C breakout (back) and the DIN jack (left wall)
BOX_X0 = 100.0 - BAY  # board x of the left wall's inner face
BOX_Y0 = 99.0  # board y of the back wall's inner face: the VGA flange (~1 mm) sits past the edge
W = 189.0 + 1.0 - BOX_X0  # 1 mm clearance on the right
D = 165.0 - BOX_Y0  # ADC receptacle face = board front edge = front wall's inner face
H = 30.0  # inside height: 6 mm spacers + 1.6 mm board + ~21 mm for Q1 (TO-220) and C1 (10x16)

# --- Heights (Z above the base's top face) ----------------------------------------------------
BOARD_RINGS = 3  # wooden spacer rings under each board corner (M3 screw + nut through the stack)
USBC_RINGS = 2  # under each of the USB-C breakout's two holes (M2)
SPARE_RINGS = 2  # extra of each size, for the ones that fly off the bed
RING_OD = {"M3": 7.0, "M2": 5.5}  # outer diameters: clear of R11 and the walls
STANDOFF = BOARD_RINGS * T  # base to board
PCB_T = 1.6
BOARD_TOP = STANDOFF + PCB_T
VGA_FLANGE = (30.81, 12.55)  # Kycon drawing; flange bottom on the board
VGA_Z = BOARD_TOP + VGA_FLANGE[1] / 2
PICO_USB_Z = BOARD_TOP + 2.54 + 1.0 + 1.5  # header spacer + Pico board + half the receptacle
ADC_SIZE = (40.0, 13.0)  # MEASURE: placeholder opening around the ADC receptacle's shell
ADC_Z = BOARD_TOP + 7.0  # MEASURE: shell centre above the board
USBC_STANDOFF = USBC_RINGS * T
USBC_Z = USBC_STANDOFF + PCB_T + 1.6
DIN_Y = 26.0  # DIN jack centre along the left wall, clear of the USB-C breakout
DIN_Z = H / 2
DIN_HOLE = 12.4  # front boss is ~11.9 mm on the drawing (scaled, not dimensioned): test-fit
DIN_SCREW_PITCH = 19.0
USB_SLOT = (14.0, 8.5)  # plug overmould clearance, so the plug reaches through the wall
M3_HOLE = 3.4
M2_HOLE = 2.4
M25_HOLE = 2.8

# --- KiCad board ------------------------------------------------------------------------------


def parse_sexpr(text):
  tokens = re.findall(r'\(|\)|"(?:[^"\\]|\\.)*"|[^\s()]+', text)
  stack = [[]]
  for tok in tokens:
    if tok == "(":
      stack.append([])
    elif tok == ")":
      node = stack.pop()
      stack[-1].append(node)
    else:
      stack[-1].append(tok[1:-1] if tok.startswith('"') else tok)
  return stack[0][0]


def child(node, key):
  return next((c for c in node if isinstance(c, list) and c and c[0] == key), None)


def footprints():
  """Reference -> list of (pad name, x, y) in board coordinates."""
  board = parse_sexpr(PCB.read_text())
  out = {}
  for fp in board:
    if not (isinstance(fp, list) and fp and fp[0] == "footprint"):
      continue
    at = child(fp, "at")
    fx, fy = float(at[1]), float(at[2])
    rot = math.radians(float(at[3])) if len(at) > 3 else 0.0
    ref = next(c[2] for c in fp if isinstance(c, list) and c[:2] == ["property", "Reference"])
    pads = []
    for p in fp:
      if isinstance(p, list) and p and p[0] == "pad":
        pa = child(p, "at")
        x, y = float(pa[1]), float(pa[2])
        # KiCad: pad offsets are in the footprint's frame; rotation is counter-clockwise on screen
        pads.append(
          (
            p[1],
            fx + x * math.cos(rot) + y * math.sin(rot),
            fy - x * math.sin(rot) + y * math.cos(rot),
          )
        )
    out[ref] = pads
  return out


def centre(pads, names=None):
  sel = [p for p in pads if names is None or p[0] in names]
  return (sum(p[1] for p in sel) / len(sel), sum(p[2] for p in sel) / len(sel))


def box_xy(pt):
  return (pt[0] - BOX_X0, pt[1] - BOX_Y0)


# --- 2D geometry ------------------------------------------------------------------------------


def circle(cx, cy, d, n=48):
  r = d / 2
  return [
    (cx + r * math.cos(2 * math.pi * i / n), cy + r * math.sin(2 * math.pi * i / n))
    for i in range(n)
  ]


def fillet(pts, r, n=8):
  """Round the corners of a convex polygon (counter-clockwise) with radius r."""
  out = []
  k = len(pts)
  for i in range(k):
    p0, p1, p2 = pts[i - 1], pts[i], pts[(i + 1) % k]
    a = (p0[0] - p1[0], p0[1] - p1[1])
    b = (p2[0] - p1[0], p2[1] - p1[1])
    la, lb = math.hypot(*a), math.hypot(*b)
    a, b = (a[0] / la, a[1] / la), (b[0] / lb, b[1] / lb)
    half = math.acos(max(-1.0, min(1.0, a[0] * b[0] + a[1] * b[1]))) / 2
    dist = r / math.tan(half)
    bis = (a[0] + b[0], a[1] + b[1])
    lbis = math.hypot(*bis)
    c = (p1[0] + bis[0] / lbis * r / math.sin(half), p1[1] + bis[1] / lbis * r / math.sin(half))
    s = (p1[0] + a[0] * dist, p1[1] + a[1] * dist)
    e = (p1[0] + b[0] * dist, p1[1] + b[1] * dist)
    a0 = math.atan2(s[1] - c[1], s[0] - c[0])
    a1 = math.atan2(e[1] - c[1], e[0] - c[0])
    sweep = (a1 - a0 + math.pi) % (2 * math.pi) - math.pi
    for j in range(n + 1):
      t = a0 + sweep * j / n
      out.append((c[0] + r * math.cos(t), c[1] + r * math.sin(t)))
  return out


def rrect(cx, cy, w, h, r):
  return fillet(
    [
      (cx - w / 2, cy - h / 2),
      (cx + w / 2, cy - h / 2),
      (cx + w / 2, cy + h / 2),
      (cx - w / 2, cy + h / 2),
    ],
    r,
  )


def rect(x0, y0, x1, y1):
  return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def dshape(cx, cy, top, h, r):
  """D-sub style trapezoid, wide side up, 10 degree sides."""
  bot = top - 2 * h * math.tan(math.radians(10))
  return fillet(
    [
      (cx - bot / 2, cy - h / 2),
      (cx + bot / 2, cy - h / 2),
      (cx + top / 2, cy + h / 2),
      (cx - top / 2, cy + h / 2),
    ],
    r,
  )


# --- Panels -----------------------------------------------------------------------------------


class Panel:
  """A flat part. 2D (u, v) with v up, seen from outside the box. o + u*eu + v*ev is the outer
  face; the part extends by `inward` from there."""

  def __init__(self, name, outline, o, eu, ev, inward):
    self.name, self.outline = name, outline
    self.o, self.eu, self.ev, self.inward = o, eu, ev, inward
    self.holes, self.text = [], []

  def to3d(self, u, v):
    return tuple(self.o[i] + u * self.eu[i] + v * self.ev[i] for i in range(3))

  def from3d(self, p):
    d = [p[i] - self.o[i] for i in range(3)]
    return (sum(d[i] * self.eu[i] for i in range(3)), sum(d[i] * self.ev[i] for i in range(3)))


def edge(start, end, out, features):
  """Points along a straight edge from start to end (end excluded). Each (a, b) in `features`,
  in mm from start, steps out by `out` to the right of travel: outward on a counter-clockwise
  outline."""
  (x0, y0), (x1, y1) = start, end
  length = math.hypot(x1 - x0, y1 - y0)
  tx, ty = (x1 - x0) / length, (y1 - y0) / length
  nx, ny = ty, -tx  # right of travel = outward for a counter-clockwise outline

  def at(s, o):
    return (x0 + tx * s + nx * o, y0 + ty * s + ny * o)

  pts = [start]
  for a, b in sorted(features):
    pts += [at(a, 0), at(a, out), at(b, out), at(b, 0)]
  return [q for i, q in enumerate(pts) if i == 0 or q != pts[i - 1]]


def finger_spans(length, odd):
  seg = length / FINGERS
  spans = []
  for i in range(FINGERS):
    if (i % 2 == 1) == odd:
      a, b = i * seg - KERF / 2, (i + 1) * seg + KERF / 2
      spans.append((max(a, 0.0), min(b, length)))
  return spans


def tab_spans(length):
  return [(c - (TAB + KERF) / 2, c + (TAB + KERF) / 2) for c in (length * 0.25, length * 0.75)]


def wall(name, length, odd, o, eu, ev, inward):
  bottom = edge((0, 0), (length, 0), T, tab_spans(length))
  right = edge((length, 0), (length, H), T, finger_spans(H, odd))
  top = edge((length, H), (0, H), T, [(length - b, length - a) for a, b in tab_spans(length)])
  left = edge((0, H), (0, 0), T, [(H - b, H - a) for a, b in finger_spans(H, odd)])
  return Panel(name, bottom + right + top + left, o, eu, ev, inward)


def build():
  fps = footprints()
  vga = box_xy(centre(fps["J2"], {"SH"}))
  pico_x = box_xy(centre(fps["A1"], {str(n) for n in range(1, 41)}))[0]
  adc = box_xy(centre(fps["J4"], {"S"}))
  led_act = box_xy(centre(fps["D4"]))
  led_status = box_xy(centre(fps["D5"]))
  wake = box_xy(centre(fps["SW1"]))
  holes = [box_xy((p[1], p[2])) for ref in ("H1", "H2", "H3", "H4") for p in fps[ref]]
  usbc_x = BAY / 2

  # walls (front/back: fingers at the odd corner segments; sides at the even ones)
  front = wall("front", W, True, (0, D + T, 0), (1, 0, 0), (0, 0, 1), (0, -T, 0))
  back = wall("back", W, True, (W, -T, 0), (-1, 0, 0), (0, 0, 1), (0, T, 0))
  left = wall("left", D, False, (-T, 0, 0), (0, 1, 0), (0, 0, 1), (T, 0, 0))
  right = wall("right", D, False, (W + T, D, 0), (0, -1, 0), (0, 0, 1), (-T, 0, 0))
  e = T + LIP
  plate = rect(-e, -e, W + e, D + e)
  lid = Panel("lid", plate, (0, D, H + T), (1, 0, 0), (0, -1, 0), (0, 0, -T))
  base = Panel("base", plate, (0, D, 0), (1, 0, 0), (0, -1, 0), (0, 0, -T))

  # back wall: u = W - X
  u = W - vga[0]
  back.holes.append(dshape(u, VGA_Z, 16.33 + 2.6, 7.90 + 2.6, 1.5))
  for s in (-24.99 / 2, 24.99 / 2):
    back.holes.append(circle(u + s, VGA_Z, 6.0))
  back.text.append((u, VGA_Z + 8.5, "VGA IN", 3.2))
  back.holes.append(rrect(W - pico_x, PICO_USB_Z, *USB_SLOT, 2.5))
  back.text.append((W - pico_x, PICO_USB_Z + 6.5, "FIRMWARE", 2.6))
  back.holes.append(rrect(W - usbc_x, USBC_Z, *USB_SLOT, 2.5))
  back.text.append((W - usbc_x, USBC_Z + 6.5, "USB", 3.2))

  # left wall: u = Y
  left.holes.append(circle(DIN_Y, DIN_Z, DIN_HOLE))
  for s in (-DIN_SCREW_PITCH / 2, DIN_SCREW_PITCH / 2):
    left.holes.append(circle(DIN_Y, DIN_Z + s, M25_HOLE, 24))
  left.text.append((DIN_Y + 15, DIN_Z - 1.2, "24 V", 3.2))

  # front wall: u = X
  front.holes.append(rrect(adc[0], ADC_Z, *ADC_SIZE, 2.0))
  front.text.append((adc[0], ADC_Z + ADC_SIZE[1] / 2 + 3, "ADC", 3.2))

  # lid and base: u = X, v = D - Y
  for x, y, label in ((led_act[0], led_act[1], "ACTIVE"), (led_status[0], led_status[1], "STATUS")):
    lid.holes.append(circle(x, D - y, 4.0, 32))
    lid.text.append((x + 4, D - y - 1.0, label, 2.6, "start"))
  lid.holes.append(circle(wake[0], D - wake[1], 3.5, 32))
  lid.text.append((wake[0], D - wake[1] - 5.5, "WAKE", 2.6))
  lid.text.append((W / 2, D - 12, "ADC BRIDGE", 6.0))
  for x, y in holes:
    base.holes.append(circle(x, D - y, M3_HOLE, 32))
  for dx in (-15.24 / 2, 15.24 / 2):
    base.holes.append(circle(usbc_x + dx, D - 2.54, M2_HOLE, 24))
  base.text.append((W / 2, D - 6, "BACK  (this face up, inside)", 3.0))

  # slots in base and lid under each wall's tabs
  # drawn KERF smaller than the tab, so the cut comes out the tab's size (plus LID_SLOP in the lid)
  for w in (front, back, left, right):
    length = W if w.name in ("front", "back") else D
    along_x = abs(w.eu[0]) > 0.5
    for c in (length * 0.25, length * 0.75):
      p = w.to3d(c, 0)
      mid = (p[0] + w.inward[0] / 2, p[1] + w.inward[1] / 2)
      for pl, slop in ((base, 0.0), (lid, LID_SLOP)):
        u, v = pl.from3d((mid[0], mid[1], pl.o[2]))
        a, b = TAB - KERF + 2 * slop, T - KERF + 2 * slop
        sx, sy = (a, b) if along_x else (b, a)
        pl.holes.append(rect(u - sx / 2, v - sy / 2, u + sx / 2, v + sy / 2))

  parts = layout_parts(fps, vga, adc, pico_x, holes, usbc_x)
  return [lid, base, front, back, left, right], parts


# --- Cut sheet --------------------------------------------------------------------------------


def write_svg(panels):
  gap = 4.0
  rows = [("lid", "base"), ("front", "back"), ("left", "right")]
  by = {p.name: p for p in panels}
  placed, y, sheet_w = [], gap, 0.0
  for row in rows:
    x, row_h = gap, 0.0
    for name in row:
      p = by[name]
      us = [q[0] for q in p.outline]
      vs = [q[1] for q in p.outline]
      placed.append((p, x - min(us), y + max(vs)))  # svg x = ox + u, svg y = oy - v
      x += max(us) - min(us) + gap
      row_h = max(row_h, max(vs) - min(vs))
    sheet_w = max(sheet_w, x)
    y += row_h + gap
  sheet_h = y

  # spacer rings in the free space right of the last row, in columns
  rings = [("M3", M3_HOLE)] * (4 * BOARD_RINGS + SPARE_RINGS)
  rings += [("M2", M2_HOLE)] * (2 * USBC_RINGS + SPARE_RINGS)
  pitch = max(RING_OD.values()) + 2.0
  top = y - row_h - gap
  per_col = int(row_h // pitch)
  ring_polys = []
  for i, (size, hole) in enumerate(rings):
    cx = x + pitch / 2 + (i // per_col) * pitch
    cy = top + pitch / 2 + (i % per_col) * pitch
    ring_polys.append(circle(cx, -cy, RING_OD[size] + KERF, 32))
    ring_polys.append(circle(cx, -cy, hole - KERF, 24))
  sheet_w = max(sheet_w, x + (len(rings) // per_col + 1) * pitch + gap)

  def path(poly, ox, oy):
    return "M " + " L ".join(f"{ox + u:.3f},{oy - v:.3f}" for u, v in poly) + " Z"

  out = [
    '<?xml version="1.0" encoding="UTF-8"?>',
    (
      f'<svg xmlns="http://www.w3.org/2000/svg" width="{sheet_w:.1f}mm" '
      f'height="{sheet_h:.1f}mm" viewBox="0 0 {sheet_w:.3f} {sheet_h:.3f}">'
    ),
    (
      f"<!-- ADC bridge case, {T} mm wood, kerf {KERF} mm. Red = cut, black = engrave. "
      "Generated by hardware/case/case.py -->"
    ),
  ]
  for p, ox, oy in placed:
    out.append(f'<g id="{p.name}">')
    for poly in [p.outline] + p.holes:
      out.append(
        f'<path d="{path(poly, ox, oy)}" fill="none" stroke="#ff0000" stroke-width="0.1"/>'
      )
    for item in p.text:
      u, v, s, size = item[:4]
      anchor = item[4] if len(item) > 4 else "middle"
      out.append(
        f'<text x="{ox + u:.2f}" y="{oy - v:.2f}" font-family="DejaVu Sans, sans-serif" '
        f'font-size="{size}" font-weight="bold" text-anchor="{anchor}" fill="#000000">{s}</text>'
      )
    out.append("</g>")
  out.append('<g id="spacer-rings">')
  for poly in ring_polys:
    out.append(f'<path d="{path(poly, 0, 0)}" fill="none" stroke="#ff0000" stroke-width="0.1"/>')
  out.append("</g>")
  out.append("</svg>")
  SVG_OUT.write_text("\n".join(out) + "\n")
  return sheet_w, sheet_h


# --- Render -----------------------------------------------------------------------------------


def box3(x0, y0, z0, x1, y1, z1, colour):
  return ("box", (x0, y0, z0, x1, y1, z1), colour)


def layout_parts(fps, vga, adc, pico_x, holes, usbc_x):
  """Rough blocks for the open view: board, connectors and the tall parts."""
  green, metal, black, pico_green = "#2f7d4f", "#b8bcc4", "#2a2a2a", "#1f9a5a"
  parts = [box3(BAY, 1.0, STANDOFF, BAY + 89.0, D, BOARD_TOP, green)]
  ring = "#d2b07c"
  for x, y in holes:
    for k in range(BOARD_RINGS):
      parts.append(("cyl", (x, y, k * T, (k + 1) * T, RING_OD["M3"] / 2, M3_HOLE / 2), ring))
  for dx in (-15.24 / 2, 15.24 / 2):
    for k in range(USBC_RINGS):
      parts.append(
        ("cyl", (usbc_x + dx, 2.54, k * T, (k + 1) * T, RING_OD["M2"] / 2, M2_HOLE / 2), ring)
      )
  fw, fh = VGA_FLANGE
  parts.append(box3(vga[0] - fw / 2, 0, BOARD_TOP, vga[0] + fw / 2, 1.0, BOARD_TOP + fh, metal))
  parts.append(box3(vga[0] - 12, 1.0, BOARD_TOP, vga[0] + 12, 9.9, BOARD_TOP + 11, black))
  parts.append(box3(adc[0] - 21, D - 11.5, BOARD_TOP, adc[0] + 21, D, BOARD_TOP + 13, black))
  parts.append(
    box3(pico_x - 10.5, 1.3, BOARD_TOP + 2.54, pico_x + 10.5, 52.3, BOARD_TOP + 3.54, pico_green)
  )
  parts.append(box3(pico_x - 4, 0.3, BOARD_TOP + 3.54, pico_x + 4, 5.6, BOARD_TOP + 6.2, metal))
  parts.append(
    box3(usbc_x - 10.16, 0, USBC_STANDOFF, usbc_x + 10.16, 13.97, USBC_STANDOFF + PCB_T, "#1d2f6f")
  )
  parts.append(
    box3(
      usbc_x - 4.5, 0, USBC_STANDOFF + PCB_T, usbc_x + 4.5, 7.3, USBC_STANDOFF + PCB_T + 3.2, metal
    )
  )
  parts.append(box3(0, DIN_Y - 7.35, DIN_Z - 12.85, 10.15, DIN_Y + 7.35, DIN_Z + 12.85, black))
  for ref, (w, d, h), colour in (
    ("C1", (10, 10, 17.5), "#20304a"),
    ("Q1", (10.2, 4.6, 19.0), black),
    ("U1", (11.6, 8.5, 10.2), black),
    ("J1", (10.2, 9.8, 12.5), "#2e8b3d"),
    ("F1", (11.0, 6.0, 9.0), "#d8d0b0"),
  ):
    x, y = box_xy(centre(fps[ref]))
    parts.append(box3(x - w / 2, y - d / 2, BOARD_TOP, x + w / 2, y + d / 2, BOARD_TOP + h, colour))
  return parts


def angles(n):
  return [2 * math.pi * i / n for i in range(n)]


def faces_of(panels, parts, colours):
  """Planar faces: (polygon list in 3D, holes list in 3D, colour)."""
  faces = []
  for p in panels:
    col = colours[p.name]

    def lift(poly, off, p=p):
      return [tuple(c + p.inward[i] * off for i, c in enumerate(p.to3d(u, v))) for u, v in poly]

    for off in (0.0, 1.0):
      faces.append((lift(p.outline, off), [lift(h, off) for h in p.holes], col))
    for poly in [p.outline] + p.holes:
      for i in range(len(poly)):
        a, b = p.to3d(*poly[i - 1]), p.to3d(*poly[i])
        a2 = tuple(a[k] + p.inward[k] for k in range(3))
        b2 = tuple(b[k] + p.inward[k] for k in range(3))
        faces.append(([a, b, b2, a2], [], col))
  for kind, dims, col in parts:
    if kind == "cyl":
      cx, cy, z0, z1, r, hole_r = dims
      ring = [(cx + r * math.cos(a), cy + r * math.sin(a)) for a in angles(24)]
      hole = [(cx + hole_r * math.cos(a), cy + hole_r * math.sin(a)) for a in angles(24)]
      for z in (z0, z1):
        faces.append(([(x, y, z) for x, y in ring], [[(x, y, z) for x, y in hole]], col))
      for loop in (ring, hole):
        for i in range(len(loop)):
          (ax, ay), (bx, by) = loop[i - 1], loop[i]
          faces.append(([(ax, ay, z0), (bx, by, z0), (bx, by, z1), (ax, ay, z1)], [], col))
      continue
    x0, y0, z0, x1, y1, z1 = dims
    c = [(x, y, z) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)]
    for idx in ((0, 1, 3, 2), (4, 5, 7, 6), (0, 1, 5, 4), (2, 3, 7, 6), (0, 2, 6, 4), (1, 3, 7, 5)):
      faces.append(([c[i] for i in idx], [], col))
  return faces


def render(faces, view, px=900, ss=2):
  import numpy as np
  from matplotlib.colors import to_rgb
  from matplotlib.path import Path as MPath

  d = np.array(view, float)
  d /= np.linalg.norm(d)  # direction the camera looks along
  right = np.cross(d, [0, 0, 1.0])
  right /= np.linalg.norm(right)
  up = np.cross(right, d)
  light = -np.array([0.35, 0.55, -0.9]) / np.linalg.norm([0.35, 0.55, -0.9])

  allp = np.array([q for f in faces for q in f[0]])
  sx, sy = allp @ right, allp @ up
  pad = 6.0
  x0, x1, y0, y1 = sx.min() - pad, sx.max() + pad, sy.min() - pad, sy.max() + pad
  scale = px * ss / (x1 - x0)
  w, h = int((x1 - x0) * scale), int((y1 - y0) * scale)
  depth = np.full((h, w), np.inf)
  img = np.ones((h, w, 3))
  fid = np.full((h, w), -1)
  gx, gy = np.meshgrid(np.arange(w) + 0.5, np.arange(h) + 0.5)
  bg = np.array(to_rgb("#f4f1ea"))
  img[:] = bg

  def scr(pts):
    pts = np.asarray(pts, float)
    return np.stack([(pts @ right - x0) * scale, (y1 - pts @ up) * scale], 1)

  for n_face, (poly, holes, col) in enumerate(faces):
    p = np.asarray(poly, float)
    normal = np.cross(p[1] - p[0], p[2] - p[0])
    if np.linalg.norm(normal) < 1e-9:
      continue
    normal /= np.linalg.norm(normal)
    if abs(normal @ d) < 1e-3:
      continue
    s = scr(p)
    bx0, by0 = max(int(s[:, 0].min()), 0), max(int(s[:, 1].min()), 0)
    bx1, by1 = min(int(s[:, 0].max()) + 2, w), min(int(s[:, 1].max()) + 2, h)
    if bx0 >= bx1 or by0 >= by1:
      continue
    pts = np.stack([gx[by0:by1, bx0:bx1].ravel(), gy[by0:by1, bx0:bx1].ravel()], 1)
    inside = MPath(s).contains_points(pts)
    for hole in holes:
      inside &= ~MPath(scr(hole)).contains_points(pts)
    if not inside.any():
      continue
    # depth along d of the plane point under each pixel
    wx = pts[:, 0] / scale + x0
    wy = y1 - pts[:, 1] / scale
    base_pt = wx[:, None] * right + wy[:, None] * up
    t = ((p[0] - base_pt) @ normal) / (d @ normal)
    sub_d = depth[by0:by1, bx0:bx1].ravel()
    win = inside & (t < sub_d - 1e-6)
    if not win.any():
      continue
    sub_d[win] = t[win]
    depth[by0:by1, bx0:bx1] = sub_d.reshape(by1 - by0, bx1 - bx0)
    shade = 0.55 + 0.45 * abs(normal @ light)
    colour = np.array(to_rgb(col)) * shade
    sub_i = img[by0:by1, bx0:bx1].reshape(-1, 3)
    sub_i[win] = colour
    img[by0:by1, bx0:bx1] = sub_i.reshape(by1 - by0, bx1 - bx0, 3)
    sub_f = fid[by0:by1, bx0:bx1].ravel()
    sub_f[win] = n_face
    fid[by0:by1, bx0:bx1] = sub_f.reshape(by1 - by0, bx1 - bx0)

  # outlines where the face changes
  edge_mask = np.zeros((h, w), bool)
  edge_mask[:, 1:] |= fid[:, 1:] != fid[:, :-1]
  edge_mask[1:, :] |= fid[1:, :] != fid[:-1, :]
  img[edge_mask] = img[edge_mask] * 0.35
  # average each ss x ss block (supersampling)
  img = img[: h - h % ss, : w - w % ss]
  return img.reshape(h // ss, ss, w // ss, ss, 3).mean((1, 3))


def write_png(panels, parts):
  import matplotlib

  matplotlib.use("Agg")
  import matplotlib.pyplot as plt

  wood = {
    "lid": "#d9b98a",
    "base": "#c9a676",
    "front": "#d4b07f",
    "back": "#d4b07f",
    "left": "#cfa978",
    "right": "#cfa978",
  }
  closed = faces_of(panels, [], wood)
  walls = [p for p in panels if p.name != "lid"]
  opened = faces_of(walls, parts, wood)
  far = [p for p in panels if p.name in ("base", "back", "left")]  # near walls would hide rings
  spacers = faces_of(far, [q for q in parts if q[0] == "cyl"], wood)
  views = [
    ("Closed, from the back left", closed, (1, 1, -0.82)),
    ("Closed, from the front right", closed, (-1, -1, -0.82)),
    ("Lid off, from the front right", opened, (-1, -1, -1.25)),
    ("Spacer ring stacks (board, front and right walls hidden)", spacers, (-1, -1, -1.25)),
  ]
  fig, axes = plt.subplots(2, 2, figsize=(12, 9), dpi=110)
  fig.patch.set_facecolor("#f4f1ea")
  for ax, (title, faces, view) in zip(axes.ravel(), views, strict=True):
    ax.imshow(render(faces, view), interpolation="lanczos")
    ax.set_title(title, fontsize=12)
    ax.axis("off")
  fig.suptitle(f"ADC bridge case: {outside()}", fontsize=14)
  fig.tight_layout()
  fig.savefig(PNG_OUT, facecolor=fig.get_facecolor())


def outside():
  e = 2 * (T + LIP)
  return f"{W + e:.0f} x {D + e:.0f} x {H + 2 * T:.0f} mm outside (W x D x H), {T:g} mm wood"


def main():
  panels, parts = build()
  sw, sh = write_svg(panels)
  write_png(panels, parts)
  print(outside())
  print(f"cut sheet {sw:.0f} x {sh:.0f} mm -> {SVG_OUT}")
  print(f"render -> {PNG_OUT}")


if __name__ == "__main__":
  main()
