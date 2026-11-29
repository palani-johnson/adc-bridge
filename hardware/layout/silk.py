"""Move the reference designators so the silkscreen is easy to read: no label on a pad, a hole, the outline of another part, another label or the board edge.

Run with KiCad's own Python, with the PCB editor closed, after freeroute.py:
  just hardware silk  (python3 hardware/layout/silk.py)

Each label gets 0.8 mm text (the minimum height of PCBWay). The script tries these positions in sequence: above, below, left and right of the courtyard of its part, in the courtyard, at its corners, and then the same positions turned 90 degrees.
It uses the first position that touches nothing. If no position is free, it uses the position with the least overlap. It hides the labels of the mounting holes.
"""

import os

import pcbnew

HARDWARE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PCB = os.path.join(HARDWARE, "kicad", "adc_bridge.kicad_pcb")
X0, Y0, W, H = 100.0, 100.0, 89.0, 65.0  # must match place.py
TEXT, THICK = 0.8, 0.15
GAP = 0.2  # spacing kept around every label
EDGE = 0.4
mm, unmm = pcbnew.FromMM, pcbnew.ToMM


def rect(bb, grow=0.0):
  return (
    unmm(bb.GetX()) - grow,
    unmm(bb.GetY()) - grow,
    unmm(bb.GetRight()) + grow,
    unmm(bb.GetBottom()) + grow,
  )


def overlap(a, b):
  w = min(a[2], b[2]) - max(a[0], b[0])
  h = min(a[3], b[3]) - max(a[1], b[1])
  return w * h if w > 0 and h > 0 else 0.0


def main():
  board = pcbnew.LoadBoard(PCB)
  fps = sorted(
    board.GetFootprints(),
    key=lambda f: -rect(f.GetBoundingBox(False))[2] + rect(f.GetBoundingBox(False))[0],
  )
  obstacles = []
  for f in board.GetFootprints():
    for p in f.Pads():
      obstacles.append(rect(p.GetBoundingBox(), GAP))
    for g in f.GraphicalItems():
      if g.GetLayer() == pcbnew.F_SilkS and g.GetClass() != "PCB_FIELD":
        obstacles.append(rect(g.GetBoundingBox(), GAP))
  for t in board.GetTracks():
    if t.GetClass() == "PCB_VIA":
      obstacles.append(rect(t.GetBoundingBox(), GAP / 2))
  placed, stuck = [], []
  for f in fps:
    ref = f.Reference()
    if f.GetReference().startswith("H"):
      ref.SetVisible(False)
      continue
    ref.SetVisible(True)
    ref.SetLayer(pcbnew.F_SilkS)
    ref.SetTextSize(pcbnew.VECTOR2I(mm(TEXT), mm(TEXT)))
    ref.SetTextThickness(mm(THICK))
    f.BuildCourtyardCaches()
    cy = f.GetCourtyard(pcbnew.F_CrtYd)
    c = rect(cy.BBox() if cy.OutlineCount() else f.GetBoundingBox(False))
    cx, cym = (c[0] + c[2]) / 2, (c[1] + c[3]) / 2
    best = None
    for angle in (0, 90):
      ref.SetTextAngleDegrees(angle)
      ref.SetPosition(pcbnew.VECTOR2I(mm(cx), mm(cym)))
      b = rect(ref.GetBoundingBox())
      hw, hh = (b[2] - b[0]) / 2, (b[3] - b[1]) / 2
      top, bot = c[1] - hh - GAP, c[3] + hh + GAP
      lft, rgt = c[0] - hw - GAP, c[2] + hw + GAP
      spots = [
        (cx, top),
        (cx, bot),
        (lft, cym),
        (rgt, cym),
        (cx, cym),
        (c[0] + hw, top),
        (c[2] - hw, top),
        (c[0] + hw, bot),
        (c[2] - hw, bot),
        (lft, c[1] + hh),
        (lft, c[3] - hh),
        (rgt, c[1] + hh),
        (rgt, c[3] - hh),
        (lft, top),
        (rgt, top),
        (lft, bot),
        (rgt, bot),
      ]
      for x, y in spots:
        box = (x - hw, y - hh, x + hw, y + hh)
        if (
          box[0] < X0 + EDGE
          or box[1] < Y0 + EDGE
          or box[2] > X0 + W - EDGE
          or box[3] > Y0 + H - EDGE
        ):
          continue
        cost = sum(overlap(box, o) for o in obstacles) + sum(overlap(box, o) for o in placed)
        if best is None or cost < best[0]:
          best = (cost, angle, x, y, box)
        if cost == 0:
          break
      if best and best[0] == 0:
        break
    if best is None:
      stuck.append(f.GetReference())
      continue
    cost, angle, x, y, box = best
    ref.SetTextAngleDegrees(angle)
    ref.SetPosition(pcbnew.VECTOR2I(mm(x), mm(y)))
    placed.append((box[0] - GAP, box[1] - GAP, box[2] + GAP, box[3] + GAP))
    if cost:
      stuck.append(f.GetReference())
  pcbnew.SaveBoard(PCB, board)
  print(f"placed {len(placed)} labels; overlapping something still: {stuck or 'none'}")


if __name__ == "__main__":
  main()
