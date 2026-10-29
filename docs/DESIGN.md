# ADC Bridge for the Apple Studio Display 17" CRT

Design notes for rev B, 27 Oct 2026. Rev A (custom DP-to-VGA chip, 4-layer board, factory
assembly) is archived in `archive/rev-a/`; its research is kept below because rev B relies on it.
The claude.ai project doc (https://claude.ai/artifact/7oonEhAUvvbB1XJtZAXULq) still describes
rev A. Where they disagree, this file and the code are current.

## Summary

Goal: run Palani's Studio Display 17" CRT (M7768, ADC connector) from a modern PC, cheaply, for
personal use.

The display is an analog VGA monitor behind a 35-pin ADC plug. It needs 24–28 V at up to 113 W,
analog RGB plus separate H/V sync, and a DDC/CI "power mode = on" command (VCP 0xD6 = 0x01)
before it shows a picture.

Rev B gets the analog video from a store-bought DisplayPort-to-VGA dongle. A small 2-layer,
hand-solderable board wires that VGA signal, a USB-C breakout and the 24 V brick to the ADC
receptacle. A Raspberry Pi Pico on the board switches the display's 24 V and sends the wake
command when it sees video, so no PC software is needed.

```
PC ── DP ──► DP-to-VGA cable (converter in plug) ──► VGA socket ─┬─ RGB, H/V sync, DDC ──► ADC ──► CRT
PC ── USB ─► USB-C breakout ─────────────────► header ─────┼─ USB D+/D− ──────────► ADC
24 V brick ─► DIN jack ─► terminal ─► fuse ─► P-FET switch ┴─ 24 V ───────────────► ADC
                                       │        ▲
                                       └ 5 V ─► Pico: sync sense, DDC wake (via BSS138s), power
```

| Problem | What rev B does |
| --- | --- |
| Display stays dark until something sends the wake command | Pico sends VCP 0xD6 = 0x01 itself when H sync is 78–83 kHz, five times, 2 s apart |
| Host tools give up because the display ignores the capability probe | Pico writes the raw packet and never probes |
| Modern PCs have no analog output | Off-the-shelf DP-to-VGA dongle |
| CRT idles at 35 W | Pico sends soft-off when sync stops and cuts 24 V after 30 min without sync or when the PC turns off |
| Earlier boards miswired USB | USB D+/D− to ADC 21/22, return on 23 |

What rev B gives up compared with rev A: no EDID clean-up (pick 1600×1200@65 or 1280×1024@75 on
the PC), no current-based wake confirmation, no inrush current sensing, and DDC shared with the
dongle.

## Research findings

### The ADC cable

ADC is a 30-pin + 5-coax "MicroCross" plug carrying single/dual-link TMDS, analog RGB, DDC, USB
1.1, a soft-power line and 25 V DC (rated 4 A, 100 W). The CRT uses only the analog half.
Pinout from Wikipedia and pinouts.ru, cross-checked against wiring that worked on a real M7768
(Applefritter thread) and against Jason Olshefsky's board copper.

| ADC pin | Signal | Used by the CRT | Board connection |
| --- | --- | --- | --- |
| 1, 2 | 25 V supply | Yes | Switched 24–28 V rail (VMON) |
| 11, 12 | 25 V return | Yes | GND |
| 3 | LED | Unclear | Sensed through a divider; DNP drive option |
| 9 / 19 | DDC data / clock | Yes | 5 V bus B, MCU master via PCA9306 |
| 10 | Vsync | Yes | RTD2166 VSYNC, 33 Ω series |
| C3 | Hsync | Yes | RTD2166 HSYNC, 33 Ω series |
| C4 / C2 / C1 | Red / green / blue | Yes | RTD2166 DAC, 75 Ω source termination |
| C5 | RGB and DDC return | Yes | Analog ground at the DAC |
| 13 | Soft power | Yes (button) | MCU input, 10 kΩ pull-up, clamped |
| 21 / 22 / 23 | USB D+ / D− / return | Yes | USB-C passthrough with ESD |
| 20, 6, 16, 26 | TMDS clock return and shields | No | GND |
| 4–5, 7–8, 14–15, 17–18, 24–25, 27–30 | TMDS pairs | No | Not connected |

Apple's own DVI-to-ADC adapter cannot drive this display: it carries no analog pins and its
supply is sized for LCDs.

### Power

Apple rates the display at 113 W maximum and 35 W in Energy Saver. The G4 supplies 28 V at 4 A
maximum on ADC; builders report working results at 24 V 5 A. At 24 V the 113 W peak is 4.7 A,
hence the 160 W brick (Mean Well GST160A24-R7B, 24 V 6.67 A, 4-pin DIN).

### The wake command

The display will not draw a picture until the host sets DDC/CI VCP 0xD6 (power mode) to 0x01 on
the analog DDC pins. Found in `ddcctl` source, confirmed with WinI2C's "Standby Test", then with
`monitorcontrol --set-power-mode on` on a modern AMD card through a DP-to-VGA dongle
(TinkerDifferent thread). 0x04 puts it into soft-off; 0, 2 and 3 do nothing.

Why people "don't get the wake command right":

- The display does not answer the DDC/CI capability probe, so tools that probe first (Twinkle
  Tray, ClickMonitorDDC, plain `ddcutil detect`) give up before sending anything.
- It only accepts VCP 0xD6 over I²C; brightness and geometry go over USB HID instead.

USB is not needed for the picture to come up, and the wake also works through a G4's DVI-A/VGA
port, so it is not ADC-specific.

### Timings

The tube is effectively fixed-frequency at about 80 kHz horizontal. Apple lists seven modes:
1600×1200@65, 1280×1024@75, 1056×792@96, 1024×768@99, 832×624@120, 800×600@125, 640×480@153. Any
mode near 80 kHz syncs, but only these seven have factory geometry. The two matching VESA modes
are 1600×1200@65 (175.5 MHz, 81.25 kHz) and 1280×1024@75 (135 MHz, 80.0 kHz), both inside the
RTD2166's 210 MHz DAC; the RTD2166 datasheet's own mode table lists both.

### What the service manual adds

Apple's Service Source manual (11 March 2003):

- Apple's bench setup was a 28 V DC brick with an "ADC to VGA/USB adapter board" — this project.
- The factory rework software powered the unit on and off over USB ("UUT ON" / "UUT OFF"), a
  second wake path whose protocol is not published.
- Leaving the unit in the rework "on" state causes higher sleep power and a degauss before the
  Mac starts, so the display keeps a power-state flag in EEPROM.

The display has an IVAD-style EEPROM holding geometry for seven timing formats ("Cab_1" to
"Cab_7"), and its EDID carries an ID that must match a "magic cookie" in that EEPROM — a reason
to cache and sanitise the display's own EDID rather than replace it.

### Known problems in earlier builds

- Jason Olshefsky's ADC board (the one most people copied) is passive; its author calls the
  result flaky, and a TinkerDifferent user found a ground wiring error on it.
- A green tint on several builds cleared when a Mac booted and sent colour settings over USB: a
  stored colour setting, not a wiring fault.
- A PowerBook and a G4 both shut down when the CRT was wired to their VGA ports; cause never
  found. Rev A isolated the host behind its DP bridge chip; in rev B the dongle sits in
  the same place (grounds are still shared).

### Interlaced 4K (the Found Tech video)

The video used an IBM P275 at 2880×2160i from an Intel iGPU (CRU, driver hunting) with an RTX
4080 Super rendering; NVIDIA and AMD can't output interlaced. On this monitor: about 71 fields/s
at 80 kHz; 2880 wide needs ~300 MHz, above the RTD2166 (210 MHz) and ANX9833 (270 MHz). The
realistic ceiling is about 1920–2048 × 2160i, if the iGPU outputs interlaced over DP, the RTD2166
passes interlaced (undocumented) and the CRT accepts the sync. Alternatives checked: ANX9833
(270 MHz, 2-lane, 6×6 QFN-48, hard to buy), Parade PS8611 (250 MHz, "not recommended for new
designs"). Rev A kept the RTD2166. In rev B, interlaced output depends on the dongle.

## Circuit (rev B)

Schematic as code: `hardware/adc_bridge.py`, 42 parts, all through-hole except two BSS138s
(SOT-23). Pin numbers are checked against the KiCad 10 symbols for the Pico, IRF4905, 2N7000,
BSS138 and TSR 1.

### Power

- **Input**: Mean Well GST160A24-R7B (24 V 6.67 A, DIN-4) into a panel-mount Kycon KPJX-PM-4S
  jack on the enclosure, 18 AWG to the J1 terminal block. R7B plug: +V on pins 1 and 4, −V on
  pins 2 and 3. Wire jack 1+4 → J1-1, 2+3 → J1-2.
- **Fuse**: 7.5 A car mini blade fuse in a Keystone 3568 holder. 220 µF 50 V bulk after it.
- **Display switch**: IRF4905 P-FET (TO-220, ~0.45 W at 4.7 A, no heatsink). 10 kΩ holds the
  gate at the source; a 2N7000 pulls it to VIN/2 through another 10 kΩ (Vgs about −12 V, 15 V
  zener clamp). A 1 kΩ + 330 nF Miller network ramps turn-on over roughly 10–20 ms. 100 kΩ keeps
  the 2N7000 off until the Pico drives GP9. A 1N5822 catches the cable's kickback at turn-off.
- **Pico supply**: TRACO TSR 1-2450 (24 → 5 V, 1 A) into the Pico's VSYS through a 1N5817, so the
  Pico's own USB can be plugged in at the same time (Pico datasheet, "Powering Pico").

### Video and DDC

- VGA socket (DE-15 female, right angle) straight to the ADC: R, G, B to coax C4, C2, C1; H sync
  to C3; V sync to pin 10; all grounds and RGB returns to ground and C5.
- DDC SDA/SCL (VGA 12/15) straight to ADC 9/19, so the PC reads the display's own EDID. The Pico
  joins the bus through two BSS138 level shifters (4.7 kΩ to 3.3 V and to 5 V). A 2N7000 is not
  used here: its gate threshold can reach 3 V, too close to 3.3 V.
- Sync copies for the Pico: 2.2 kΩ/3.3 kΩ dividers (5 V → 3 V) on H and V sync.
- Host +5 V (VGA pin 9): 10 kΩ/15 kΩ to GP26, so the Pico knows when the PC is on.
- RGB runs about 50 mm on 0.5 mm tracks over a ground pour; at these lengths the 75 Ω impedance
  of the trace matters little.

### USB

A USB-C breakout module (with data lines and 5.1 kΩ CC resistors) is wired to the 4-pin header
J3 (VBUS unused, D−, D+, GND) and on to ADC 22, 21 and 23. The display's hub is self-powered.

### Pico pins

| GPIO | Use |
| --- | --- |
| GP2 / GP3 | I2C1 SDA / SCL to the display DDC via BSS138s |
| GP7 | H sync (PWM slice 3 B edge counter) |
| GP8 | V sync |
| GP9 | 24 V to the display (high = on) |
| GP11 | Display front button (ADC 13), active low |
| GP13 / GP14 | Green / amber LED |
| GP15 | On-board WAKE button |
| GP26 / GP27 | Host +5 V / VIN (ADC) |

### ADC footprint

`hardware/AdcBridge.pretty/ADC_JAE_DV3R035N11_RA`, derived from Jason Olshefsky's BatchPCB
Gerbers (`reference/jason-olshefsky-gerbers/`) by `hardware/footprints/gen_adc_footprint.py`,
which checks every hole against his drill file. Its dashed Dwgs.User line is the board edge.

## Firmware

MicroPython in `firmware/`, run on stock MicroPython for the Raspberry Pi Pico (REPL on the
Pico's USB). Twenty tests in `tests/` run the same code against a simulated board under CPython.

### The wake packet

I2C write to 0x37: `51 84 03 D6 00 01 6F` (source 0x51, length 4, Set VCP, code 0xD6, value
0x0001, XOR checksum including the 0x6E destination byte). Soft-off: `51 84 03 D6 00 04 6A`.
Never send a capability or Get VCP request first.

### Behaviour

- 24 V on when host +5 V appears, when any sync shows up while off, or on a button press.
- In-window H sync (78–83 kHz): wait 2 s after power-up, then send the wake packet five times,
  2 s apart. No ACK at all → FAULT, retry after 30 s.
- Sync gone for 2 s: soft-off once; sync back: wake again.
- No sync for 30 min, or host +5 V gone for 3 s: cut 24 V.
- Short press of either button toggles the display. States: OFF, SETTLING, STANDBY, WAKING,
  ACTIVE, HELD_OFF, FAULT.
- LEDs: green solid = on and woken, brief blink in standby; amber blinks while waking,
  double-blinks for an out-of-range mode, fast flash on fault.

`bridge.status()` at the REPL prints the state, sync rates, VIN and host +5 V. `bridge.show_edid()`
reads the display's EDID over DDC. `tools/edidtool.py` can turn it into a cleaned-up EDID for a
PC-side override (CRU on Windows, `drm.edid_firmware` on Linux) if the PC picks bad modes.

## Layout and ordering

KiCad 10 project `hardware/adc_bridge.kicad_pro`, 2 layers, 1.6 mm, 89 × 65 mm with an M3 hole
in each corner. After a schematic change: `uv run hardware/adc_bridge.py`, then, with KiCad's
Python and the PCB editor closed, `python3 hardware/sync_netlist.py`, `python3 hardware/place.py`, `python3 hardware/freeroute.py`, `python3 hardware/silk.py`. Design rules are PCBWay's published limits;
the net classes route at 0.16 mm clearance (0.3 mm for 24 V) so Freerouting's rounding stays
inside them.

Placement follows the signal: 24 V terminal and VGA socket on the back edge with the Pico's USB
port beside them, the ADC receptacle alone on the front edge. The 24 V parts run down the left
side to ADC pins 1/2. A strip between the VGA socket and the ADC coax pins is kept clear for the
video, sync and DDC traces. The 5 V module and level shifters sit between that strip and the
Pico; the dividers sit to the Pico's right.

Routing: Freerouting 2.2.4 (AUR `freerouting-bin`, run from its command line by
`hardware/freeroute.py`). Widths from the net classes: 24 V 1.5 mm (0.3 mm clearance), GND and
supplies 0.5 mm, RGB 0.5 mm, USB 0.3 mm, the rest 0.2 mm. GND pours on both layers with
stitching vias. One link Freerouting can't make with this placement (VGA pin 12 to the DDC
data net, boxed in on the bottom layer) is laid as a locked top-layer track first; see `FIXES`
in `freeroute.py`. The display's current path (J1 → fuse → Q1 → ADC pins 1/2, 4.7 A peak) is
routed at 1.5 mm, then poured over 2.5 mm wide (IPC-2221: 4.7 A, 10 °C rise, 1 oz outer copper);
see `HIGH_CURRENT` in `freeroute.py`. Routing every 24 V track at 2.5 mm left five connections
unrouted. The pour keeps 0.3 mm clearance, so it narrows where it has no room: the narrowest
spot is 2.1 mm, a few millimetres where VMON passes R1's pad. The branches to C1, C2, D1, R1,
U1 and R6 carry little current and stay 1.5 mm. `freeroute.py` prints any spot under 2.5 mm.
Still check the switch and fuse area by hand at bring-up (step 4).

DRC: no errors, every pin connected. Remaining notices: four GND pins (VGA 5, ADC C5, C3, U1)
get fewer than two thermal spokes from the pour (they are also joined by GND tracks); two labels
touch part outlines (C3 on U1, D3's "K"); the ADC receptacle and terminal block outlines overhang
the board edge by design.

Order: any 2-layer service (JLCPCB, PCBWay), 1.6 mm, HASL is fine. Hand-solder everything; the
two BSS138s first.

Parts bought separately: DP-male-to-VGA-male converter cable (bought 29 Oct 2026; plugs straight
into J2). 1600×1200@65 needs a 175.5 MHz pixel clock, which its listing doesn't confirm;
1280×1024@75 (135 MHz) works on nearly any. If the cable can't do 1600×1200, the Delock 62967
dongle (ANX9847, rated 270 MHz) plus a VGA male-to-male cable can. Also: USB-C breakout with data lines; Raspberry
Pi Pico (or a pin-compatible USB-C Pico board) and 2×20 headers; mini blade fuse; the brick,
DIN jack and 18 AWG wire.

## Bring-up

Connect the CRT only at step 5.

1. Bare board: VIN, 5 V and 3.3 V not shorted to ground.
2. Without the Pico: 24 V from a bench supply at 0.5 A. 5.0 V at the TSR output, nothing on ADC 1/2.
3. Fit the Pico, flash stock MicroPython, copy `firmware/*.py` (`mpremote cp firmware/*.py :`),
   set `USE_WATCHDOG = False`. `bridge.status()` shows VIN ≈ 24 V.
4. 10 Ω 50 W load on ADC 1/2, toggle the display on: 24 V ramps in ~10–20 ms.
5. Dongle and CRT connected, PC set to 1600×1200@65 or 1280×1024@75: the Pico sees ~80 kHz,
   sends the wake, the tube lights.
6. Press the display's front button; check `bridge.status()` sees ADC pin 13.
7. `lsusb` shows the display's hub and HID; ddcutil reaches them over USB.

## Open items

- The DP-to-VGA cable: confirm it outputs 1600×1200@65 and passes the EDID read (the Pico sends
  the wake itself, so passing DDC writes is a bonus). Test before building.
- Whether the dongle keeps sync going while the CRT is unpowered (its EDID unreadable). If not,
  after a 30-minute power cut the display comes back with the PC's +5 V cycling or a button.
- ADC pin 3 (LED) is unconnected in rev B.
- Interlaced modes depend on the dongle; untested.

## References

- Apple Display Connector — https://en.wikipedia.org/wiki/Apple_Display_Connector
- ADC pinout — https://pinouts.ru/Video/apple_adc.shtml
- Apple Studio Display 17 (ADC) tech specs — https://support.apple.com/en-kz/112524
- Service Source manual — https://archive.org/download/studio17adc/studio17adc.pdf
- TinkerDifferent M7768 thread — https://tinkerdifferent.com/threads/help-needed-my-work-on-an-apple-studio-display-m7768-the-transparent-adc-crt.2184/ (page-2: VCP 0xD6 confirmed; page-3: I²C answers only D6)
- Applefritter: hacking the DVI to ADC converter — https://www.applefritter.com/node/4008
- Jason Olshefsky ADC adapter board — https://jasondoesitall.com/adc/
- TinkerDifferent ground error on that board — https://tinkerdifferent.com/threads/anyone-interested-in-vga-dvi-to-adc-adapter.1908/post-23891
- RTD2166-CG brief (LCSC) — https://wmsc.lcsc.com/wmsc/upload/file/pdf/v2/lcsc/2207051802_Realtek-Semicon-RTD2166-CG_C2891522.pdf
- RTD2166 at LCSC — https://www.lcsc.com/product-detail/Pre-ordered-Chips_Realtek-Semicon_C2891522.html
- Rockchip RK3568 hardware design repo (NVR demo sheet 28, RTD2166 datasheet) — https://github.com/hqnicolas/RK3568-hardware-design
- PCA9306 datasheet — https://www.ti.com/document-viewer/lit/html/SCPS178C
- INA139/INA169 datasheet — https://www.ti.com/lit/gpn/ina169
- AOD4185 datasheet — https://www.aosmd.com/pdfs/datasheet/AOD4185.pdf
- TI DP141 EVM schematic (DP sink pin order) — https://e2e.ti.com/cfs-file/__key/communityserver-discussions-components-files/138/INT029A_5F00_schematic.pdf
- Mean Well GST160A spec — https://www.meanwell.com/Upload/PDF/GST160A/GST160A-SPEC.PDF
- GST160A24-R7B at Jameco — https://www.jameco.com/z/GST160A24-R7B-MEAN-WELL-MEAN-WELL-GST160A24-R7B-160W-24V-Industrial-Desktop-Power-Supply-with-DIN-4-Connector_2226450.html
- Kycon KPJX-PM-4S — https://digikey.cn/en/products/detail/kycon-inc/KPJX-PM-4S/9990081
- Littelfuse 452/454 datasheet — https://littelfuse.com/%7E/media/electronics/datasheets/fuses/littelfuse_fuse_452_454_datasheet.pdf.pdf
- jorticus/DPSwitch — https://github.com/jorticus/DPSwitch
- TRACO TSR 1 — https://www.tme.eu/html/EN/converter-dc-dc-traco-power/ramka_14978_EN_pelny.html
- monitorcontrol CLI — https://monitorcontrol.readthedocs.io/en/stable/cli.html
- Analogix ANX9833 brief — https://www.analogix.com/system/files/ANX9833_product_brief_1.pdf
- Parade PS8611 — https://www.paradetech.com/?p=139
- Apple Studio 17 ADC GUI (geometry over USB) — https://github.com/mega-calibrator/GUI-for-apple-studio-17-ADC
- ddcutil USB monitors — https://www.ddcutil.com/usb/
- Raspberry Pi Pico datasheet (powering, pinout) — https://datasheets.raspberrypi.com/pico/pico-datasheet.pdf
- Keystone 3568 mini blade fuse holder — http://www.keyelco.com/product-pdf.cfm?p=306
