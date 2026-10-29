# Handoff: ADC bridge, rev B (27 Oct 2026)

Read this first in a new session. It says where the project stands, what was decided and why,
and what to do next. `docs/DESIGN.md` is the full design write-up; `README.md` has the commands.

## The project in one paragraph

A cheap, hand-soldered board that lets Palani's Apple Studio Display 17" CRT (M7768,
transparent case, ADC connector) run from a modern PC, for personal use. A store-bought
DisplayPort-to-VGA dongle makes the analog video. The 2-layer board (89 × 65 mm, 42 parts, all
through-hole except two SOT-23s) wires the dongle's VGA, a USB-C breakout and a 24 V brick (Mean
Well GST160A24-R7B) to a female ADC receptacle (JAE DV3R035N11; Palani owns four). A Raspberry Pi
Pico on headers switches the display's 24 V with a P-FET and sends the DDC/CI wake command (VCP
0xD6 = 0x01, written blind to I²C 0x37) when it sees ~80 kHz sync. Rev A (custom RTD2166 DP
bridge, 4-layer, factory assembly) is archived in `archive/rev-a/`.

## Working with Palani

- Shell: Nushell. Python: uv, 2-space indentation. Personal machine: CachyOS KDE (Wayland); work
  machine: macOS.
- Wants precise, sourced answers; search before asserting. Say "I don't know / couldn't find
  it" rather than offering a near miss. Anchor new concepts to familiar ones.
- When talking about software, state the version or version range.
- New to PCB layout and ordering; explain steps concretely.
- Personal project: wants cheap and simple over professional. Rev A was dropped for being
  too complex and expensive (27 Oct 2026).
- The claude.ai project "Apple ADC Connector converter" holds the live design doc
  (https://claude.ai/artifact/7oonEhAUvvbB1XJtZAXULq) and a README copy
  (`claude/adc-bridge-README.md`). Both still describe rev A. Update the doc when decisions change.

## Status

Done:

- Schematic as code: `hardware/adc_bridge.py`, 42 parts, 35 nets, ERC clean; every footprint
  exists with matching pads (`check_footprints.py`); Pico, IRF4905, 2N7000, BSS138, TSR 1 pins
  checked against KiCad 10 symbols.
- KiCad 10 project, 2 layers, placed by `hardware/place.py`, routed by Freerouting through
  `hardware/freeroute.py` (GND pours both sides), labels placed by `hardware/silk.py`. DRC: no
  errors, 0 unconnected; notices only (see `docs/DESIGN.md`, Layout and ordering).
  Inputs (24 V terminal, VGA socket) and the Pico's USB on the back edge, ADC on the front.
- Firmware ported to the Pico (stock MicroPython, USB REPL); 20 tests pass.

Not done (in order):

1. **Test the DP-to-VGA cable first** (bought 29 Oct 2026, DP male to VGA male, plugs straight
   into J2): 1600×1200@65 output and DDC writes (try
   `monitorcontrol --set-power-mode on` or `ddcutil setvcp d6 1` with the CRT on a bench supply).
2. Look the routed board over in KiCad (the 24 V current path is poured 2.5 mm wide, 2.1 mm at
   its narrowest by R1).
3. 1:1 paper test fit of the ADC and VGA footprints against the real parts.
4. Order the bare boards (any 2-layer service) and the parts in `hardware/out/bom.csv`, plus
   the off-board list in `docs/DESIGN.md`.
5. Bring-up per `docs/DESIGN.md`.

## Next session: suggested first steps

```nu
uv run hardware/adc_bridge.py                 # 42 parts, 35 nets, 0 errors
uv run hardware/check_footprints.py           # 0 problems
uv run --with pytest pytest -q tests          # 20 passed
```

After any schematic change, with KiCad's Python and the PCB editor closed: `python3 hardware/sync_netlist.py`, `python3 hardware/place.py`, `python3 hardware/freeroute.py`, `python3 hardware/silk.py`.
`place.py` and `freeroute.py` start over, so hand edits in KiCad are lost; the `FIXES` track in
`freeroute.py` depends on the current placement.

## Decisions and why (do not re-litigate without new evidence)

| Decision | Why | Source |
| --- | --- | --- |
| DP-male-to-VGA-male cable instead of dongle + VGA cable | Fewer parts; 1600×1200@65 unconfirmed, 1280×1024@75 is the fallback (Delock 62967 if 1600×1200 is needed) | 29 Oct 2026 |
| Rev B: dongle + simple hand-soldered board + Pico, rev A archived | Palani: personal use, cheap, "I just want my monitor to work"; no off-the-shelf ADC adapter powers this CRT | 27 Oct 2026 |
| Wake = Set VCP 0xD6 = 1, no capability probe first | Display ignores the probe; only D6 works over I²C | TinkerDifferent M7768 thread, ddcctl, WinI2C |
| Wake only when H sync is 78–83 kHz; five writes, no confirmation | Fixed-frequency tube; rev B has no current sense | Apple specs; design choice |
| Keep the DIN-4 brick (GST160A24-R7B), not a 24 V 5 A barrel brick | Barrel jacks top out at 5 A against a 4.7 A peak (113 W); Palani chose the headroom | 27 Oct 2026 |
| Power plug: pins 1,4 = +V, 2,3 = −V | An earlier assumption (1–2 = −) was wrong | Mean Well GST160A spec |
| Panel-mount KPJX-PM-4S + Phoenix MKDS terminal block | Takes cable strain off the board | Digikey listing (7.5 A, 48 V) |
| USB through a USB-C breakout on a header | The 16-pin USB-C receptacle is hard to hand-solder | design choice |
| Pico (not a bare RP2040) on headers; reflash over its own USB | No custom MCU layout, no debug probe; a pin-compatible USB-C Pico board also fits | 27 Oct 2026 |
| BSS138 (not 2N7000) DDC level shifters | 2N7000 gate threshold can reach 3 V, too close to 3.3 V | 2N7000 datasheet limits |
| Board flows back to front: inputs on the back edge, ADC alone on the front | Palani: "this is just a converter" | 27 Oct 2026 |
| KiCad 10 | Library pad names checked against 10.0.5 and 10.0.7 | |
| Route with Freerouting from its command line | AUR `freerouting-bin` is 2.2.4, which has no MCP server (the MCP needs a newer release; docs: docs/API/MCP.md in the Freerouting repo) | 28 Oct 2026 |
| 24 V current path widened with 2.5 mm pours over 1.5 mm tracks | 2.5 mm tracks everywhere left 5 connections unrouted; IPC-2221 gives ~2.5 mm for 4.7 A at 10 °C rise | 28 Oct 2026 |
| THT resistors on 7.62 mm pitch (not 10.16 mm) | Frees room around the Pico so everything routes; standard 1/4 W parts bend to it | 28 Oct 2026 |

## Open items

- Dongle behaviour (1600×1200@65, DDC writes, sync while the CRT is off): test before ordering.
- ADC pin 3 (LED) unconnected; front button (pin 13) read through 4.7 kΩ to a 3.3 V pull-up.
- Interlaced modes depend on the dongle; untested.
- USB "UUT ON" wake path from the service manual: unused, protocol unknown.

## Environment notes

- The GitHub mirror `KiCad/kicad-footprints` is frozen at 2020; current libraries come from
  GitLab or distro packages. Ubuntu's archive has `kicad-footprints_10.0.5-1_all.deb` and
  `kicad-symbols_10.0.5-1_all.deb` (useful for checks without installing KiCad).
- `reference/scripts/symcheck.py` compares the design's pins with a KiCad symbols folder:
  `python3 reference/scripts/symcheck.py /usr/share/kicad/symbols hardware MCU_Module:RaspberryPi_Pico ...`
- `reference/scripts/trace.py` traces copper connectivity in Jason's Gerbers (needs shapely);
  that's how the ADC pin map was derived.
- Mean Well, Kycon and some datasheet sites were not reachable from the cloud shell; WebFetch
  text extraction of drawings was unreliable. On a local machine, open the PDFs directly.
- KiCad 10.0.7 is installed locally. Its Python bindings break after a board save or footprint
  removal in the same process; `hardware/sync_netlist.py` runs in two processes for that reason.
- Fetching and building outside code (e.g. cloning MicroPython) was blocked by the permission
  classifier; ask Palani first.

## Licences and credit

- ADC footprint geometry: derived from Jason Olshefsky's BatchPCB Gerbers (in
  `reference/jason-olshefsky-gerbers/`, as uploaded by Palani). Credit him if published.
- DP footprint (rev A only, still in `AdcBridge.pretty`): from jorticus/DPSwitch, CERN-OHL-S v2.

## Files

```
HANDOFF.md                      this file
README.md                       commands, wiring, firmware install
docs/DESIGN.md                  design write-up (rev B) with the research behind it
hardware/adc_bridge.py          schematic as code
hardware/netlib.py              netlist/ERC/BOM library
hardware/check_footprints.py    footprint + pad check against a KiCad library
hardware/sync_netlist.py        update the board from the netlist (KiCad's python3)
hardware/place.py               outline, holes, placement (KiCad's python3)
hardware/freeroute.py           Freerouting round trip + GND pours (KiCad's python3)
hardware/silk.py                silkscreen label placement (KiCad's python3)
hardware/adc_bridge.kicad_*     KiCad 10 project and board
hardware/footprints/            generators for the custom footprints
hardware/AdcBridge.pretty/      ADC_JAE_DV3R035N11_RA (+ rev A's DP footprint)
hardware/out/                   adc_bridge.net, bom.csv, connections.md (generated)
firmware/                       MicroPython: main, bridge, config, ddcci, edid, syncmeter
tests/                          pytest suite with a fake `machine` module
tools/edidtool.py               show / sanitize / fallback EDIDs on a PC
reference/                      Jason's Gerbers, footprint plot, DPSwitch footprint block, scripts
archive/rev-a/                  the full rev A design, docs and firmware
```
