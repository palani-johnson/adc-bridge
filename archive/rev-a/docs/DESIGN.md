# ADC-to-DisplayPort Bridge for the Apple Studio Display 17" CRT

Snapshot of the design doc as of 27 Oct 2026. The live copy is the "ADC-to-DisplayPort Bridge
for the Apple Studio Display 17" CRT" doc in the claude.ai project "Apple ADC Connector
converter" (https://claude.ai/artifact/7oonEhAUvvbB1XJtZAXULq). If the two disagree, the code
in this repo is the source of truth for values, and the live doc for prose.

## Summary

The board takes DisplayPort, USB-C and a 24 V brick (its only three inputs) and drives the 17" Studio Display CRT
(M7768) through its ADC cable. An RP2040 wakes the display on its own, so no host software or
old Mac is needed.

The display is an analog VGA monitor behind a 35-pin ADC plug. It needs 24–28 V at up to 113 W,
analog RGB plus separate H/V sync, and a DDC/CI "power mode = on" command (VCP 0xD6 = 0x01)
before it shows a picture. Earlier adapters were passive wiring; this board fixes the failures
people reported with them.

| Failure seen with earlier adapters | What this board does |
| --- | --- |
| Display stays dark until a G4/G5 Mac or WinI2C sends the wake command | MCU sends DDC/CI Set VCP 0xD6 = 0x01 itself whenever valid sync appears, and retries until it sees the display draw power |
| Host tools refuse to talk because the display ignores the DDC/CI capability probe | MCU writes the raw packet; it never depends on the display answering a probe |
| Host picks a mode the CRT cannot sync (it only runs at about 80 kHz horizontal) | MCU serves a sanitised EDID from its own EEPROM that lists only 78–83 kHz modes, even while the CRT is unpowered |
| Modern PCs have no analog output; cheap dongles mangle DDC | On-board DP-to-VGA bridge (Realtek RTD2166, 210 MHz DAC) with the DDC under MCU control |
| 24 V 5 A bricks run hot or brown out; no inrush control | 160 W brick, reverse-polarity FET, fused input, soft-start high-side switch and current sense |
| CRT idles at 35 W forever because nothing turns it off | MCU cuts the 24 V rail after a configurable time with no video |
| USB wired to the wrong pins on some boards; front power button does nothing | USB D+/D− on ADC pins 21/22 with ESD; ADC pin 13 button read by the MCU and optionally relayed to the PC power header |

Deliverables: a generated KiCad netlist and BOM, two custom footprints, MicroPython firmware with
tests, and an EDID tool. The PCB still has to be placed and routed in KiCad before ordering.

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
  found. This board isolates the host behind the DP bridge.

### Interlaced 4K (the Found Tech video)

The video used an IBM P275 at 2880×2160i from an Intel iGPU (CRU, driver hunting) with an RTX
4080 Super rendering; NVIDIA and AMD can't output interlaced. On this monitor: about 71 fields/s
at 80 kHz; 2880 wide needs ~300 MHz, above the RTD2166 (210 MHz) and ANX9833 (270 MHz). The
realistic ceiling is about 1920–2048 × 2160i, if the iGPU outputs interlaced over DP, the RTD2166
passes interlaced (undocumented) and the CRT accepts the sync. Alternatives checked: ANX9833
(270 MHz, 2-lane, 6×6 QFN-48, hard to buy), Parade PS8611 (250 MHz, "not recommended for new
designs"). Kept the RTD2166; firmware allows experiments (see Firmware).

## Architecture

Video and control are split: the RTD2166 converts DisplayPort to analog RGB and sync, while the
RP2040 alone decides when the display gets 24 V, when it is woken, and which EDID the host sees.

```
DP in ──► RTD2166 ──► RGB + H/V sync ─────────────────────────► ADC receptacle ──► CRT
            │ DDC (bus A, 3.3 V)                                      ▲   ▲   ▲
            ▼                                                         │   │   │
        24LC02B EDID ◄── RP2040 I2C0                                  │   │   │
                         RP2040 I2C1 ── PCA9306 ── DDC bus B (5 V) ───┘   │   │
24 V in ── fuse ── Q1 rev-pol ── Q2 soft-start switch ── shunt/INA139 ────┘   │
USB-C in ── USBLC6 ───────────────────────────────────────────────────────────┘
```

The host never touches the display's DDC pins directly. It reads the EEPROM copy through the
RTD2166, and only the RP2040 writes the wake command on the display side.

Design choices:

- **RTD2166**: stocked at LCSC, no crystal or flash, both 80 kHz VESA modes inside its DAC range.
- **An MCU rather than passive wiring**: wake, range check, EDID cleanup and power cut-off all
  need logic.
- **One USB port, no hub**: the USB-C input goes straight to the display, whose own hub sits on
  the line unchanged. The RP2040 is not on USB; its firmware goes in over the SWD and UART
  headers (Palani, 27 Oct 2026: three inputs only, no USB-B). A hub for the RP2040 is a rev-B
  option.
- **24 V brick, not USB-C PD**: separate power was asked for; a 160 W DIN-4 brick is cheap and
  proven at this load.

## Circuit

The schematic is code in `hardware/adc_bridge.py`: 160 parts, 108 nets, ERC clean. Running it
writes a KiCad netlist, a BOM and a per-net review list.

### Power input

| Function | Parts | Notes |
| --- | --- | --- |
| Input | Panel-mount Kycon KPJX-PM-4S power DIN jack, 18 AWG to a Phoenix MKDS 1,5/2 terminal block (J1) | Mates the GST160A24-R7B plug. R7B plug: +V on pins 1 and 4, −V on pins 2 and 3; −V tied to mains earth. Wire jack 1+4 → J1-1, 2+3 → J1-2 |
| Fuse | Littelfuse 0452007.MRL, NANO2 Slo-Blo 7 A | 75 V, 50 A @ 60 VDC; KiCad NANO2 footprint matches the 452 datasheet. Alt: Bel 0680L7000-01 (2410) |
| Reverse polarity | AOD4185 P-FET (−40 V, 15 mΩ), gate to GND via 47 kΩ, 15 V Zener S–G | A reversed brick leaves it off |
| Surge | SMBJ30A TVS, 220 µF/50 V electrolytic, 10 µF/50 V ceramic | |
| Logic rails | TRACO TSR 1-2450 (5 V) and TSR 1-2433 (3.3 V), 1 A, 36 V max in | Modules avoid buck layout risk |
| VIN monitor | 100 kΩ / 10 kΩ to RP2040 ADC | 28 V reads 2.55 V |

### Display power switch

A second AOD4185 switches 24 V to ADC pins 1 and 2. A 2N7002 pulls its gate through 47 kΩ
against a 47 kΩ pull-up, 12 V Zener limiting Vgs. 330 nF gate-drain plus 1 kΩ slows turn-on to
~20 ms (inrush ~3 A if the display has ~2,200 µF; actual value unknown). 10 mΩ 2512 shunt →
INA139 with 49.9 kΩ load = 0.5 V/A to the MCU. SS54 catches negative spikes on switch-off.

### ADC receptacle

All 35 contacts in the netlist; TMDS pins no-connect, TMDS shields and pin 20 to ground. C5
reaches ground through a 0 Ω link to star under the DAC. SRV05-4 protects DDC, soft power and
the LED pin. Soft power: 4.7 kΩ series, 10 kΩ pull-up, BAT54S clamp. Pin 3: 10 kΩ/20 kΩ divider,
plus a DNP 1 kΩ from 5 V to drive it if testing shows the display expects that.

### DisplayPort input and RTD2166

- Molex 47272-0001 sink-side receptacle: lane 0 on pins 12/10, lane 1 on 9/7, AUX on 15/17, HPD
  on 18. Lanes 2/3 unused. CONFIG1/2 to ground through 1 MΩ. Footprint from jorticus/DPSwitch.
- 100 nF 0201 AC coupling on both lanes and AUX; 1 MΩ AUX+ pull-up and AUX− pull-down.
- HPD from the RTD2166 through 1 kΩ with a 100 kΩ pull-down; a 2N7002 lets the MCU force it low
  so the source re-reads EDID.
- RTD2166-CG (LCSC C2891522), QFN-32 4×4: embedded oscillator, 1.2 V LDO and EDID fallback — no
  crystal, flash or external 1.2 V. Analog 3.3 V and DAC supply behind a 600 Ω ferrite. 1.2 V
  pins (LDO output): 2 × 100 nF + 4.7 µF.
- HVSYNC_PWR at 5 V, sync through 33 Ω to ADC C3 and pin 10; 74LVC2G17 buffers both to 3.3 V
  for the MCU.
- DAC outputs: 75 Ω 1 % to ground (as the reference) and a 0 Ω series link. The reference's
  2 pF + ferrite + 2 pF filter is left out to keep bandwidth; the 0 Ω link is where it could go.
- Straps from Rockchip's RK3568 NVR demo (V1.2, sheet 28 "VO-VGA Output (RTD2166)"): POL2
  4.7 kΩ up, POL1 4.7 kΩ down, LDO_RSTB 4.7 kΩ up. EXT_CLK_IN and EXT1.2V_CTRL open, GPI1–3 to
  test points. Opposite pulls footprinted, not fitted.

### DDC buses and EDID

- **Bus A, 3.3 V**: RTD2166 DDC master, 24LC02B at 0x50 holding the EDID the host sees, RP2040
  I2C0. 2.2 kΩ pull-ups. EEPROM WP held high by 10 kΩ; only the MCU lowers it.
- **Bus B, 5 V**: display DDC on ADC 9/19 with 4.7 kΩ to 5 V, reached by RP2040 I2C1 through a
  PCA9306 (VREF2/EN biased by 200 kΩ from 5 V, per the TI datasheet).

The RTD2166 SMBus slave pins idle high through 4.7 kΩ and can join bus A via two DNP 0 Ω links.

### ADC footprint

JAE DV3R035N11 (Surplus Sales) footprint from Jason Olshefsky's BatchPCB Gerbers; the generator
checks all 40 holes against his drill file.

| Feature | Position from pin 1 | Hole |
| --- | --- | --- |
| Pins 1–10, 11–20, 21–30 | Three rows, 1.905 mm pitch and row spacing | 0.9 mm, 1.2 mm pad |
| C1–C4 (blue, green, H sync, red) | 2 × 2 square, 2.54 mm apart, from 20.32 mm along the row | 0.7 mm |
| C5 return blade | Two tails above and below that square | 0.7 mm, ground |
| Shell tabs | 6.22 mm before pin 1 and 29.08 mm after, 2.79 mm toward the edge | 1.7 mm plated, ground |
| Locating pegs | Under pin 1 and under C2, 7.24 mm toward the edge | 2.0 mm NPTH |
| Board edge | 9.78 mm from the pin 1 row | Connector face flush |

Pin map traced from his copper: ADC 9/19/10 → VGA 12/15/14; C4/C2/C1/C3 → VGA 1/2/3/13; pins 1/2
→ power jack centre; 6/16/20/23/26 and both C5 tails ground. His board never ties ADC 11/12 (25 V
return) to signal ground; this board does, as the Power Mac does.

### USB

USB-C (GCT USB4105, 5.1 kΩ on each CC, so it is a USB 2.0 device port) straight to ADC
21/22/23 with a USBLC6-2SC6. The display's hub is self-powered, so host VBUS is only sensed
(10 kΩ/15 kΩ). The RP2040's USB_DP/USB_DM are not connected and its firmware leaves USB off;
USB_VDD stays on 3.3 V because the RP2040 datasheet (section 2.9.4) says it "should not be left
unconnected". The datasheet gives no rule for unused USB_DP/USB_DM.

### Controller

RP2040, 12 MHz ABM8-272-T3 (15 pF, 1 kΩ on XOUT), W25Q16JVSNIQ, RESET and WAKE buttons (no BOOTSEL: USB boot needs USB).

| GPIO | Function | GPIO | Function |
| --- | --- | --- | --- |
| 0 / 1 | UART TX / RX | 10 | Force DP HPD low |
| 2 / 3 | I2C1 display DDC | 11 | Display power button (ADC 13) |
| 4 / 5 | I2C0 EDID EEPROM bus | 12 | PC power-switch opto (PC817) |
| 6 | EEPROM write enable | 13 / 14 | Green / amber LEDs |
| 7 | HSYNC (PWM slice 3 B counter) | 15 | WAKE button |
| 8 | VSYNC | 16–19 | Expansion header |
| 9 | Display 24 V enable | 26–29 | ADC: LED pin, VIN, host VBUS, current |

## Firmware

MicroPython in `firmware/`. Seventeen tests in `tests/` run the same code against a simulated
board under CPython.

### The wake packet

I2C write to 0x37 on bus B: `51 84 03 D6 00 01 6F` (source 0x51, length 4, Set VCP, code 0xD6,
value 0x0001, XOR checksum including the 0x6E destination byte). Soft-off: `51 84 03 D6 00 04 6A`.
Never send a capability or Get VCP request first.

### Sequence

1. **Boot**: apply 24 V, wait 2 s, wait up to 12 s for 0x50 to ACK, read/sanitise/store EDID if
   it differs. Record standby current.
2. **Sync appears**: HSYNC edge count every 100 ms; >10 kHz = video present.
3. **Range check**: wake only if HSYNC is 78–83 kHz; else amber double-blink, nothing sent.
4. **Wake**: send packet, wait 1.5 s, confirm current rose ≥0.6 A over standby (or pin 3 high).
   Up to five retries, 2 s apart.
5. **Host sleeps**: after 2 s without sync the display drops to its own standby; re-wake when
   sync returns.
6. **Long idle**: after 30 min without sync, soft-off and cut 24 V. Sync returning repeats 3–4.

States: OFF → SETTLING → WAKING → ACTIVE, plus NO_SIGNAL, HELD_OFF, FAULT.

### EDID handling

- Established timings: all cleared except 1280×1024@75.
- Standard timings: only 1600×1200@65 and 1280×1024@75.
- Detailed timings: kept only if 78–83 kHz and ≤ PCLK_MAX_MHZ; first survivor is preferred.
- Range limits rewritten (60–160 Hz V, 78–83 kHz H, PCLK_MAX_MHZ). Extension blocks dropped.
- No usable EDID → built-in fallback with the two VESA modes. Writes happen with HPD held low.

### Experimental modes (`firmware/config.py`)

- `ALLOW_INTERLACED` (default False): keep interlaced timings inside the H window.
- `PCLK_MAX_MHZ` (default 180; 205 practical top).
- `EXTRA_MODES`: up to two extra DTDs after the preferred mode. Commented examples:
  1440×1080@71 (151.6 MHz) and 1920×2160i@71 fields (202 MHz, 80.0 kHz).

`tools/edidtool.py` reads the same config. Hosts can also add modes without the EDID (xrandr on
X11, `drm.edid_firmware` on Wayland).

### Buttons and LEDs

| Input | Short press | Long press |
| --- | --- | --- |
| Display power button (ADC 13) | Toggle display (soft-off / wake) | ≥ 2 s: pulse PC power opto 300 ms |
| On-board WAKE | Force a new wake attempt | ≥ 5 s: re-learn EDID |

Green solid = active, brief blink in standby. Amber blinks while waking, double-blinks for an
unsupported mode, fast flash on fault (retry every 30 s). Geometry/brightness/colour stay on the
display's USB HID (ddcutil over USB on Linux; mega-calibrator GUI on Windows).

## Layout and ordering

Four layers (In1 = GND, In2 = PWR), 1.6 mm. KiCad 10; the project is
`hardware/adc_bridge.kicad_pro` with `AdcBridge.pretty` in its footprint table. After a schematic
change: `uv run hardware/adc_bridge.py`, then `python3 hardware/sync_netlist.py` (or File →
Import → Netlist), then `python3 hardware/place.py`. Design rules are PCBWay's published 4-layer
limits (0.15 mm clearance, 0.127 mm track, 0.2 mm drill, 0.3 mm copper to edge).

| Net group | Requirement |
| --- | --- |
| DP lanes 0/1 and AUX | 100 Ω differential, skew < 0.1 mm, no stubs, AC caps by the connector, solid ground, ≤ 2 vias per pair |
| RGB | 75 Ω single-ended, < 40 mm, terminations at the RTD2166 pins, return to C5 via the 0 Ω star |
| HSYNC / VSYNC | 33 Ω at the source, 3× trace width from RGB |
| USB (display) | 90 Ω differential, ESD at the connector |
| 24 V path (J1 → fuse → Q1 → Q2 → shunt → ADC 1/2) | ~3 mm on 1 oz outer for 5 A, or pours both sides; Kelvin sense to INA139 |
| AOD4185 × 2 | 0.4 W each at 5 A; 1 cm² pour under each tab |
| RTD2166 | EP stitched with thermal vias; decoupling within 2 mm, same side |
| ADC receptacle | Short C1–C5 runs; shell to board and enclosure ground |

Placement (90 × 75 mm, M3 hole in each corner) follows the signal: the three inputs on the back
edge (24 V terminal block, USB-C, DP, left to right) and the ADC receptacle alone on the front
edge. The 24 V path runs down the left side to ADC pins 1/2. The RTD2166 sits between the DP
jack and the ADC coax pins, DP lanes on its top side and RGB on its bottom side; the DP run is
~30 mm and the RGB run ~20 mm. The RP2040 and its headers are on the right.

PCBWay: 4 layers, 1.6 mm, FR-4, 1 oz, ENIG, impedance control (DP/USB/RGB). Assembly with
consigned ADC receptacles (and RTD2166 if they can't source it). Leave DNP parts unfitted.

## Bring-up

Connect the CRT only at step 6.

1. Bare board: VIN, 5 V, 3.3 V not shorted.
2. 24 V from a bench supply at 0.5 A: 5.0 V and 3.3 V present, nothing on VMON. Briefly reverse:
   nothing flows.
3. Debug probe on SWD (J7) and UART (J6): flash MicroPython, copy `firmware/*.py`,
   `USE_WATCHDOG = False`, `bridge.status()` shows VIN ≈ 24 V.
4. 10 Ω 50 W load on ADC 1/2, toggle GPIO9: VMON ramps ~20 ms, current reads 2.4 A.
5. DP into a PC with no display: monitor "Studio17 ADC" with 1600×1200 and 1280×1024. HSYNC
   81.25 / 79.98 kHz. RGB ~0.7 V into 75 Ω.
6. Connect the CRT: EDID report, standby current, wake line, current jump of several amps. If the
   jump is under 0.6 A, set `I_ON_THRESHOLD_A`.
7. Measure ADC pin 3 display off/on, and pin 13 while pressing the button.
8. `lsusb` shows the display hub and HID; ddcutil reaches them over USB.

## Open items

Everything that has to be decided before ordering is closed. The three items that came with
the move to a single USB-C (27 Oct 2026) are settled:

- RP2040 USB pins: USB_VDD powered (required by the datasheet), USB_DP/USB_DM unconnected (the
  datasheet sets no rule for them), USB disabled in the firmware build.
- Firmware loading: MicroPython v1.29.0 built for this board (`firmware/board/ADC_BRIDGE`,
  `MICROPY_HW_ENABLE_UART_REPL = 1`, `MICROPY_HW_ENABLE_USBDEV = 0`; the REPL is on UART0 at
  GP0/GP1, header J6, 115200 baud). `tools/build_firmware.sh` builds it and flashes it over SWD
  (J7) with a Raspberry Pi Debug Probe and OpenOCD. Not yet test-built.
- BOOTSEL button removed.

| Item | Status | Source or how to close it |
| --- | --- | --- |
| RTD2166 straps | Closed: POL2 up, POL1 down, LDO_RSTB up, 4.7 kΩ | Rockchip RK3568 NVR demo V1.2, sheet 28 |
| RTD2166 DAC termination | Closed: 75 Ω 1 % | Same sheet |
| Power plug polarity | Closed: 1 and 4 +V, 2 and 3 −V | Mean Well GST160A spec, R7B table |
| Power jack footprint | Closed by design: panel-mount KPJX-PM-4S + terminal block | Kycon PCB drawing couldn't be read; panel jack is mechanically better |
| DP receptacle | Closed: Molex 47272-0001 | Footprint from jorticus/DPSwitch, checked pad by pad |
| Fuse | Closed: Littelfuse 0452007.MRL | Littelfuse 452/454 datasheet |
| Footprints and pin numbers | Closed: all pads match in KiCad 10.0.5; memory pinouts checked against KiCad 10 symbols; USB shield pad names fixed | `hardware/check_footprints.py` |
| ADC footprint | Done | Paper test fit before ordering |
| RTD2166 supply | LCSC C2891522, 235 in stock (27 Oct 2026) | Buy ~10, consign if needed |
| ADC pin 3 direction | Open, not blocking | Bring-up step 7; drive resistor footprinted |
| Inrush | Open, not blocking | Step 6; 330 nF Miller cap sets ramp |
| Wake threshold | Learned at boot | Confirm at step 6 |
| Interlaced pass-through | Open, not blocking | 1920×2160i example from an Intel iGPU |
| USB "UUT ON" wake path | Not used | Optional research |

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
