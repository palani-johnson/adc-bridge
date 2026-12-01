# ADC-to-DisplayPort Bridge for the Apple Studio Display 17" CRT (rev A)

This is the design document of rev A (25 Oct 2026), copied from the claude.ai project doc on 1 Dec 2026. Rev A was not built. Work stopped because of its cost and complexity, and rev B replaced it (see [`docs/DESIGN.md`](../DESIGN.md)). The files of rev A are on the [`rev-a` branch](https://github.com/palani-johnson/adc-bridge/tree/rev-a). The architecture diagram of the original doc is not included.

## Summary

The board takes DisplayPort, USB-B and a 24 V brick and drives the 17" Studio Display CRT (M7768) through its ADC cable, with an RP2040 that wakes the display on its own, so no host software or old Mac is needed.

The display is an analog VGA monitor behind a 35-pin ADC plug. It needs 24–28 V at up to 113 W, analog RGB plus separate H/V sync, and a DDC/CI "power mode = on" command (VCP 0xD6 = 0x01) before it shows a picture. Earlier adapters were passive wiring; the board below fixes the failures people reported with them.

| Failure seen with earlier adapters | What this board does |
| --- | --- |
| Display stays dark until a G4/G5 Mac or WinI2C sends the wake command | MCU sends DDC/CI Set VCP 0xD6 = 0x01 itself whenever valid sync appears, and retries until it sees the display draw power |
| Host tools refuse to talk because the display ignores the DDC/CI capability probe | MCU writes the raw packet; it never depends on the display answering a probe |
| Host picks a mode the CRT cannot sync (it only runs at about 80 kHz horizontal) | MCU serves a sanitised EDID from its own EEPROM that lists only 78–82.5 kHz modes, even while the CRT is unpowered |
| Modern PCs have no analog output; cheap dongles mangle DDC | On-board DP-to-VGA bridge (Realtek RTD2166, 210 MHz DAC) with the DDC under MCU control |
| 24 V 5 A bricks run hot or brown out; no inrush control | 160 W brick, reverse-polarity FET, fused input, soft-start high-side switch and current sense |
| CRT idles at 35 W forever because nothing turns it off | MCU cuts the 24 V rail after a configurable time with no video |
| USB wired to the wrong pins on some boards; front power button does nothing | USB D+/D− on ADC pins 21/22 with ESD; ADC pin 13 button read by the MCU and optionally relayed to the PC power header |

Deliverables in this project: a generated KiCad netlist and BOM for the schematic, MicroPython firmware, and an EDID tool. The PCB still has to be placed and routed in KiCad before ordering from PCBWay.

## Research findings

### The ADC cable

ADC is a 30-pin + 5-coax "MicroCross" plug carrying single/dual-link TMDS, analog RGB, DDC, USB 1.1, a soft-power line and 25 V DC (rated 4 A, 100 W). The CRT uses only the analog half. Pinout below is from [Wikipedia](https://en.wikipedia.org/wiki/Apple_Display_Connector) and [pinouts.ru](https://pinouts.ru/Video/apple_adc.shtml), cross-checked against the wiring that worked on a real M7768 in the [Applefritter thread](https://www.applefritter.com/node/4008).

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
| 21 / 22 / 23 | USB D+ / D− / return | Yes | USB-B passthrough with ESD |
| 20, 6, 16, 26 | TMDS clock return and shields | No | GND |
| 4–5, 7–8, 14–15, 17–18, 24–25, 27–30 | TMDS pairs | No | Not connected |

The TMDS pins are why Apple's own DVI-to-ADC adapter cannot drive this display: it carries no analog pins and its supply is sized for LCDs ([Apple Community](https://discussions.apple.com/thread/250192114)).

### Power

Apple rates the display at 113 W maximum and 35 W in Energy Saver ([Apple tech specs](https://support.apple.com/en-kz/112524)). The G4 supplies 28 V at 4 A maximum on ADC; builders report working results at 24 V 5 A. At 24 V the 113 W peak is 4.7 A, which is why the design uses a 160 W brick (Mean Well GST160A24-R7B, 24 V 6.67 A, 4-pin DIN).

### The wake command

The display will not draw a picture until the host sets DDC/CI VCP 0xD6 (power mode) to 0x01 on the analog DDC pins. This was found by reading `ddcctl` source, confirmed with WinI2C's "Standby Test", and then with `monitorcontrol --set-power-mode on` on a modern AMD card through a DP-to-VGA dongle ([TinkerDifferent thread](https://tinkerdifferent.com/threads/help-needed-my-work-on-an-apple-studio-display-m7768-the-transparent-adc-crt.2184/page-2)). Writing 0x04 puts it into soft-off; 0, 2 and 3 do nothing.

Two details explain why people "don't get the wake command right":

- The display does not answer the DDC/CI capability probe, so tools that probe first (Twinkle Tray, ClickMonitorDDC, plain `ddcutil detect`) give up before sending anything.
- It only accepts VCP 0xD6 over I²C; brightness and geometry go over USB HID instead ([TinkerDifferent page 3](https://tinkerdifferent.com/threads/help-needed-my-work-on-an-apple-studio-display-m7768-the-transparent-adc-crt.2184/page-3)).

USB is not needed for the picture to come up, and the wake also works through a G4's DVI-A/VGA port, so it is not ADC-specific ([TinkerDifferent page 1](https://tinkerdifferent.com/threads/help-needed-my-work-on-an-apple-studio-display-m7768-the-transparent-adc-crt.2184/)).

### Timings

The tube is effectively fixed-frequency at about 80 kHz horizontal. Apple lists seven modes: 1600×1200 at 65 Hz, 1280×1024 at 75, 1056×792 at 96, 1024×768 at 99, 832×624 at 120, 800×600 at 125 and 640×480 at 153. Any mode near 80 kHz syncs, but only these seven have factory geometry. The two VESA modes that match are 1600×1200 at 65 Hz (175.5 MHz, 81.3 kHz) and 1280×1024 at 75 Hz (135 MHz, 80.0 kHz), both inside the RTD2166's 210 MHz DAC ([RTD2166 brief](https://wmsc.lcsc.com/wmsc/upload/file/pdf/v2/lcsc/2207051802_Realtek-Semicon-RTD2166-CG_C2891522.pdf)).

### What the service manual adds

Apple's [Service Source manual](https://archive.org/download/studio17adc/studio17adc.pdf) (11 March 2003) confirms the approach and adds three facts:

- Apple's own bench setup was a 28 V DC power brick with an "ADC to VGA/USB adapter board", which is this project.
- The factory rework software powered the unit on and off over USB ("UUT ON" / "UUT OFF"), a second wake path whose protocol is not published.
- Leaving the unit in the rework "on" state causes higher sleep power and a degauss before the Mac starts, so the display keeps some power-state flag in EEPROM.

The display has an IVAD-style EEPROM holding geometry for seven timing formats ("Cab\_1" to "Cab\_7"), and its EDID carries an ID that must match a "magic cookie" in that EEPROM. That is a reason to cache and sanitise the display's own EDID rather than replace it with a generic one.

### Known problems in earlier builds

- [Jason Olshefsky's ADC board](https://jasondoesitall.com/adc/), the one most people copied, is passive; its author describes the result as flaky and never reliable, and a [TinkerDifferent user](https://tinkerdifferent.com/threads/anyone-interested-in-vga-dvi-to-adc-adapter.1908/post-23891) found a ground wiring error on it.
- A green tint seen on several builds cleared when a Mac booted and sent its colour settings over USB, so it is a stored colour setting, not a wiring fault.
- A PowerBook and a G4 both shut down when the CRT was wired to their VGA ports. The cause was never found; this board isolates the host behind the DP bridge.

## Architecture

Video and control are split: the RTD2166 converts DisplayPort to analog RGB and sync, while the RP2040 alone decides when the display gets 24 V, when it is woken, and which EDID the host sees.

The host never touches the display's DDC pins directly. It reads the EEPROM copy through the RTD2166, and only the RP2040 writes the wake command on the display side, through a PCA9306 level shifter onto the 5 V bus. The PC power-switch opto, LEDs and buttons on the RP2040 are not shown in the original diagram.

Design choices, briefly:

- **RTD2166 over Chrontel or Analogix bridges**: it is stocked at LCSC for PCBWay assembly, needs no crystal or flash, and its brief lists both 80 kHz VESA modes inside its 210 MHz DAC range.
- **An MCU rather than passive wiring**: the wake, the range check, EDID cleanup and power cut-off all need logic; none can be done with resistors.
- **No USB hub on the board**: the display's own hub sits on the USB-B line unchanged. A hub would let the RP2040 share one cable, but adds a part whose pinout could not be confirmed here; it is a rev-B option.
- **24 V brick, not USB-C PD**: separate power was a requirement, and a 160 W DIN-4 brick is cheap and proven at this load.

## Circuit

The schematic is captured as code in `hardware/adc_bridge.py`: 160 parts, 108 nets, electrical rule check clean. Running it writes a KiCad netlist (`adc_bridge.net`), a BOM and a per-net review list. Values below are the ones in that file.

### Power input

| Function | Parts | Notes |
| --- | --- | --- |
| Input | Panel-mount Kycon KPJX-PM-4S power DIN jack, wired with 18 AWG to a Phoenix MKDS 1,5/2 terminal block (J1) | Mates the Mean Well GST160A24-R7B plug. The R7B plug has +V on pins 1 and 4 and −V on pins 2 and 3, and −V is tied to mains earth. Wire jack pins 1+4 to J1-1 and 2+3 to J1-2. The panel mount also keeps cable strain off the board. |
| Fuse | Littelfuse 0452007.MRL, NANO2 Slo-Blo 7 A | Rated 75 V, 50 A interrupt at 60 VDC. KiCad's NANO2 footprint matches the pad sizes in the 452 datasheet. Bel 0680L7000-01 (2410) is an alternative. |
| Reverse polarity | AOD4185 P-FET (−40 V, 15 mΩ), gate to GND via 47 kΩ, 15 V Zener S–G | Body diode conducts first, then the FET enhances; a reversed brick leaves it off |
| Surge | SMBJ30A TVS, 220 µF/50 V electrolytic, 10 µF/50 V ceramic | |
| Logic rails | TRACO TSR 1-2450 (5 V) and TSR 1-2433 (3.3 V), 1 A each, 36 V max input | Modules avoid buck layout risk; both accept 24 or 28 V |
| VIN monitor | 100 kΩ / 10 kΩ divider to RP2040 ADC | 28 V reads 2.55 V |

### Display power switch

A second AOD4185 switches 24 V to ADC pins 1 and 2. A 2N7002 pulls its gate through 47 kΩ against a 47 kΩ pull-up, with a 12 V Zener limiting Vgs. A 330 nF gate-drain capacitor with 1 kΩ in series slows the turn-on to roughly 20 ms, which keeps inrush near 3 A if the display has about 2,200 µF of input capacitance (its actual value is unknown). A 10 mΩ 2512 shunt feeds an INA139 (40 V common mode) with a 49.9 kΩ load, giving 0.5 V per amp to the MCU. An SS54 catches negative spikes from the cable on switch-off.

### ADC receptacle

All 35 contacts are in the netlist; the TMDS pins are no-connects and the TMDS shields and pin 20 go to ground. C5, the RGB and DDC return, reaches ground through a 0 Ω link so layout can star it under the DAC. An SRV05-4 array protects DDC, soft power and the LED pin. Soft power enters the MCU through 4.7 kΩ with a 10 kΩ pull-up and a BAT54S clamp; pin 3 is read through a 10 kΩ/20 kΩ divider, and a do-not-populate 1 kΩ from 5 V allows driving it if testing shows the display expects that.

### DisplayPort input and RTD2166

- Molex 47272-0001 sink-side receptacle: lane 0 on pins 12/10, lane 1 on 9/7, AUX on 15/17, HPD on 18. Lanes 2 and 3 are unused. CONFIG1/2 go to ground through 1 MΩ. The footprint comes from jorticus/DPSwitch, a built 4-layer DP switch that uses the same part.
- 100 nF 0201 AC coupling on both lanes and AUX; 1 MΩ AUX+ pull-up and AUX− pull-down at the connector.
- HPD runs from the RTD2166 through 1 kΩ, with a 100 kΩ pull-down as in the reference design. A 2N7002 lets the MCU force it low, so the source drops the link and re-reads EDID after the MCU changes it.
- RTD2166-CG (LCSC C2891522), QFN-32 4×4 mm: embedded oscillator, 1.2 V LDO and EDID fallback, so no crystal, flash or external 1.2 V regulator. Its analog 3.3 V and DAC supply sit behind a 600 Ω ferrite. The 1.2 V pins (the LDO output) get 2 × 100 nF + 4.7 µF.
- HVSYNC\_PWR is tied to 5 V so H/V sync leave at TTL level, through 33 Ω, to ADC C3 and pin 10. A 74LVC2G17 buffers both syncs to 3.3 V for the MCU.
- Each DAC output has a 75 Ω 1 % termination to ground, as in the reference, and a 0 Ω series link to its ADC coax pin. The reference also has a 2 pF + ferrite + 2 pF filter, left out here to keep bandwidth for the 175 MHz mode. The 0 Ω link is where one could go.
- Straps are copied from Rockchip's RK3568 NVR demo reference (V1.2, sheet 28, "VO-VGA Output (RTD2166)"): POL2 4.7 kΩ up, POL1 4.7 kΩ down, LDO\_RSTB 4.7 kΩ up. EXT\_CLK\_IN and EXT1.2V\_CTRL are left open and GPI1–3 go to test points. The opposite pulls are footprinted but not fitted.

### DDC buses and EDID

Two separate buses replace the single shared bus earlier adapters used:

- **Bus A, 3.3 V**: RTD2166 DDC master, a 24LC02B EEPROM at 0x50 holding the EDID the host sees, and RP2040 I2C0. 2.2 kΩ pull-ups. The EEPROM's write-protect pin is held high by 10 kΩ and only the MCU lowers it.
- **Bus B, 5 V**: the display's DDC on ADC pins 9 and 19, with 4.7 kΩ to 5 V, reached by RP2040 I2C1 through a PCA9306 (VREF2/EN biased by 200 kΩ from 5 V, as the TI datasheet shows).

The RTD2166's own SMBus slave pins idle high through 4.7 kΩ and can be linked to bus A by two unpopulated 0 Ω resistors.

### ADC footprint

The footprint for the JAE DV3R035N11 receptacle comes from Jason Olshefsky's BatchPCB Gerbers. A generator script rebuilds it and checks all 40 holes against his drill file.

| Feature | Position from pin 1 | Hole |
| --- | --- | --- |
| Pins 1–10, 11–20, 21–30 | Three rows, 1.905 mm pitch and row spacing; pin 1 at the rear row's end farthest from the analog cluster | 0.9 mm, 1.2 mm pad (widened from Jason's 1.08 mm for a 0.15 mm ring) |
| C1–C4 (blue, green, H sync, red) | 2 × 2 square, 2.54 mm apart, starting 20.32 mm along the row | 0.7 mm |
| C5 return blade | Two tails above and below that square | 0.7 mm, both ground |
| Shell tabs | 6.22 mm before pin 1 and 29.08 mm after it, 2.79 mm toward the edge | 1.7 mm plated, ground |
| Locating pegs | Under pin 1 and under C2, 7.24 mm toward the edge | 2.0 mm, non-plated |
| Board edge | 9.78 mm from the pin 1 row | Connector face sits flush |

The pin map was checked by tracing his copper, not assumed: ADC 9, 19 and 10 reach VGA 12, 15 and 14; C4, C2, C1 and C3 reach VGA 1, 2, 3 and 13; pins 1 and 2 reach the power jack centre. Pins 6, 16, 20, 23, 26 and both C5 tails are ground.

One difference from his board: on that revision, ADC pins 11 and 12 (25 V return) run only to the power jack sleeve and never join signal ground on the board. This board ties them together, as the Power Mac does.

### USB

The USB-B jack goes straight to ADC pins 21 (D+), 22 (D−) and 23 with a USBLC6-2SC6. The display's hub is self-powered from 24 V, so host VBUS is only sensed (10 kΩ/15 kΩ) to tell whether the PC is on. A separate USB-C port with 5.1 kΩ CC resistors and its own USBLC6 serves the RP2040 for firmware and a serial console.

### Controller

RP2040 with a 12 MHz ABM8-272-T3 crystal (15 pF loads, 1 kΩ on XOUT), W25Q16JVSNIQ flash, BOOTSEL and RESET buttons, and a WAKE button. GPIO use:

| GPIO | Function | GPIO | Function |
| --- | --- | --- | --- |
| 0 / 1 | UART TX / RX header | 10 | Force DP hot-plug low |
| 2 / 3 | I2C1 to display DDC | 11 | Display power button (ADC 13) |
| 4 / 5 | I2C0 to EDID EEPROM bus | 12 | PC power-switch opto (PC817) |
| 6 | EEPROM write enable | 13 / 14 | Green / amber LEDs |
| 7 | HSYNC, PWM slice 3 B as counter | 15 | WAKE button |
| 8 | VSYNC | 16–19 | Expansion header |
| 9 | Display 24 V enable | 26 / 27 / 28 / 29 | ADC: LED pin, VIN, host VBUS, current |

## Firmware

The RP2040 runs MicroPython (`firmware/`); it powers the display, sends the wake packet when it sees valid sync, confirms the tube came on by its current draw, and keeps a safe EDID in the EEPROM. Tests in `tests/` run the same code against a simulated board under CPython.

### The wake packet

An I2C write to address 0x37 on bus B carrying `51 84 03 D6 00 01 6F`: source 0x51, length 4, Set VCP, code 0xD6, value 0x0001, then the XOR checksum (which includes the 0x6E destination byte). Soft-off is `51 84 03 D6 00 04 6A`. The firmware never sends a capability or Get VCP request first, because the display does not answer them.

### Sequence

1. **Boot**: apply 24 V, wait 2 s, wait up to 12 s for the display to acknowledge 0x50, read its EDID, sanitise it and store it if it differs from the EEPROM. Record the standby current.
2. **Sync appears**: measure HSYNC with a PWM slice as an edge counter every 100 ms. Above 10 kHz counts as video present.
3. **Range check**: wake only if HSYNC is 78–83 kHz. Outside that window the amber LED double-blinks and nothing is sent, so the CRT is never driven by a mode it cannot follow.
4. **Wake**: send the packet, wait 1.5 s, and check that current rose at least 0.6 A over the standby figure (or that ADC pin 3 went high). Retry up to five times, 2 s apart.
5. **Host sleeps**: after 2 s without sync the display drops to its own standby; the firmware re-sends the wake whenever sync returns.
6. **Long idle**: after 30 minutes without sync it sends soft-off and cuts 24 V, saving the 35 W standby draw. Sync returning powers it back up and repeats steps 3–4.

### EDID handling

The sanitiser keeps the display's identity and colour data and changes only timing data:

- Established timings: all cleared except 1280×1024 at 75 Hz.
- Standard timings: only 1600×1200 at 65 Hz and 1280×1024 at 75 Hz survive.
- Detailed timings: kept only if 78–83 kHz and ≤ 180 MHz; the first survivor becomes the preferred mode.
- Range limits: rewritten to 60–160 Hz vertical, 78–83 kHz horizontal, 180 MHz.
- Extension blocks: dropped.

If the display gives no EDID or none of its timings survive, the firmware stores a built-in EDID with the two VESA modes above. Writing happens with DP hot-plug held low, so the host re-reads the new EDID when it is released. `tools/edidtool.py` runs the same code on a PC to show or sanitise a dumped EDID.

### Experimental modes

The only limit the firmware imposes is the EDID, so the experimental modes are switches in `firmware/config.py`. The defaults leave the EDID with the Apple modes only. The wake logic checks only that horizontal sync is between 78 and 83 kHz, so an interlaced or custom mode at the same line rate wakes the display the same way. A test covers this.

- `ALLOW_INTERLACED`: the sanitiser keeps interlaced timings that fall inside the horizontal window. With it off, they are dropped.
- `PCLK_MAX_MHZ`: the pixel-clock ceiling written into the range limits. The default is 180; the RTD2166 is rated to 210, so 205 is the practical top.
- `EXTRA_MODES`: timings the firmware adds after the preferred mode. The EDID has room for two. 1280×1024@75 can be pushed out of the detailed timings and stays available through the established and standard timings. Two examples are commented out in the file: 1440×1080@71 progressive (151.6 MHz) and 1920×2160i at 71 fields/s (202 MHz, 80.0 kHz).

`tools/edidtool.py` reads the same config file, so `sanitize` and `fallback` on a PC produce exactly what the board will store. Hosts can add modes without the EDID: `xrandr --newmode` on X11, or a `drm.edid_firmware` override on Wayland. The EDID matters most on Windows and macOS.

It is unknown whether the RTD2166 passes an interlaced stream through. Its documents don't say. Test this at bring-up with the 1920×2160i example from an Intel iGPU.

### Buttons and LEDs

| Input | Short press | Long press |
| --- | --- | --- |
| Display's power button (ADC 13) | Toggle the display: soft-off, or wake | ≥ 2 s: pulse the PC power-switch opto for 300 ms |
| On-board WAKE button | Force a new wake attempt | ≥ 5 s: re-learn EDID from the display |

Green is solid when the display is active and blinks briefly in standby. Amber blinks while waking, double-blinks for an unsupported mode, and flashes fast in a fault, retrying every 30 s.

All thresholds are in `firmware/config.py`. Geometry, brightness and colour stay on the display's USB HID interface: on Linux `ddcutil` reaches it over USB, and on Windows the [Apple Studio 17 ADC GUI](https://github.com/mega-calibrator/GUI-for-apple-studio-17-ADC) does.

## Layout and ordering

Use four layers: two DP lanes at 2.7 Gb/s and 75 Ω analog video do not route reliably on two. Use KiCad 10, add `hardware/AdcBridge.pretty` (ADC and DP receptacles), run `uv run hardware/check_footprints.py`, then import the netlist with File → Import → Netlist.

### Layout rules

| Net group | Requirement |
| --- | --- |
| DP lanes 0/1 and AUX | 100 Ω differential, inner-pair skew < 0.1 mm, no stubs, AC caps beside the connector, solid ground under them, ≤ 2 vias per pair |
| RGB (VGA\_R/G/B) | 75 Ω single-ended, under 40 mm, 75 Ω terminations at the RTD2166 pins, return to C5 through the 0 Ω star link |
| HSYNC / VSYNC | 33 Ω at the source, kept 3× trace width from RGB |
| USB to the display and service USB | 90 Ω differential, ESD part at the connector |
| 24 V path (J1 → fuse → Q1 → Q2 → shunt → ADC 1/2) | About 3 mm on 1 oz outer copper for 5 A, or pours on both outer layers; Kelvin sense traces from the shunt pads to the INA139 |
| AOD4185 × 2 | 0.4 W each at 5 A; a 1 cm² copper pour under each tab is enough |
| RTD2166 | Exposed pad stitched to ground with the thermal-via footprint; decoupling on the same side within 2 mm of each supply pin |
| ADC receptacle | Short, direct pins for C1–C5; ground the shell to the board and the enclosure |

Place the DP jack and RTD2166 at one edge and the ADC receptacle close to the DAC so the analog run stays short. Put the 24 V terminal block and switch FETs on the opposite side from the RGB traces.

### What to ask PCBWay for

- 4 layers, 1.6 mm, FR-4, 1 oz outer and inner copper, ENIG finish (0.4 mm QFN pitch).
- Impedance control on the DP, USB and RGB nets, with the target values above; let them adjust widths to their stackup.
- Turnkey assembly with a stencil, using the generated BOM. The ADC receptacles are consigned parts (four were already on hand). The RTD2166 is at LCSC as C2891522.
- Leave the parts the BOM marks DNP unfitted: the alternative strap pulls, the pin 3 drive resistor and the SMBus links. They can be fitted by hand after bring-up.

## Bring-up

Bring the board up in stages so a fault never reaches the display; connect the CRT only at step 6.

1. **Bare board**: check VIN, 5 V and 3.3 V for shorts to ground before fitting anything by hand.
2. **Power without load**: apply 24 V through a bench supply limited to 0.5 A. Expect 5.0 V and 3.3 V, the power LED, and no current into VMON. Reverse the leads briefly and confirm nothing flows.
3. **Controller**: hold BOOTSEL, plug in USB-C, copy the MicroPython UF2, then copy `firmware/*.py`. Set `USE_WATCHDOG = False` and check `bridge.status()` reports VIN near 24 V.
4. **Switch**: with a 10 Ω 50 W load on ADC pins 1/2, toggle GPIO9. VMON should ramp in about 20 ms and the current reading should show 2.4 A.
5. **Bridge**: plug the board into a PC's DisplayPort with no display. The PC should see a monitor named "Studio17 ADC" with 1600×1200 and 1280×1024 modes (the fallback EDID). Scope HSYNC: 81.25 kHz at 1600×1200, 79.98 kHz at 1280×1024. Check RGB swings about 0.7 V into a 75 Ω load.
6. **Display**: connect the CRT, power the board, and watch the console. Expect the sanitised EDID report, a standby current, then on sync a wake line and a current jump of several amps. Note the standby and active currents; if the jump is under 0.6 A, set `I_ON_THRESHOLD_A`.
7. **Pin checks**: measure ADC pin 3 with the display off and on, and pin 13 while pressing its button. Record both; they settle the two open questions about those pins.
8. **USB**: `lsusb` should list the display's hub and its HID controls; ddcutil reaches those through its [USB monitor support](https://www.ddcutil.com/usb/).

## Open items to verify

Everything that has to be decided before ordering is now closed. What is left can only be measured on a built board, and the board already has the parts or options for each case.

| Item | Status | Source or how to close it |
| --- | --- | --- |
| RTD2166 POL1, POL2, LDO\_RSTB straps | Closed: POL2 up, POL1 down, LDO\_RSTB up, 4.7 kΩ | Rockchip RK3568 NVR demo reference V1.2, sheet 28 |
| RTD2166 DAC termination | Closed: 75 Ω 1 % to ground | Same sheet |
| Power plug polarity | Closed: pins 1 and 4 +V, 2 and 3 −V | Mean Well GST160A spec, R7B table |
| Power jack footprint | Closed by design: panel-mount KPJX-PM-4S wired to a terminal block | Kycon's PCB drawing could not be read, and a panel jack is mechanically better anyway |
| DP receptacle | Closed: Molex 47272-0001 | Footprint from jorticus/DPSwitch; generator output checked pad by pad against it |
| Fuse | Closed: Littelfuse 0452007.MRL | Littelfuse 452/454 datasheet |
| Footprints and pin numbers | Closed: every footprint exists in KiCad 10.0.5 and every pad matches a pin. ICs whose pinouts were written from memory were checked against KiCad 10 symbols. This caught the USB-B and USB-C shield pad names, now fixed. | `hardware/check_footprints.py` |
| ADC footprint | Done | Print-out test fit before ordering |
| RTD2166 supply | LCSC C2891522, 235 in stock on 27 Oct 2026 | Buy about 10 and consign them if PCBWay can't source it |
| ADC pin 3 (LED) direction | Open; doesn't block ordering | The board senses it, and the drive resistor is footprinted; measure at bring-up step 7 |
| Inrush | Open; doesn't block ordering | Watch at step 6; the 330 nF Miller capacitor sets the ramp |
| Wake threshold | Learned at boot | Confirm at step 6 |
| Interlaced pass-through | Open; doesn't block ordering | Test with the 1920×2160i example from an Intel iGPU |
| USB "UUT ON" wake path | Not used | Optional research |

### Pinout sources

| Part | Pin numbers checked against |
| --- | --- |
| RTD2166, PCA9306, INA139, AOD4185, DP sink receptacle, ADC | Manufacturer documents, reference schematics, or traced copper |
| RP2040, W25Q16JV, 24LC02B, 74LVC2G17, USBLC6-2SC6, SRV05-4, BAT54S, PC817, 2N7002, TRACO TSR 1, USB-B, USB-C | KiCad 10.0.5 symbols and footprints (`hardware/check_footprints.py` for pads) |

Footprint and symbol checks used the KiCad 10.0.5 library packages. KiCad 7 names the USB shield pads differently, so use KiCad 10.

## References

- [Apple Display Connector](https://en.wikipedia.org/wiki/Apple_Display_Connector), Wikipedia: pinout and power rating.
- [Apple ADC pinout](https://pinouts.ru/Video/apple_adc.shtml), pinouts.ru.
- [Apple Studio Display 17 (ADC) technical specifications](https://support.apple.com/en-kz/112524), Apple: modes, 80 kHz scan, 113 W / 35 W.
- [Studio Display (17" CRT, 16" VIS, ADC) Service Source](https://archive.org/download/studio17adc/studio17adc.pdf), Apple, 2002–2003: rework setup, UUT ON/OFF, Cab\_1–Cab\_7.
- [My work on an Apple Studio Display M7768](https://tinkerdifferent.com/threads/help-needed-my-work-on-an-apple-studio-display-m7768-the-transparent-adc-crt.2184/), TinkerDifferent, 2022–2025: [page 2](https://tinkerdifferent.com/threads/help-needed-my-work-on-an-apple-studio-display-m7768-the-transparent-adc-crt.2184/page-2) (VCP 0xD6 wake confirmed), [page 3](https://tinkerdifferent.com/threads/help-needed-my-work-on-an-apple-studio-display-m7768-the-transparent-adc-crt.2184/page-3) (I2C answers only D6).
- [hacking the DVI to ADC converter](https://www.applefritter.com/node/4008), Applefritter, 2004–2008: first working wiring, soft-power measurements, timing limits.
- [Apple Display Connector Adapter Board](https://jasondoesitall.com/adc/), Jason Olshefsky: the passive board most builds copy.
- [Anyone interested in VGA/DVI to ADC adapter?](https://tinkerdifferent.com/threads/anyone-interested-in-vga-dvi-to-adc-adapter.1908/post-23891), TinkerDifferent: ground error on that board.
- [RTD2166-CG product brief](https://wmsc.lcsc.com/wmsc/upload/file/pdf/v2/lcsc/2207051802_Realtek-Semicon-RTD2166-CG_C2891522.pdf), Realtek rev 1.0, 2015, via LCSC.
- [PCA9306 datasheet](https://www.ti.com/document-viewer/lit/html/SCPS178C/GUID-D2421D40-BC5C-4E2A-A03E-9ACBA19BFA42) and [INA139/INA169 datasheet](https://edgeworker.ti.com/lit/gpn/ina169), Texas Instruments.
- [AOD4185 datasheet](https://www.aosmd.com/pdfs/datasheet/AOD4185.pdf), Alpha & Omega.
- [DP141 EVM schematic](https://e2e.ti.com/cfs-file/__key/communityserver-discussions-components-files/138/INT029A_5F00_schematic.pdf), TI: DisplayPort sink receptacle pin order.
- [GST160A24-R7B](https://www.jameco.com/z/GST160A24-R7B-MEAN-WELL-MEAN-WELL-GST160A24-R7B-160W-24V-Industrial-Desktop-Power-Supply-with-DIN-4-Connector_2226450.html), Mean Well via Jameco: 24 V 6.67 A, DIN-4 plug.
- [TSR 1 series](https://www.tme.eu/html/EN/converter-dc-dc-traco-power/ramka_14978_EN_pelny.html), TRACO via TME: 36 V input range.
- [monitorcontrol CLI](https://monitorcontrol.readthedocs.io/en/stable/cli.html): the host-side command that first woke the display on modern hardware.
- [Rockchip RK3568 hardware design repository](https://github.com/hqnicolas/RK3568-hardware-design): the NVR demo schematic (V1.2, sheet 28) with the RTD2166 VGA output and the full RTD2166 datasheet.
- [Mean Well GST160A specification](https://www.meanwell.com/Upload/PDF/GST160A/GST160A-SPEC.PDF): R7B plug pin assignment.
- [jorticus/DPSwitch](https://github.com/jorticus/DPSwitch): KiCad DisplayPort switch using Molex 47272.
- [Littelfuse 452/454 datasheet](https://littelfuse.com/%7E/media/electronics/datasheets/fuses/littelfuse_fuse_452_454_datasheet.pdf.pdf): 7 A Slo-Blo fuse and pad layout.
- [Kycon KPJX-PM-4S](https://digikey.cn/en/products/detail/kycon-inc/KPJX-PM-4S/9990081): panel-mount power DIN jack, 7.5 A, 48 V.
