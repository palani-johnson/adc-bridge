"""Draw the pads of the VGA socket (J2), the ADC receptacle (J4) and the Pico (A1) with pin numbers and nets.

Writes docs/img/pins-<ref>-<side>.svg for each part, seen from the top and from the underside (the board turned over sideways, so left and right are mirrored). The colours are those of the OSH Park renders. Standard library only.

  python3 layout/pinmap.py [kicad/adc_bridge.kicad_pcb] [../docs/img]
"""

import math
import re
import sys
from pathlib import Path
from xml.sax.saxutils import escape

REFS = ("J2", "J4", "A1")
MARGIN = 2.5  # mm around the pads
SIDE_LABEL_MARGIN = 11  # mm beside the Pico for the labels next to its pads
SCALE = 40  # px per mm
MASK = "#4b1f7a"
EDGE = "#2b1d45"
COPPER = "#d8b25c"
TRACK = "#6a3aa0"
HOLE = "#1a1226"
TEXT = "#1a1226"
NET_TEXT = "#f3e9ff"
PICO = "#1f6b3a"

# Pico pin names (Raspberry Pi Pico datasheet, pinout).
PICO_PINS = (
  "GP0 GP1 GND GP2 GP3 GP4 GP5 GND GP6 GP7 GP8 GP9 GND GP10 GP11 GP12 GP13 GND GP14 GP15 "
  "GP16 GP17 GND GP18 GP19 GP20 GP21 GND GP22 RUN GP26 GP27 AGND GP28 ADC_VREF 3V3 3V3_EN GND VSYS VBUS"
).split()


def parse(text: str) -> list:
  """The s-expression of a KiCad file as nested lists of strings."""
  stack: list[list] = [[]]
  for tok in re.findall(r'\(|\)|"(?:[^"\\]|\\.)*"|[^\s()]+', text):
    if tok == "(":
      stack.append([])
    elif tok == ")":
      done = stack.pop()
      stack[-1].append(done)
    else:
      stack[-1].append(tok[1:-1] if tok.startswith('"') else tok)
  return stack[0][0]


def child(node: list, name: str) -> list | None:
  return next((c for c in node if isinstance(c, list) and c and c[0] == name), None)


def children(node: list, name: str) -> list[list]:
  return [c for c in node if isinstance(c, list) and c and c[0] == name]


def footprint(board: list, ref: str) -> list:
  for fp in children(board, "footprint"):
    for prop in children(fp, "property"):
      if prop[1] == "Reference" and prop[2] == ref:
        return fp
  raise SystemExit(f"{ref} not found")


def pads(fp: list) -> list[dict]:
  """Pads of a footprint in board coordinates (mm)."""
  at = child(fp, "at")
  fx, fy = float(at[1]), float(at[2])
  rot = math.radians(float(at[3])) if len(at) > 3 else 0.0
  out = []
  for pad in children(fp, "pad"):
    pat = child(pad, "at")
    px, py = float(pat[1]), float(pat[2])
    # KiCad turns footprints counterclockwise on screen, with y down.
    x = fx + px * math.cos(rot) + py * math.sin(rot)
    y = fy - px * math.sin(rot) + py * math.cos(rot)
    net = child(pad, "net")
    out.append({
      "name": pad[1],
      "shape": pad[3],
      "x": x,
      "y": y,
      "size": float(child(pad, "size")[1]),
      "drill": float(child(pad, "drill")[1]),
      "net": net[-1] if net else "",
    })
  return out


def net_label(net: str) -> str:
  if not net or net.startswith("unconnected"):
    return "nc"
  return net.lstrip("/")


def svg(board: list, ref: str, bottom: bool) -> str:
  ps = pads(footprint(board, ref))
  pico = ref == "A1"
  side_margin = SIDE_LABEL_MARGIN if pico else MARGIN
  x0 = min(p["x"] - p["size"] / 2 for p in ps) - side_margin
  x1 = max(p["x"] + p["size"] / 2 for p in ps) + side_margin
  mid = (x0 + x1) / 2
  y0 = min(p["y"] - p["size"] / 2 for p in ps) - MARGIN
  y1 = max(p["y"] + p["size"] / 2 for p in ps) + MARGIN
  w, h = x1 - x0, y1 - y0

  def X(x: float) -> float:
    return (x1 - x) if bottom else (x - x0)

  def Y(y: float) -> float:
    return y - y0

  layer = "B.Cu" if bottom else "F.Cu"
  parts = [
    f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w:.3f} {h + 1.6:.3f}" '
    f'width="{w * SCALE:.0f}" height="{(h + 1.6) * SCALE:.0f}" '
    'font-family="DejaVu Sans, Arial, sans-serif">',
    f'<clipPath id="board"><rect width="{w:.3f}" height="{h:.3f}"/></clipPath>',
    f'<rect width="{w:.3f}" height="{h + 1.6:.3f}" fill="{EDGE}"/>',
    f'<rect width="{w:.3f}" height="{h:.3f}" fill="{MASK}"/>',
    '<g clip-path="url(#board)">',
  ]
  for seg in children(board, "segment"):
    if child(seg, "layer")[1] != layer:
      continue
    s, e = child(seg, "start"), child(seg, "end")
    parts.append(
      f'<line x1="{X(float(s[1])):.3f}" y1="{Y(float(s[2])):.3f}" '
      f'x2="{X(float(e[1])):.3f}" y2="{Y(float(e[2])):.3f}" '
      f'stroke="{TRACK}" stroke-width="{float(child(seg, "width")[1]):.3f}" stroke-linecap="round"/>'
    )
  if pico and not bottom:
    # The Pico module (21 × 51 mm) covers the pads on the top, with its USB connector at the back.
    left = min(p["x"] for p in ps) - 1.61
    top = min(p["y"] for p in ps) - 1.37
    parts.append(
      f'<rect x="{X(left):.3f}" y="{Y(top):.3f}" width="21" height="51" rx="0.6" '
      f'fill="{PICO}" fill-opacity="0.85"/>'
    )
    parts.append(
      f'<rect x="{X(left + 6.5):.3f}" y="{Y(top - 1.3):.3f}" width="8" height="5.5" rx="0.4" fill="#b8b8b8"/>'
    )
    parts.append(
      f'<text x="{X(left + 10.5):.3f}" y="{Y(top + 1.6):.3f}" font-size="1.2" text-anchor="middle" '
      f'dominant-baseline="central" fill="{TEXT}">USB</text>'
    )
  for p in ps:
    cx, cy, r = X(p["x"]), Y(p["y"]), p["size"] / 2
    if p["shape"] in ("rect", "roundrect"):
      parts.append(
        f'<rect x="{cx - r:.3f}" y="{cy - r:.3f}" width="{2 * r:.3f}" height="{2 * r:.3f}" fill="{COPPER}"/>'
      )
    elif p["net"] or p["name"]:
      parts.append(f'<circle cx="{cx:.3f}" cy="{cy:.3f}" r="{r:.3f}" fill="{COPPER}"/>')
    parts.append(f'<circle cx="{cx:.3f}" cy="{cy:.3f}" r="{p["drill"] / 2:.3f}" fill="{HOLE}"/>')
    if not p["name"]:
      continue
    size = 0.9 if p["size"] > 2 else (0.5 if len(p["name"]) < 3 else 0.42)
    parts.append(
      f'<text x="{cx:.3f}" y="{cy:.3f}" font-size="{size}" font-weight="bold" text-anchor="middle" '
      f'dominant-baseline="central" fill="#ffffff" stroke="{TEXT}" stroke-width="0.1" '
      f'paint-order="stroke">{escape(p["name"])}</text>'
    )
    if pico:
      # Beside the pad, on the outer side: the Pico pin name, then the net.
      outer = cx < (mid - x0)
      pin, net = PICO_PINS[int(p["name"]) - 1], net_label(p["net"])
      label = pin if net == "GND" else f"{pin} · {net}"
      parts.append(
        f'<text x="{cx - r - 0.3 if outer else cx + r + 0.3:.3f}" y="{cy:.3f}" font-size="0.75" '
        f'text-anchor="{"end" if outer else "start"}" dominant-baseline="central" '
        f'fill="{NET_TEXT}">{escape(label)}</text>'
      )
    else:
      parts.append(
        f'<text x="{cx:.3f}" y="{cy + r + 0.32:.3f}" font-size="0.3" text-anchor="middle" '
        f'dominant-baseline="central" fill="{NET_TEXT}">{escape(net_label(p["net"]))}</text>'
      )
  parts.append("</g>")
  side = "underside, turned over sideways (left and right mirrored)" if bottom else "top (component side)"
  parts.append(
    f'<text x="0.4" y="{h + 0.8:.3f}" font-size="0.6" dominant-baseline="central" fill="{NET_TEXT}">'
    f"{ref}, {side}. Back edge up. Square pad = pin 1.</text>"
  )
  parts.append("</svg>")
  return "\n".join(parts) + "\n"


def main() -> None:
  here = Path(__file__).resolve().parent.parent
  pcb = Path(sys.argv[1]) if len(sys.argv) > 1 else here / "kicad" / "adc_bridge.kicad_pcb"
  out = Path(sys.argv[2]) if len(sys.argv) > 2 else here.parent / "docs" / "img"
  board = parse(pcb.read_text())
  for ref in REFS:
    for bottom in (False, True):
      path = out / f"pins-{ref.lower()}-{'bottom' if bottom else 'top'}.svg"
      path.write_text(svg(board, ref, bottom))
      print(path)


if __name__ == "__main__":
  main()
