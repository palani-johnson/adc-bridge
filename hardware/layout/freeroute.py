"""Route the board with Freerouting, then pour GND on both layers.

Run with KiCad's own Python, with the PCB editor closed, after place.py:
  just hardware route  (python3 hardware/layout/freeroute.py)

Needs `freerouting` on PATH (tested with freerouting-bin 2.2.4 from the AUR; command-line options: https://github.com/freerouting/freerouting/blob/master/docs/command_line_arguments.md). The track widths and clearances come from the net classes in adc_bridge.kicad_pro.

Steps: remove old tracks, vias and zones; lay the FIXES tracks; export out/adc_bridge.dsn; run Freerouting without a window to make out/adc_bridge.ses; import it; add GND pours on both layers, and stitching vias where there is space; remove the stitching vias that the pour does not touch on both layers.
KiCad 10.0.7's Python bindings misbehave after items are removed from a board, so each removal step is its own process.
"""

import itertools
import math
import os
import subprocess
import sys
from pathlib import Path

import pcbnew

HARDWARE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PCB = os.path.join(HARDWARE, "kicad", "adc_bridge.kicad_pcb")
DSN = os.path.join(HARDWARE, "out", "adc_bridge.dsn")
SES = os.path.join(HARDWARE, "out", "adc_bridge.ses")
LOG = os.path.join(HARDWARE, "out", "freerouting.log")
X0, Y0, W, H = 100.0, 100.0, 89.0, 65.0  # must match place.py
VIA_D, VIA_DRILL = 0.8, 0.4
STITCH_STEP, STITCH_ROOM = 5.0, 1.0  # grid pitch, free space around a stitching via (mm)
MAX_PASSES = 100

# Links that Freerouting cannot make with the current placement. The script adds them as top-layer tracks after the import: (net, width mm, [(x, y), ...] in board mm). They are correct only for the positions from place.py. If the placement changes, delete them and let Freerouting try again.
FIXES = [
  # VGA pin 12 is in the row nearest to the board edge, and other tracks enclose it on the bottom layer. Go up into the strip between that row and the edge, along the strip, and down to the via of the net at (46.88, 10.18).
  ("/MON_SDA", 0.2, [(37.29, 3.03), (37.29, 1.4), (46.88, 1.4), (46.88, 10.18)]),
]
# The current path of the display (J1 -> fuse -> Q1 -> ADC pins 1/2, a maximum of 4.7 A) is routed at 1.5 mm (the Power24 class). Then a 2.5 mm pour goes over it (IPC-2221: 4.7 A, 10 C rise, 1 oz outer).
# The pour keeps the class clearance, so it is narrower where there is not sufficient space. Each entry is a net, the board region (mm) where its segments must be (None: anywhere), and a region where they must not be (None: no exclusion).
# The exclusions are the branches to C1 (bulk cap) and C2 (Miller cap), which carry little current. As with FIXES, they are correct only for the current routing.
WIDE = 2.5
HIGH_CURRENT = [
  ("/VIN_RAW", None, None),
  ("/VMON", None, (8.5, 20, 16, 28.1)),
  ("/VIN", (0, 0, 22, 26), (6.4, 19, 22, 20)),
]
LAYERS = (pcbnew.F_Cu, pcbnew.B_Cu)
mm, unmm = pcbnew.FromMM, pcbnew.ToMM


def clear():
  board = pcbnew.LoadBoard(PCB)
  for t in list(board.GetTracks()):
    board.Remove(t)
  for z in list(board.Zones()):
    board.Remove(z)
  pcbnew.SaveBoard(PCB, board)


def fixes():
  """Lay the FIXES tracks (locked) before export, so Freerouting keeps them and routes around."""
  board = pcbnew.LoadBoard(PCB)
  for name, w, pts in FIXES:
    net = board.FindNet(name)
    for (ax, ay), (bx, by) in itertools.pairwise(pts):
      t = pcbnew.PCB_TRACK(board)
      t.SetStart(pcbnew.VECTOR2I(mm(X0 + ax), mm(Y0 + ay)))
      t.SetEnd(pcbnew.VECTOR2I(mm(X0 + bx), mm(Y0 + by)))
      t.SetWidth(mm(w))
      t.SetLayer(pcbnew.F_Cu)
      t.SetNet(net)
      t.SetLocked(True)
      board.Add(t)
  pcbnew.SaveBoard(PCB, board)


def export_and_route():
  board = pcbnew.LoadBoard(PCB)
  if not pcbnew.ExportSpecctraDSN(board, DSN):
    raise SystemExit("DSN export failed")
  if os.path.exists(SES):
    os.remove(SES)
  with open(LOG, "w") as log:
    subprocess.run(
      [
        "freerouting",
        "-de",
        DSN,
        "-do",
        SES,
        "-mp",
        str(MAX_PASSES),
        "--gui.enabled=false",
        "--api_server.enabled=false",
      ],
      stdout=log,
      stderr=subprocess.STDOUT,
      check=True,
    )
  summary = [
    l.split("] ", 1)[-1].strip()
    for l in Path(LOG).read_text().splitlines()
    if "session completed" in l or "unrouted connection" in l
  ]
  print("\n".join(summary))


def seg_dist(p, a, b):
  ax, ay, bx, by, px, py = a.x, a.y, b.x, b.y, p.x, p.y
  dx, dy = bx - ax, by - ay
  L2 = dx * dx + dy * dy
  t = 0 if L2 == 0 else max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / L2))
  return math.hypot(px - ax - t * dx, py - ay - t * dy)


def width(t):
  return t.GetWidth(pcbnew.F_Cu) if t.GetClass() == "PCB_VIA" else t.GetWidth()


def in_region(t, region, default):
  if region is None:
    return default
  x0, y0, x1, y1 = region
  return all(
    x0 <= unmm(p.x) - X0 <= x1 and y0 <= unmm(p.y) - Y0 <= y1 for p in (t.GetStart(), t.GetEnd())
  )


def high_current(board):
  segs = []
  for name, keep, skip in HIGH_CURRENT:
    segs += [
      t
      for t in board.GetTracks()
      if t.GetClass() == "PCB_TRACK"
      and str(t.GetNetname()) == name
      and in_region(t, keep, True)
      and not in_region(t, skip, False)
    ]
  return segs


def widen(board):
  """Pour each high-current net over its segments, WIDE across, one zone per net and layer."""
  shapes = {}
  for t in high_current(board):
    key = (str(t.GetNetname()), t.GetLayer())
    poly = shapes.setdefault(key, pcbnew.SHAPE_POLY_SET())
    t.TransformShapeToPolygon(
      poly, t.GetLayer(), mm(WIDE / 2) - t.GetWidth() // 2, mm(0.005), pcbnew.ERROR_INSIDE
    )
  for (name, layer), poly in shapes.items():
    poly.Simplify()
    z = pcbnew.ZONE(board)
    z.SetLayer(layer)
    z.SetNet(board.FindNet(name))
    z.SetAssignedPriority(1)
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
    z.SetLocalClearance(mm(0.3))
    z.SetMinThickness(mm(0.25))
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    z.Outline().Append(poly)
    board.Add(z)
  return len(shapes)


def import_and_pour():
  board = pcbnew.LoadBoard(PCB)
  if not pcbnew.ImportSpecctraSES(board, SES):
    raise SystemExit("SES import failed")
  wide = widen(board)
  gnd = board.FindNet("/GND")
  tracks = list(board.GetTracks())
  pads = [p for f in board.GetFootprints() for p in f.Pads()]
  rules = [z for f in board.GetFootprints() for z in f.Zones() if z.GetIsRuleArea()]
  room = mm(STITCH_ROOM + VIA_D / 2)
  n = 0
  y = STITCH_STEP / 2
  while y < H - 1:
    x = STITCH_STEP / 2
    while x < W - 1:
      p = pcbnew.VECTOR2I(mm(X0 + x), mm(Y0 + y))
      free = all(seg_dist(p, t.GetStart(), t.GetEnd()) > room + width(t) / 2 for t in tracks)
      free = free and not any(pd.HitTest(p, room) for pd in pads)
      free = free and not any(z.Outline().Contains(p) for z in rules)
      if free:
        v = pcbnew.PCB_VIA(board)
        v.SetPosition(p)
        v.SetWidth(mm(VIA_D))
        v.SetDrill(mm(VIA_DRILL))
        v.SetNet(gnd)
        board.Add(v)
        n += 1
      x += STITCH_STEP
    y += STITCH_STEP
  for layer in LAYERS:
    z = pcbnew.ZONE(board)
    z.SetLayer(layer)
    z.SetNet(gnd)
    z.SetLocalClearance(mm(0.3))
    z.SetMinThickness(mm(0.25))
    z.SetThermalReliefGap(mm(0.4))
    z.SetThermalReliefSpokeWidth(mm(0.5))
    o = z.Outline()
    o.NewOutline()
    for cx, cy in ((0.3, 0.3), (W - 0.3, 0.3), (W - 0.3, H - 0.3), (0.3, H - 0.3)):
      o.Append(mm(X0 + cx), mm(Y0 + cy))
    board.Add(z)
  pcbnew.ZONE_FILLER(board).Fill(board.Zones())
  pcbnew.SaveBoard(PCB, board)
  print(
    f"imported {len(tracks)} tracks and vias; {wide} 24 V pours; GND pours on both layers; {n} stitching vias placed"
  )


def prune():
  board = pcbnew.LoadBoard(PCB)
  zones = {z.GetLayer(): z for z in board.Zones() if str(z.GetNetname()) == "/GND"}
  gone = [
    t
    for t in board.GetTracks()
    if t.GetClass() == "PCB_VIA"
    and str(t.GetNetname()) == "/GND"
    and not t.GetLength()
    and not all(zones[l].HitTestFilledArea(l, t.GetPosition()) for l in LAYERS)
  ]
  for t in gone:
    board.Remove(t)
  pcbnew.ZONE_FILLER(board).Fill(board.Zones())
  pcbnew.SaveBoard(PCB, board)
  print(f"removed {len(gone)} stitching vias the pour did not reach on both layers")


def check_width():
  """Report each high-current segment where the copper is narrower than WIDE at some point. Samples each 0.25 mm and ignores the ends, where the pads carry the current."""
  board = pcbnew.LoadBoard(PCB)
  zones = {(str(z.GetNetname()), z.GetLayer()): z for z in board.Zones()}
  worst = {}
  for t in high_current(board):
    z = zones.get((str(t.GetNetname()), t.GetLayer()))
    a, b = t.GetStart(), t.GetEnd()
    L = math.hypot(b.x - a.x, b.y - a.y)
    if not z or L < mm(2.5):
      continue
    ux, uy = (b.x - a.x) / L, (b.y - a.y) / L
    s = mm(1.25)
    while s < L - mm(1.25):
      cx, cy = a.x + ux * s, a.y + uy * s
      w = 0.0
      for side in (1, -1):
        d = 0.0
        while d < WIDE and z.HitTestFilledArea(
          t.GetLayer(), pcbnew.VECTOR2I(int(cx - side * uy * mm(d)), int(cy + side * ux * mm(d)))
        ):
          d += 0.05
        w += d
      if w < WIDE - 0.1 and (t.m_Uuid.AsString() not in worst or w < worst[t.m_Uuid.AsString()][1]):
        worst[t.m_Uuid.AsString()] = (
          str(t.GetNetname()),
          round(w, 2),
          round(unmm(int(cx)) - X0, 1),
          round(unmm(int(cy)) - Y0, 1),
        )
      s += mm(0.25)
  for name, w, x, y in sorted(worst.values()):
    print(f"{name}: {w} mm at ({x}, {y})")
  if not worst:
    print(f"24 V copper is {WIDE} mm wide all along")


STEPS = {
  "clear": clear,
  "fixes": fixes,
  "route": export_and_route,
  "pour": import_and_pour,
  "prune": prune,
  "check": check_width,
}
ORDER = ["clear", "fixes", "route", "pour", "prune", "check"]

if __name__ == "__main__":
  step = sys.argv[1] if len(sys.argv) > 1 else ORDER[0]
  STEPS[step]()
  nxt = ORDER.index(step) + 1
  if nxt < len(ORDER):
    os.execv(sys.executable, [sys.executable, os.path.abspath(__file__), ORDER[nxt]])
