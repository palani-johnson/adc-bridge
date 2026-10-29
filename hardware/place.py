"""First-pass placement for the ADC bridge board.

Run with KiCad's own Python (the pcbnew module is not on PyPI), with the PCB editor closed:
  just place  (python3 hardware/place.py)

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
W, H = 89.0, 65.0              # board size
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
CORRIDORS = [
  # VGA pins (back edge) straight down to the ADC coax pins (front edge): R, G, B, syncs, DDC
  ((32.0, 8.0, 45.0, 53.2), set()),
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

# ---------------------------------------------------------------- connectors
# Signal flow is back to front: 24 V and VGA in on the back edge (y = 0), the ADC output alone
# on the front edge (y = H). The Pico stands on the right with its USB port at the back edge.
put("J1", 17.0, 5.14, 180)                  # wire entries face the back edge (checked in 3D)
on_edge("J2", 6.83, 180, 35.0, "back")      # VGA socket; board edge 6.83 mm from pin 1 (footprint notes)
on_edge("J4", 9.78, 0, 17.5, "front")       # ADC: pin 1 at x 17.5, RGB coax pins at x 37.8-40.4
put("A1", 60.7, 3.0)                        # Pico: USB end at the back edge for firmware updates

# ---------------------------------------------------------------- fixed parts
# 24 V path down the left side: J1 -> F1 -> Q1 -> ADC pins 1/2.
put("F1", 15.0, 17.0, 180)      # mini blade fuse holder; pin 1 (from J1) on the right
put("Q1", 6.5, 30.0, 90)        # IRF4905: tab toward the left edge, S/D/G pins in a column

# ---------------------------------------------------------------- everything else
# (part, the pin it serves), in priority order.
NEAR = [
  # left side: switch gate drive and soft start, 24 V bulk, catch diode at the display end
  ("R1", ("Q1", 1)), ("D1", ("Q1", 1)), ("R5", ("Q1", 1)), ("C2", ("Q1", 2)), ("R2", ("Q1", 1)),
  ("Q2", ("Q1", 1)), ("R3", ("Q1", 1)), ("R4", ("Q1", 1)),
  ("C1", ("F1", 2)), ("D2", ("J4", 1)),
  # display USB header and front-button sense next to their ADC pins
  ("J3", ("J4", 21)), ("R18", ("J4", 13)), ("R19", ("J4", 13)),
  # between the video corridor and the Pico: 5 V module into VSYS, DDC level shifters
  ("U1", ("A1", 3)), ("C3", ("A1", 3)), ("C4", ("A1", 3)), ("D3", ("A1", 3)),
  ("Q3", ("A1", 4)), ("Q4", ("A1", 5)), ("R14", ("A1", 4)), ("R16", ("A1", 5)),
  ("R15", ("A1", 6)), ("R17", ("A1", 7)),
  # right of the Pico: VIN, host 5 V and sync dividers (sync sense crosses under the Pico)
  ("R6", ("A1", 32)), ("R7", ("A1", 32)), ("R8", ("A1", 31)), ("R9", ("A1", 31)),
  ("R10", (85.5, 40.0)), ("R11", (85.5, 40.0)), ("R12", (85.5, 50.0)), ("R13", (85.5, 50.0)),
  # LEDs and the WAKE button along the front edge, right of the ADC
  ("R20", ("A1", 17)), ("D4", ("A1", 17)), ("R21", ("A1", 19)), ("D5", ("A1", 19)), ("SW1", ("A1", 20)),
]

for ref, target in NEAR:
  if ref not in placed:
    near(ref, target)

missing = [f.GetReference() for f in board.GetFootprints() if f.GetReference() not in placed]
if missing:
  raise SystemExit(f"not placed: {missing}")
pcbnew.SaveBoard(PCB, board)
print(f"placed {len(placed)} footprints on a {W:g} x {H:g} mm board")
