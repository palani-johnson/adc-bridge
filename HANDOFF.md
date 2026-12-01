# Handoff: ADC bridge, Rev A (updated 27 Oct 2026, after placement)

Read this first in a new session. It says where the project stands, what was decided and why,
and what to do next. `docs/DESIGN.md` is the full design write-up; `README.md` has the commands.

## The project in one paragraph

A PCB (to be made and assembled at PCBWay) that lets Palani's Apple Studio Display 17" CRT
(M7768, transparent case, ADC connector) run from a modern PC. Inputs (the only three): DisplayPort, USB-C and a
24 V brick (Mean Well GST160A24-R7B). Output: a female ADC receptacle (JAE DV3R035N11; Palani
owns four, from Surplus Sales). A Realtek RTD2166 converts DP to analog RGB; an RP2040 running
MicroPython powers the display, sends the DDC/CI wake command (VCP 0xD6 = 0x01, written blind to
I²C 0x37), serves a sanitised EDID from an EEPROM, and cuts power after long idle. The goal is to
do better than earlier passive adapters, which left the display half-working or never woke it.

## Working with Palani

- Shell: Nushell. Python: uv, 2-space indentation. Personal machine: CachyOS KDE (Wayland); work
  machine: macOS.
- Wants precise, sourced answers; search before asserting. Say "I don't know / couldn't find
  it" rather than offering a near miss. Anchor new concepts to familiar ones.
- When talking about software, state the version or version range.
- New to PCB layout and ordering; explain steps concretely.
- The claude.ai project "Apple ADC Connector converter" holds the live design doc
  (https://claude.ai/artifact/7oonEhAUvvbB1XJtZAXULq) and a README copy
  (`claude/adc-bridge-README.md`). Update the doc when decisions change.

## Status

Done:

- Research: ADC pinout, wake command, timings, service manual, earlier builds' failures, the
  interlaced-4K video (analysed; realistic ceiling ~1920×2160i, untested).
- Schematic as code: `hardware/adc_bridge.py`, 153 parts, 102 nets, ERC clean. Generated netlist,
  BOM and connection list in `hardware/out/`.
- Footprints: every part checked against the KiCad 10.0.5 library (`check_footprints.py`, 0
  problems). Two custom footprints in `hardware/AdcBridge.pretty`, each from a generator script
  that self-checks against its source.
- IC pinouts written from memory were checked against KiCad 10 symbols (RP2040, W25Q16, 24LC02,
  74LVC2G17, USBLC6, SRV05-4, BAT54S, PC817, 2N7002, TSR 1, INA139, PCA9306): all match.
- Firmware: state machine, wake, EDID sanitiser with experimental-mode switches, 17 tests pass.
- Every item that had to be settled before ordering is closed (table in `docs/DESIGN.md`).

- KiCad project `hardware/adc_bridge.kicad_pro` (KiCad 10.0.7 installed locally): 4 layers
  (In1 = GND, In2 = PWR), 1.6 mm; PCBWay design rules; net classes Power24 (3 mm), Power
  (0.4 mm), DP / USB / RGB (default widths until the stackup is known).
- Placement done by `hardware/place.py`: 90 × 75 mm, inputs (24 V, USB-C, DP) on the back edge,
  ADC alone on the front edge. DRC clean apart from silkscreen label overlaps.
- `hardware/sync_netlist.py` updates the board from the netlist without the GUI.

Not done (in order):

1. **Routing.** Get PCBWay's 4-layer 1.6 mm stackup first, then set DP (100 Ω diff), USB (90 Ω
   diff) and RGB (75 Ω) widths. Suggested order: GND/PWR planes, 24 V path, DP, RGB, the rest.
2. Silkscreen tidy, DRC, 1:1 paper test fit of the ADC footprint against a real connector.
3. Export Gerbers, drill, BOM and CPL (PCBWay's KiCad plugin does all four).
4. PCBWay quote and order (4 layers, 1.6 mm, ENIG, impedance control; consign ADC receptacles,
   and the RTD2166 if PCBWay can't source it).
5. Off-board parts: Mean Well GST160A24-R7B, C13 cord, Kycon KPJX-PM-4S panel jack, 18 AWG
   wire, DP and USB-C cables, Raspberry Pi Debug Probe, enclosure.
6. Test-build the firmware (`bash tools/build_firmware.sh`; needs arm-none-eabi-gcc), then bring-up.

## Next session: suggested first steps

1. Check everything still runs:
   ```nu
   uv run hardware/adc_bridge.py                 # 153 parts, 102 nets, 0 errors
   uv run hardware/check_footprints.py           # needs KiCad 10 at /usr/share/kicad/footprints
   uv run --with pytest pytest -q tests          # 17 passed
   ```
2. After any schematic change: `python3 hardware/sync_netlist.py` then `python3 hardware/place.py`
   (KiCad's own Python, PCB editor closed). `place.py` starts over, so hand moves in KiCad are
   lost unless copied into it.
3. Routing as above.

Palani may want help routing, or may route and ask for a review. Offer both.

## Decisions and why (do not re-litigate without new evidence)

| Decision | Why | Source |
| --- | --- | --- |
| Wake = Set VCP 0xD6 = 1, no capability probe first | Display ignores the probe; only D6 works over I²C | TinkerDifferent M7768 thread, ddcctl, WinI2C |
| Wake only when HSYNC is 78–83 kHz; confirm by ≥0.6 A current rise | Fixed-frequency tube; current rise is an independent confirmation | Apple specs; design choice |
| RTD2166 bridge | LCSC stock, no crystal/flash, 1600×1200@65 in its own mode table | RTD2166 datasheet; LCSC |
| Straps: POL2 up, POL1 down, LDO_RSTB up (4.7 kΩ) | Copied from a working Rockchip reference; Realtek docs don't define them | RK3568 NVR demo V1.2 sheet 28 |
| DAC 75 Ω to ground, no 2 pF/ferrite filter | Reference uses 75 Ω; filter dropped to keep bandwidth (0 Ω link marks where it would go) | Same sheet |
| Power plug: pins 1,4 = +V, 2,3 = −V | **Earlier assumption (1–2 = −) was wrong** | Mean Well GST160A spec (two copies agree) |
| Panel-mount KPJX-PM-4S + Phoenix MKDS terminal block instead of PCB-mount KPJX-4S | Kycon PCB drawing could not be read reliably; panel mount also takes cable strain off the board | Digikey listing (panel mount, solder, 7.5 A, 48 V) |
| DP jack Molex 47272-0001 | Footprint available from a built design | jorticus/DPSwitch (CERN-OHL-S v2) |
| Fuse Littelfuse 0452007.MRL | 7 A Slo-Blo, 75 V; KiCad NANO2 footprint matches its datasheet pads | Littelfuse 452/454 datasheet |
| KiCad 10 | KiCad 7 names USB shield pads "5"/"S1"; KiCad 10 uses "SH" (design uses "SH") | Ubuntu kicad-footprints 7.0.11 vs 10.0.5 |
| One USB-C input, straight to the display; no USB-B, RP2040 not on USB | Palani: only three inputs (DP, USB-C, power); firmware over SWD/UART headers chosen over a hub or USB switch | 27 Oct 2026 |
| Keep the DIN-4 brick (GST160A24-R7B), not a 24 V 5 A barrel brick | Barrel jacks top out at 5 A against a 4.7 A peak (113 W); the barrel option (~$30) was offered and Palani chose to keep the headroom | 27 Oct 2026 |
| Board flows back to front: inputs on the back edge, ADC alone on the front | Palani: "this is just a converter" | 27 Oct 2026 |
| Interlaced/extra modes are firmware switches, default off | Palani: "if it's a firmware change we can add that's ok" | `firmware/config.py` |

## Open items (none block ordering)

- ADC pin 3 (LED) direction: sensed by a divider; DNP 1 kΩ drive option. Measure at bring-up.
- Display inrush / input capacitance: watch at bring-up; 330 nF Miller cap sets the ramp.
- Wake current threshold: learned at boot; override `I_ON_THRESHOLD_A` if needed.
- Whether the RTD2166 passes interlaced video: test with the 1920×2160i example from an Intel iGPU.
- USB "UUT ON" wake path from the service manual: unused, protocol unknown.

## Environment notes from the previous (cloud) session

- The GitHub mirror `KiCad/kicad-footprints` is frozen at 2020; current libraries come from
  GitLab or distro packages. Ubuntu's archive has `kicad-footprints_10.0.5-1_all.deb` and
  `kicad-symbols_10.0.5-1_all.deb` (useful for checks without installing KiCad).
- `reference/scripts/symcheck.py` compares the design's pins with a KiCad symbols folder:
  `python3 reference/scripts/symcheck.py /usr/share/kicad/symbols hardware MCU_RaspberryPi:RP2040 ...`
- `reference/scripts/trace.py` traces copper connectivity in Jason's Gerbers (needs shapely);
  that's how the ADC pin map was derived.
- Mean Well, Kycon and some datasheet sites were not reachable from the cloud shell; WebFetch
  text extraction of drawings was unreliable. On a local machine, open the PDFs directly.

## Licences and credit

- ADC footprint geometry: derived from Jason Olshefsky's BatchPCB Gerbers (in
  `reference/jason-olshefsky-gerbers/`, as uploaded by Palani). Credit him if published.
- DP footprint: from jorticus/DPSwitch, CERN-OHL-S v2 (a reciprocal licence). Fine for a personal
  board; check its terms before publishing this design.

## What's in this zip

```
HANDOFF.md                      this file
README.md                       commands, footprint library notes, firmware install
docs/DESIGN.md                  full design write-up (snapshot of the live doc)
hardware/adc_bridge.py          schematic as code
hardware/netlib.py              netlist/ERC/BOM library
hardware/check_footprints.py    footprint + pad check against a KiCad library
hardware/sync_netlist.py        update the board from the netlist (KiCad's python3)
hardware/place.py               outline, holes, placement (KiCad's python3)
hardware/adc_bridge.kicad_*     KiCad 10 project and board
hardware/footprints/            generators for the two custom footprints
hardware/AdcBridge.pretty/      ADC_JAE_DV3R035N11_RA, DisplayPort_Molex_47272-0001_Horizontal
hardware/out/                   adc_bridge.net, bom.csv, connections.md (generated)
firmware/                       MicroPython: main, bridge, config, ddcci, edid, syncmeter
tests/                          pytest suite with a fake `machine` module
tools/edidtool.py               show / sanitize / fallback EDIDs on a PC
reference/                      Jason's Gerbers, footprint plot, DPSwitch footprint block, scripts
```
