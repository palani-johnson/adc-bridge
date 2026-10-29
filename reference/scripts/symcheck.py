"""Compare adc_bridge.py pin numbers/names with KiCad 10 symbols."""

import contextlib
import io
import os
import re
import runpy
import sys
from pathlib import Path

SYM = sys.argv[1]
os.chdir(sys.argv[2])
with contextlib.redirect_stdout(io.StringIO()):
  g = runpy.run_path("adc_bridge.py", run_name="not_main")
d = g["d"]


def tokenize(s):
  return re.findall(r'\(|\)|"(?:[^"\\]|\\.)*"|[^\s()]+', s)


def parse(tokens, i=0):
  out = []
  while i < len(tokens):
    t = tokens[i]
    if t == "(":
      sub, i = parse(tokens, i + 1)
      out.append(sub)
    elif t == ")":
      return out, i + 1
    else:
      out.append(t.strip('"'))
      i += 1
  return out, i


cache = {}


def lib(name):
  if name not in cache:
    tree, _ = parse(tokenize(Path(f"{SYM}/{name}.kicad_sym").read_text()))
    syms = {}
    for node in tree[0][1:]:
      if isinstance(node, list) and node and node[0] == "symbol":
        syms[node[1]] = node
    cache[name] = syms
  return cache[name]


def pins_of(libname, symname):
  syms = lib(libname)
  node = syms[symname]
  pins = {}

  def walk(n):
    for c in n:
      if isinstance(c, list):
        if c and c[0] == "pin":
          nm = num = None
          for cc in c:
            if isinstance(cc, list) and cc[0] == "name":
              nm = cc[1]
            if isinstance(cc, list) and cc[0] == "number":
              num = cc[1]
          pins.setdefault(num, []).append(nm)
        else:
          walk(c)

  walk(node)
  for c in node:
    if isinstance(c, list) and c[0] == "extends":
      base = pins_of(libname, c[1])
      for k, v in base.items():
        pins.setdefault(k, v)
  return pins


norm = lambda s: re.sub(r"[~{}/_\-\s]", "", s or "").upper()
for name in sys.argv[3:]:
  libname, symname = name.split(":")
  try:
    ref_pins = pins_of(libname, symname)
  except KeyError:
    print(f"== {name}: NOT IN LIBRARY")
    continue
  parts = [p for p in d.parts.values() if p.sym == symname or p.mpn.startswith(symname)]
  for p in parts[:1]:
    print(f"== {p.ref} {name}")
    for pin in p.pins:
      kn = ref_pins.get(pin.num)
      flag = (
        ""
        if kn
        and all(k for k in kn)
        and any(norm(pin.name) in norm(k) or norm(k) in norm(pin.name) for k in kn)
        else "   <-- CHECK"
      )
      print(f"  {pin.num:>4} ours {pin.name:<16} kicad {kn}{flag}")
