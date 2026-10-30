"""Tiny netlist capture library: parts, pins, nets, ERC, KiCad netlist + BOM export.

No dependencies. Pin types follow KiCad names so the exported netlist carries them.
"""

import csv
import datetime
import uuid

PASSIVE = "passive"
INPUT = "input"
OUTPUT = "output"
BIDI = "bidirectional"
PWR_IN = "power_in"
PWR_OUT = "power_out"
OC = "open_collector"
NC = "no_connect"


class Pin:
  def __init__(self, part, num, name, ptype):
    self.part = part
    self.num = str(num)
    self.name = name
    self.ptype = ptype
    self.net = None
    self.nc = False

  def __repr__(self):
    return f"{self.part.ref}.{self.num}({self.name})"


class Part:
  def __init__(
    self,
    design,
    ref,
    value,
    footprint,
    pins,
    mpn="",
    lcsc="",
    note="",
    dnp=False,
    lib="AdcBridge",
    sym=None,
  ):
    self.design = design
    self.ref = ref
    self.value = value
    self.footprint = footprint
    self.mpn = mpn
    self.lcsc = lcsc
    self.note = note
    self.dnp = dnp
    self.lib = lib
    self.sym = sym or value
    self.pins = []
    for spec in pins:
      num, name, ptype = spec
      self.pins.append(Pin(self, num, name, ptype))
    self.tstamp = str(uuid.uuid5(uuid.NAMESPACE_URL, "adc-bridge/" + ref))

  def __getitem__(self, key):
    key = str(key)
    hits = [p for p in self.pins if p.num == key]
    if not hits:
      hits = [p for p in self.pins if p.name == key]
    if not hits:
      raise KeyError(f"{self.ref} has no pin {key}")
    if len(hits) > 1:
      raise KeyError(f"{self.ref} pin name {key} is ambiguous; use the number")
    return hits[0]

  def all(self, name):
    return [p for p in self.pins if p.name == name]

  def nc(self, *keys):
    for k in keys:
      self[k].nc = True


class Net:
  def __init__(self, design, name):
    self.design = design
    self.name = name
    self.pins = []
    self.supply = False

  def __iadd__(self, other):
    items = other if isinstance(other, (list, tuple)) else [other]
    for p in items:
      if p.net is not None and p.net is not self:
        raise ValueError(f"{p} already on {p.net.name}, cannot add to {self.name}")
      if p.nc:
        raise ValueError(f"{p} is marked NC")
      if p.net is None:
        p.net = self
        self.pins.append(p)
    return self


class Design:
  def __init__(self, title, rev="A"):
    self.title = title
    self.rev = rev
    self.parts = {}
    self.nets = {}
    self.counters = {}

  def part(self, prefix, value, footprint, pins, **kw):
    n = self.counters.get(prefix, 0) + 1
    self.counters[prefix] = n
    ref = f"{prefix}{n}"
    p = Part(self, ref, value, footprint, pins, **kw)
    self.parts[ref] = p
    return p

  def net(self, name, supply=False):
    if name not in self.nets:
      self.nets[name] = Net(self, name)
    if supply:
      self.nets[name].supply = True
    return self.nets[name]

  # ------------------------------------------------------------ ERC
  def erc(self):
    errors, warnings = [], []
    for part in self.parts.values():
      for pin in part.pins:
        if pin.net is None and not pin.nc:
          errors.append(f"unconnected pin {pin}")
    for net in self.nets.values():
      live = [p for p in net.pins if not p.part.dnp]
      if len(net.pins) < 2:
        errors.append(f"net {net.name} has only {len(net.pins)} connection(s)")
      elif len(live) < 2 and not net.name.startswith("STRAP_"):
        warnings.append(f"net {net.name} has fewer than 2 populated connections")
      drivers = [p for p in live if p.ptype in (OUTPUT, PWR_OUT)]
      if len(drivers) > 1:
        errors.append(f"net {net.name} has several drivers: {drivers}")
      sinks = [p for p in live if p.ptype == PWR_IN]
      if sinks and not net.supply and not drivers:
        errors.append(f"net {net.name} feeds power pins {sinks} but has no source")
    return errors, warnings

  # ------------------------------------------------------------ exports
  def kicad_netlist(self, path):
    def q(s):
      return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"') + '"'

    now = datetime.date.today().isoformat()
    out = []
    out.append('(export (version "E")')
    out.append(
      f"  (design (source {q('adc_bridge.py')}) (date {q(now)}) (tool {q('adc-bridge netlib')})"
    )
    out.append(
      f'    (sheet (number "1") (name "/") (tstamps "/") (title_block (title {q(self.title)}) (rev {q(self.rev)}))))'
    )
    out.append("  (components")
    for ref in sorted(self.parts, key=_refkey):
      p = self.parts[ref]
      out.append(f"    (comp (ref {q(p.ref)})")
      out.append(f"      (value {q(p.value)})")
      out.append(f"      (footprint {q(p.footprint)})")
      out.append(
        f'      (fields (field (name "MPN") {q(p.mpn)}) (field (name "LCSC") {q(p.lcsc)})'
        f' (field (name "Note") {q(p.note)}))'
      )
      out.append(f"      (libsource (lib {q(p.lib)}) (part {q(p.sym)}) (description {q(p.note)}))")
      if p.dnp:
        out.append('      (property (name "dnp") (value ""))')
      out.append('      (sheetpath (names "/") (tstamps "/"))')
      out.append(f"      (tstamps {q(p.tstamp)}))")
    out.append("  )")
    out.append("  (nets")
    for code, name in enumerate(sorted(self.nets), start=1):
      net = self.nets[name]
      out.append(f"    (net (code {q(code)}) (name {q('/' + name)})")
      for pin in sorted(net.pins, key=lambda x: (_refkey(x.part.ref), x.num)):
        out.append(
          f"      (node (ref {q(pin.part.ref)}) (pin {q(pin.num)}) (pinfunction {q(pin.name)}) (pintype {q(pin.ptype)}))"
        )
      out.append("    )")
    out.append("  )")
    out.append(")")
    with open(path, "w") as f:
      f.write("\n".join(out) + "\n")

  def bom(self, path):
    groups = {}
    for p in self.parts.values():
      key = (p.value, p.footprint, p.mpn, p.lcsc, p.dnp, p.note)
      groups.setdefault(key, []).append(p.ref)
    rows = []
    for (value, fp, mpn, lcsc, dnp, note), refs in groups.items():
      refs.sort(key=_refkey)
      rows.append([" ".join(refs), len(refs), value, fp, mpn, lcsc, "DNP" if dnp else "", note])
    rows.sort(key=lambda r: _refkey(r[0].split()[0]))
    with open(path, "w", newline="") as f:
      w = csv.writer(f)
      w.writerow(["Designators", "Qty", "Value", "Footprint", "MPN", "LCSC", "Populate", "Note"])
      w.writerows(rows)
    return rows

  def connections(self, path):
    lines = [f"# {self.title}: net list for review", ""]
    for name in sorted(self.nets):
      net = self.nets[name]
      nodes = ", ".join(
        f"{p.part.ref}.{p.num} ({p.name})"
        for p in sorted(net.pins, key=lambda x: (_refkey(x.part.ref), x.num))
      )
      lines.append(f"- **{name}**: {nodes}")
    lines.append("")
    lines.append("## Pins marked no-connect")
    lines.append("")
    for ref in sorted(self.parts, key=_refkey):
      ncs = [f"{p.num} ({p.name})" for p in self.parts[ref].pins if p.nc]
      if ncs:
        lines.append(f"- {ref}: " + ", ".join(ncs))
    with open(path, "w") as f:
      f.write("\n".join(lines) + "\n")


def _refkey(ref):
  head = "".join(c for c in ref if not c.isdigit())
  tail = "".join(c for c in ref if c.isdigit())
  return (head, int(tail) if tail else 0)
