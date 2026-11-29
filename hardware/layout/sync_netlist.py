"""Update the board from out/adc_bridge.net, like KiCad's File > Import > Netlist.

Run with KiCad's own Python, with the PCB editor closed:
  just hardware sync  (python3 hardware/layout/sync_netlist.py)

Footprints are matched to netlist components by their unique ID (the netlist's tstamps), as KiCad does.
A match with the same footprint keeps its position. The script deletes the parts that are not in the netlist, but keeps the footprints that are only on the board, such as mounting holes. It adds new parts at the board corner, and place.py then moves them.
Every pad's net is then set from the netlist.

In KiCad 10.0.7, the Python bindings give objects that cannot be used after a board save or a footprint removal in the same process. Thus the work runs in two processes. The first process adds and removes footprints. The second process (which starts automatically) sets values, fields and nets.
"""

import os
import re
import sys
from pathlib import Path

import pcbnew

HARDWARE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PCB = os.path.join(HARDWARE, "kicad", "adc_bridge.kicad_pcb")
NET = os.path.join(HARDWARE, "out", "adc_bridge.net")
LIBS = {"AdcBridge": os.path.join(HARDWARE, "kicad", "AdcBridge.pretty")}
SYSLIB = "/usr/share/kicad/footprints"


def parse(s):
  toks = re.findall(r'\(|\)|"(?:[^"\\]|\\.)*"|[^\s()]+', s)
  pos = 0

  def rd():
    nonlocal pos
    t = toks[pos]
    pos += 1
    if t == "(":
      out = []
      while toks[pos] != ")":
        out.append(rd())
      pos += 1
      return out
    return t[1:-1].replace('\\"', '"') if t.startswith('"') else t

  return rd()


def kids(node, key):
  return [c for c in node if isinstance(c, list) and c and c[0] == key]


def one(node, key):
  return kids(node, key)[0][1]


tree = parse(Path(NET).read_text())
comps = {}
for c in kids(kids(tree, "components")[0], "comp"):
  fl = kids(c, "fields")
  fields = {f[1][1]: (f[2] if len(f) > 2 else "") for f in kids(fl[0], "field")} if fl else {}
  dnp = any(p[1][1] == "dnp" for p in kids(c, "property"))
  comps[one(c, "tstamps")] = {
    "ref": one(c, "ref"),
    "value": one(c, "value"),
    "fpid": one(c, "footprint"),
    "fields": fields,
    "dnp": dnp,
  }
nets = {}
for n in kids(kids(tree, "nets")[0], "net"):
  for node in kids(n, "node"):
    nets[(one(node, "ref"), one(node, "pin"))] = one(n, "name")


def footprints():
  board = pcbnew.LoadBoard(PCB)
  on_board = {
    f.GetPath().AsString().strip("/"): f.GetFPIDAsString()
    for f in board.GetFootprints()
    if not f.IsBoardOnly()
  }
  fresh = {}
  for uid, c in comps.items():
    if on_board.get(uid) != c["fpid"]:
      lib, name = c["fpid"].split(":")
      fresh[uid] = pcbnew.FootprintLoad(LIBS.get(lib, os.path.join(SYSLIB, lib + ".pretty")), name)
      if fresh[uid] is None:
        raise SystemExit(f"cannot load footprint {c['fpid']} for {c['ref']}")
  removed = []
  for f in list(board.GetFootprints()):
    if f.IsBoardOnly():
      continue
    uid = f.GetPath().AsString().strip("/")
    if uid not in comps or uid in fresh:
      removed.append(f.GetReference())
      board.Remove(f)
  for uid, f in fresh.items():
    lib, name = comps[uid]["fpid"].split(":")
    f.SetFPID(pcbnew.LIB_ID(lib, name))  # FootprintLoad leaves out the library nickname
    f.SetPath(pcbnew.KIID_PATH("/" + uid))
    f.SetReference(comps[uid]["ref"])
    f.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(100), pcbnew.FromMM(100)))
    board.Add(f)
  pcbnew.SaveBoard(PCB, board)
  print(
    f"removed {len(removed)} {sorted(removed)}, added {len(fresh)} "
    f"{sorted(comps[u]['ref'] for u in fresh)}",
    flush=True,
  )


def details():
  board = pcbnew.LoadBoard(PCB)
  for f in board.GetFootprints():
    if f.IsBoardOnly():
      continue
    c = comps[f.GetPath().AsString().strip("/")]
    f.SetReference(c["ref"])
    f.SetValue(c["value"])
    f.SetSheetname("/")
    for k, v in c["fields"].items():
      if f.HasField(k):
        f.SetField(k, v)
      else:
        fld = pcbnew.PCB_FIELD(f, pcbnew.FIELD_T_USER, k)
        fld.SetText(v)
        fld.SetVisible(False)
        fld.SetLayer(pcbnew.F_Fab)
        f.Add(fld)
    f.SetDNP(c["dnp"])
    if c["ref"].startswith("TP"):  # bare pads: nothing to buy or place
      f.SetExcludedFromBOM(True)
      f.SetExcludedFromPosFiles(True)
  netinfo = {}
  for f in board.GetFootprints():
    for p in f.Pads():
      name = nets.get((f.GetReference(), p.GetNumber())) if p.GetNumber() else None
      if name is None:
        p.SetNetCode(0)
        continue
      if name not in netinfo:
        ni = board.FindNet(name)
        if ni is None:
          ni = pcbnew.NETINFO_ITEM(board, name)
          board.Add(ni)
        netinfo[name] = ni
      p.SetNet(netinfo[name])
  board.RemoveUnusedNets(None)
  board.BuildListOfNets()
  pcbnew.SaveBoard(PCB, board)
  print(f"{len(comps)} parts, {len(netinfo)} nets set from the netlist")


if __name__ == "__main__":
  if sys.argv[1:] == ["details"]:
    details()
  else:
    footprints()
    os.execv(sys.executable, [sys.executable, os.path.abspath(__file__), "details"])
