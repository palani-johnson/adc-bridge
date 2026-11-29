# /// script
# requires-python = ">=3.11"
# dependencies = ["shapely>=2"]
# ///
"""Trace copper connectivity in Jason Olshefsky's ADC adapter Gerbers (Eagle, inches, 2.4).

Makes polygons for each copper layer (strokes widened by the aperture, and flashes) and joins them. It connects the layers at the drilled holes and reports which holes are on the same net.
"""

import re
import sys
from collections import defaultdict
from pathlib import Path

from shapely.geometry import LineString, Point, box
from shapely.ops import unary_union

D = sys.argv[1]
SCALE = 1e-4  # 2.4 format, inches


def parse_gerber(path):
  aps, shapes = {}, []
  cur, x, y = None, 0, 0
  for line in Path(path).read_text().splitlines():
    line = line.strip()
    m = re.match(r"%ADD(\d+)([CR]),([\d.]+)(?:X([\d.]+))?\*%", line)
    if m:
      aps[int(m[1])] = (m[2], float(m[3]), float(m[4]) if m[4] else None)
      continue
    m = re.match(r"^D(\d+)\*$", line)
    if m and int(m[1]) >= 10:
      cur = int(m[1])
      continue
    m = re.match(r"^(?:X(-?\d+))?(?:Y(-?\d+))?D0([123])\*$", line)
    if not m:
      continue
    nx = int(m[1]) * SCALE if m[1] else x
    ny = int(m[2]) * SCALE if m[2] else y
    op = m[3]
    kind, a, b = aps[cur]
    if op == "1":
      if (nx, ny) != (x, y):
        shapes.append(LineString([(x, y), (nx, ny)]).buffer(a / 2, quad_segs=6))
      else:
        shapes.append(Point(nx, ny).buffer(a / 2, quad_segs=6))
    elif op == "3":
      if kind == "C":
        shapes.append(Point(nx, ny).buffer(a / 2, quad_segs=8))
      else:
        shapes.append(box(nx - a / 2, ny - b / 2, nx + a / 2, ny + b / 2))
    x, y = nx, ny
  return shapes


def parse_drill(path):
  tools, holes, cur = {}, [], None
  for line in Path(path).read_text().splitlines():
    line = line.strip()
    m = re.match(r"^T(\d+)C([\d.]+)$", line)
    if m:
      tools[int(m[1])] = float(m[2])
      continue
    m = re.match(r"^T(\d+)$", line)
    if m:
      cur = int(m[1])
      continue
    m = re.match(r"^X(\d+)Y(\d+)$", line)
    if m:
      holes.append((int(m[1]) * SCALE, int(m[2]) * SCALE, tools[cur]))
  return holes


def components(geom):
  return list(geom.geoms) if hasattr(geom, "geoms") else [geom]


top = components(unary_union(parse_gerber(f"{D}/ADC_Adapter_BatchPCB.GTL")))
bot = components(unary_union(parse_gerber(f"{D}/ADC_Adapter_BatchPCB.GBL")))
holes = parse_drill(f"{D}/ADC_Adapter_BatchPCB.XLN")
seen, uniq = set(), []
for h in holes:
  k = (round(h[0], 4), round(h[1], 4))
  if k not in seen:
    seen.add(k)
    uniq.append(h)
holes = uniq

# union-find over copper islands; holes join the islands they touch on both layers
parent = {}


def find(a):
  while parent.setdefault(a, a) != a:
    parent[a] = parent[parent[a]]
    a = parent[a]
  return a


def join(a, b):
  parent[find(a)] = find(b)


hole_nodes = {}
for i, (hx, hy, dia) in enumerate(holes):
  p = Point(hx, hy)
  node = ("H", i)
  find(node)
  for j, g in enumerate(top):
    if g.contains(p):
      join(node, ("T", j))
  for j, g in enumerate(bot):
    if g.contains(p):
      join(node, ("B", j))
  hole_nodes[i] = node

nets = defaultdict(list)
for i, node in hole_nodes.items():
  nets[find(node)].append(i)

print(f"top islands {len(top)}, bottom islands {len(bot)}, holes {len(holes)}")
names = {}
for i, (hx, hy, dia) in enumerate(holes):
  names[i] = f"({hx:.4f},{hy:.4f}) d{dia}"
for k, members in sorted(nets.items(), key=lambda kv: -len(kv[1])):
  print(
    len(members),
    "|",
    "; ".join(names[i] for i in sorted(members, key=lambda i: (holes[i][0], holes[i][1]))),
  )
