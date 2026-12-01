"""First-pass placement for the ADC bridge board.

Run with KiCad's own Python (the pcbnew module is not on PyPI), with the PCB editor closed:
  python3 hardware/place.py

Draws the outline and mounting holes, puts the connectors on the board edges, places the
big parts at fixed spots, then places every other part as close as it can get to the pin it
serves without overlapping anything (courtyard to courtyard). Rerunning it starts over.
Coordinates are mm from the board's top-left corner; y grows toward the front edge.
"""
import os
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.join(HERE, "adc_bridge.kicad_pcb")
X0, Y0 = 100.0, 100.0         # board corner on the KiCad page
W, H = 90.0, 75.0              # board size
GAP = 0.1                      # extra space between courtyards
EDGE = 1.0                     # keep ordinary parts this far inside the outline
STEP = 0.25                    # search grid

board = pcbnew.LoadBoard(PCB)
mm, unmm = pcbnew.FromMM, pcbnew.ToMM


def fp(ref):
  f = board.FindFootprintByReference(ref)
  if f is None:
    raise KeyError(ref)
  return f


# Courtyard boxes relative to each footprint's origin, at orientation 0.
LOCAL = {}
for f in board.GetFootprints():
  f.SetOrientationDegrees(0)
  if f.IsFlipped():
    f.Flip(f.GetPosition(), False)
  o = f.GetPosition()
  f.BuildCourtyardCaches()
  cy = f.GetCourtyard(pcbnew.F_CrtYd)
  bb = cy.BBox() if cy.OutlineCount() else f.GetBoundingBox(False)
  LOCAL[f.GetReference()] = (unmm(bb.GetX() - o.x), unmm(bb.GetY() - o.y),
                             unmm(bb.GetRight() - o.x), unmm(bb.GetBottom() - o.y))


def rot_pt(x, y, deg):
  # KiCad orientation is counterclockwise on screen, with y pointing down
  for _ in range(int(deg) // 90 % 4):
    x, y = y, -x
  return x, y


def box(ref, x, y, deg):
  x1, y1, x2, y2 = LOCAL[ref]
  pts = [rot_pt(px, py, deg) for px, py in ((x1, y1), (x2, y1), (x1, y2), (x2, y2))]
  xs, ys = [p[0] for p in pts], [p[1] for p in pts]
  return (x + min(xs), y + min(ys), x + max(xs), y + max(ys))


placed = {}


def hits(b):
  for o in placed.values():
    if b[0] < o[2] + GAP and b[2] > o[0] - GAP and b[1] < o[3] + GAP and b[3] > o[1] - GAP:
      return True
  return False


def inside(b):
  return b[0] >= EDGE and b[1] >= EDGE and b[2] <= W - EDGE and b[3] <= H - EDGE


# Routing corridors kept clear for the fast signals: (x1, y1, x2, y2), parts allowed in it.
DP_CAPS = {"C14", "C15", "C16", "C17", "C18", "C19"}
CORRIDORS = [
  # DP lanes and AUX: DP pads (back edge) down to the RTD2166's top side; AC caps only
  ((41.5, 18.3, 49.5, 40.0), DP_CAPS),
  ((41.5, 40.0, 46.0, 47.4), DP_CAPS),
  # RGB and sync: RTD2166's bottom side down to the ADC coax pins
  ((36.0, 52.7, 50.0, 63.2), {"R37", "R38", "R39", "R40", "R41", "R42", "R13", "R43", "R44", "C21"}),
]


def blocked(ref, b):
  for c, ok in CORRIDORS:
    if ref not in ok and b[0] < c[2] and b[2] > c[0] and b[1] < c[3] and b[3] > c[1]:
      return True
  return False


def put(ref, x, y, deg=0):
  f = fp(ref)
  f.SetOrientationDegrees(deg)
  f.SetPosition(pcbnew.VECTOR2I(mm(X0 + x), mm(Y0 + y)))
  placed[ref] = box(ref, x, y, deg)


def pad_xy(ref, num):
  f = fp(ref)
  p = [p for p in f.Pads() if p.GetNumber() == str(num)][0].GetPosition()
  return unmm(p.x) - X0, unmm(p.y) - Y0


def near(ref, target, rots=(0, 90)):
  """Put ref at the free spot closest to target (a point or (ref, pad))."""
  tx, ty = pad_xy(*target) if isinstance(target[0], str) else target
  best = None
  for ring in range(0, 200):
    r = ring * STEP
    cands = []
    n = max(1, ring * 2)
    for i in range(-ring, ring + 1):
      for dx, dy in ((i, -ring), (i, ring), (-ring, i), (ring, i)):
        cands.append((tx + dx * STEP, ty + dy * STEP))
    for x, y in cands:
      for deg in rots:
        # the box centre, not the origin, goes toward the target
        bx = box(ref, 0, 0, deg)
        cx, cy = x - (bx[0] + bx[2]) / 2, y - (bx[1] + bx[3]) / 2
        b = box(ref, cx, cy, deg)
        if inside(b) and not hits(b) and not blocked(ref, b):
          d = (x - tx) ** 2 + (y - ty) ** 2
          if best is None or d < best[0]:
            best = (d, cx, cy, deg)
    if best and r > (best[0] ** 0.5) + STEP:
      break
  if best is None:
    raise RuntimeError(f"no room for {ref}")
  put(ref, best[1], best[2], best[3])


def on_edge(ref, edge_y_local, deg, x, edge):
  """Place a connector so its footprint's board-edge line sits on the outline."""
  ex, ey = rot_pt(0, edge_y_local, deg)
  y = (H if edge == "front" else 0) - ey
  put(ref, x, y, deg)


# ---------------------------------------------------------------- outline, holes
for d in list(board.GetDrawings()):
  if d.GetLayer() == pcbnew.Edge_Cuts:
    board.Remove(d)
outline = pcbnew.PCB_SHAPE(board)
outline.SetShape(pcbnew.SHAPE_T_RECT)
outline.SetStart(pcbnew.VECTOR2I(mm(X0), mm(Y0)))
outline.SetEnd(pcbnew.VECTOR2I(mm(X0 + W), mm(Y0 + H)))
outline.SetLayer(pcbnew.Edge_Cuts)
outline.SetWidth(mm(0.1))
board.Add(outline)

for f in list(board.GetFootprints()):
  if f.GetReference().startswith("H") and f.IsBoardOnly():
    board.Remove(f)
HOLES = {"H1": (4.0, 4.0), "H2": (W - 4.0, 4.0), "H3": (3.8, H - 3.8), "H4": (W - 4.0, H - 4.0)}
for ref, (x, y) in HOLES.items():
  h = pcbnew.FootprintLoad("/usr/share/kicad/footprints/MountingHole.pretty", "MountingHole_3.2mm_M3")
  h.SetReference(ref)
  h.SetValue("M3")
  h.SetBoardOnly(True)            # not in the netlist; keeps an update from deleting it
  h.SetExcludedFromBOM(True)
  h.SetExcludedFromPosFiles(True)
  board.Add(h)
  o = h.GetPosition()
  h.BuildCourtyardCaches()
  bb = h.GetCourtyard(pcbnew.F_CrtYd).BBox()
  LOCAL[ref] = (unmm(bb.GetX() - o.x), unmm(bb.GetY() - o.y), unmm(bb.GetRight() - o.x), unmm(bb.GetBottom() - o.y))
  put(ref, x, y)

# Test points are bare pads: nothing to buy or place. (A netlist update clears these flags.)
for f in board.GetFootprints():
  if f.GetReference().startswith("TP"):
    f.SetExcludedFromBOM(True)
    f.SetExcludedFromPosFiles(True)

# ---------------------------------------------------------------- connectors
# Signal flow is back to front: the three inputs on the back edge (y = 0), the ADC output on
# the front edge (y = H). Left to right on the back: 24 V, USB-C, DisplayPort.
put("J1", 17.0, 5.14, 180)                  # wire entries face the back edge (checked in 3D)
on_edge("J4", 3.67, 180, 27.0, "back")      # USB-C: display USB passthrough
on_edge("J3", 9.1, 180, 46.0, "back")       # DP; pads 12/10/9/7 at x 46/45/44.5/43.5
on_edge("J2", 9.78, 0, 17.5, "front")       # ADC: pin 1 at x 17.5, RGB coax pins at x 37.8-40.4

# ---------------------------------------------------------------- fixed big parts
# 24 V path runs down the left side: J1 -> F1 -> Q1 -> Q2 -> R10 -> ADC pins 1/2.
put("F1", 13.0, 16.0, 90)
put("Q1", 12.0, 27.0, 90)       # tab (drain, VIN_F) up, source pin down
put("Q2", 12.0, 42.0, 270)      # source pin (VIN) up, tab (drain, VMON_SW) down
put("R10", 12.0, 52.0, 270)     # VMON_SW up, VMON down toward the ADC
put("U1", 24.0, 19.0)           # TSR 1-2450 (+5V)
put("U2", 24.0, 30.0)           # TSR 1-2433 (+3V3)
put("C1", 27.0, 42.0)           # 220u bulk on VIN
put("U10", 68.0, 36.0)          # RP2040, right of the video path
put("U5", 44.0, 50.0, 270)      # RTD2166: DP lanes on top (toward J3), RGB on the bottom (toward J2)

# RTD2166 bottom side (pins 17-24 at y 51.95, x 42.6-45.4, 0.4 mm apart): V sync, H sync,
# DAC supply, B, G, R, GND from left to right. B, G and R run down in columns 2 mm apart:
# the 75 ohm termination lies across the top of its column (source pad in the column,
# ground pad to the right), then the 0 ohm series link stands below it, source pad up.
# Both syncs leave to the left of the columns, so nothing crosses on the way to the coax.
for ref, x in (("R41", 44.4), ("R39", 46.4), ("R37", 48.4)):        # B, G, R terminations
  put(ref, x + 0.51, 53.9)
for ref, x in (("R42", 44.4), ("R40", 46.4), ("R38", 48.4)):        # B, G, R series links
  put(ref, x, 55.5, 270)
put("R43", 43.0, 55.0, 270)     # H sync 33 ohm (pin 19), chip-side pad up
put("R44", 41.0, 55.0, 270)     # V sync 33 ohm (pin 18)
put("R13", 40.0, 58.5)          # AGND_RGB star link, between the DAC and the coax return

# DP AC coupling caps in one row just below the DP connector, each in line with its pin
# (pin 1, the connector side, toward the jack).
for ref, x in (("C17", 43.0), ("C16", 44.0), ("C15", 45.2), ("C14", 46.2), ("C18", 47.4), ("C19", 48.4)):
  put(ref, x, 19.0, 270)

# ---------------------------------------------------------------- everything else
# (part, the pin it serves), in priority order: decoupling first, then by function.
NEAR = [
  # RTD2166 supply decoupling and straps
  ("C20", ("U5", 1)), ("C21", ("U5", 20)), ("C23", ("U5", 14)), ("C24", ("U5", 26)),
  ("C25", ("U5", 4)), ("C26", ("U5", 25)), ("C27", ("U5", 25)), ("C22", ("U5", 1)), ("FB1", ("U5", 1)),
  # RGB terminations and sync series resistors at the DAC
  ("R41", ("U5", 21)), ("R39", ("U5", 22)), ("R37", ("U5", 23)),
  ("R42", ("U5", 21)), ("R40", ("U5", 22)), ("R38", ("U5", 23)), ("R13", ("U5", 24)),
  ("R43", ("U5", 19)), ("R44", ("U5", 18)),
  ("R27", ("U5", 9)), ("R28", ("U5", 9)), ("R29", ("U5", 10)), ("R30", ("U5", 10)),
  ("R31", ("U5", 27)), ("R32", ("U5", 27)),
  ("R33", ("U5", 29)), ("R35", ("U5", 29)), ("R34", ("U5", 30)), ("R36", ("U5", 30)),
  ("R23", ("U5", 32)), ("R26", ("U5", 32)),
  # DP AC coupling caps and biasing at the connector
  ("C14", ("J3", 12)), ("C15", ("J3", 10)), ("C16", ("J3", 9)), ("C17", ("J3", 7)),
  ("C18", ("J3", 15)), ("C19", ("J3", 17)),
  ("R19", ("J3", 13)), ("R20", ("J3", 14)), ("R21", ("J3", 15)), ("R22", ("J3", 17)),
  ("Q4", ("J3", 18)), ("R24", ("J3", 18)), ("R25", ("J3", 18)),
  # sync buffer for the MCU
  ("U6", ("U5", 18)), ("C28", ("U5", 18)),
  # RP2040 decoupling, crystal, flash
  ("C32", ("U10", 1)), ("C33", ("U10", 10)), ("C34", ("U10", 22)), ("C35", ("U10", 33)),
  ("C36", ("U10", 42)), ("C37", ("U10", 49)), ("C38", ("U10", 44)), ("C40", ("U10", 23)),
  ("C41", ("U10", 50)), ("C42", ("U10", 45)), ("C39", ("U10", 44)),
  ("Y1", ("U10", 20)), ("R55", ("U10", 21)), ("C43", ("U10", 20)), ("C44", ("U10", 21)),
  ("U11", ("U10", 54)), ("C45", ("U10", 54)),
  ("R56", ("U10", 26)), ("C46", ("U10", 26)),
  # EDID EEPROM on bus A, between the RTD2166 and the MCU
  ("U7", ("U5", 15)), ("C29", ("U5", 15)), ("R45", ("U5", 16)), ("R46", ("U5", 15)), ("R47", ("U10", 8)),
  # display DDC (bus B), ESD and ADC sense lines, at the ADC
  ("U4", ("J2", 9)), ("U8", ("J2", 19)), ("C30", ("J2", 19)), ("R48", ("J2", 19)),
  ("R51", ("J2", 9)), ("R52", ("J2", 19)), ("R49", ("J2", 9)), ("R50", ("J2", 19)),
  ("R14", ("J2", 13)), ("R15", ("J2", 13)), ("D7", ("J2", 13)),
  ("R16", ("J2", 3)), ("R17", ("J2", 3)), ("C13", ("J2", 3)), ("D8", ("J2", 3)), ("R18", ("J2", 3)),
  # display USB passthrough (USB-C)
  ("U9", ("J4", "A6")), ("R57", ("J4", "A5")), ("R58", ("J4", "B5")), ("C31", ("J4", "A4")),
  ("R53", ("J4", "A4")), ("R54", ("J4", "A4")),
  # 24 V input protection and bulk
  ("D2", ("Q1", 3)), ("C2", ("Q1", 3)), ("C3", ("Q1", 3)), ("D1", ("Q1", 1)), ("R1", ("Q1", 1)),
  ("R2", ("Q1", 3)), ("R3", ("Q1", 3)), ("C4", ("Q1", 3)),
  # monitor switch gate drive, Miller cap, current sense, catch diode
  ("D4", ("Q2", 1)), ("R5", ("Q2", 1)), ("R6", ("Q2", 1)), ("R9", ("Q2", 1)), ("C9", ("Q2", 1)),
  ("Q3", ("Q2", 1)), ("R7", ("Q2", 1)), ("R8", ("Q2", 1)),
  ("U3", ("R10", 1)), ("C10", ("R10", 1)), ("R11", ("R10", 1)), ("R12", ("R10", 1)),
  ("C11", ("R10", 1)), ("D5", ("R10", 1)),
  ("D6", ("R10", 2)), ("C12", ("R10", 2)),
  # logic supplies
  ("C5", ("U1", 1)), ("C6", ("U1", 3)), ("C7", ("U2", 1)), ("C8", ("U2", 3)),
  ("R4", ("U2", 3)), ("D3", ("U2", 3)),
  # buttons, LEDs, PC power relay, headers, test points
  ("SW1", ("U10", 26)), ("SW2", ("U10", 18)),
  ("R59", ("U10", 16)), ("D9", ("U10", 16)), ("R60", ("U10", 17)), ("D10", ("U10", 17)),
  ("R61", ("U10", 15)), ("U12", ("U10", 15)), ("J5", ("U10", 15)),
  ("J6", ("U10", 2)), ("J7", ("U10", 24)), ("J8", ("U10", 28)),
  ("TP1", ("Q1", 3)), ("TP2", ("U1", 3)), ("TP3", ("U2", 3)), ("TP4", ("U10", 45)),
  ("TP5", ("U5", 25)), ("TP6", ("R10", 2)), ("TP7", ("J1", 2)),
]

for ref, target in NEAR:
  if ref not in placed:
    near(ref, target)

missing = [f.GetReference() for f in board.GetFootprints() if f.GetReference() not in placed]
if missing:
  raise SystemExit(f"not placed: {missing}")
pcbnew.SaveBoard(PCB, board)
print(f"placed {len(placed)} footprints on a {W:g} x {H:g} mm board")
