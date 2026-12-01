# ADC Bridge for the Apple Studio Display 17" CRT

These are the design notes for rev B (27–29 Oct 2026). Rev A (custom DP-to-VGA chip, 4-layer board, factory assembly) is on the [`rev-a` branch](https://github.com/palani-johnson/adc-bridge/tree/rev-a). This file keeps the research for rev A, because rev B uses it. The design document of rev A is [`docs/rev-a/DESIGN.md`](rev-a/DESIGN.md). If this file or the code does not agree with that document, this file and the code are correct.

## Summary

Goal: operate an Apple Studio Display 17" CRT (M7768, ADC connector) from a modern PC, at low cost.

The display is an analog VGA monitor with a 35-pin ADC plug. It needs:

- 24–28 V at a maximum of 113 W
- analog RGB and separate H and V sync
- a DDC/CI "power mode = on" command (VCP 0xD6 = 0x01) before it shows a picture

Rev B gets the analog video from a store-bought DisplayPort-to-VGA dongle. A small 2-layer board, soldered by hand, connects that VGA signal, a USB-C breakout and the 24 V brick to the ADC receptacle. A Raspberry Pi Pico on the board switches the 24 V of the display. When the Pico sees video, it sends the wake command. Thus the PC needs no special software.

```mermaid
flowchart TB
  pc["PC"]
  cable["DP-to-VGA cable<br/>(converter in the plug)"]
  breakout["USB-C breakout"]
  brick["24 V brick"]
  crt["Studio Display CRT"]

  subgraph board["ADC bridge board"]
    vga["VGA socket J2"]
    usb["Header J3"]
    din["DIN jack → J1 → fuse F1"]
    fet["P-FET switch Q1"]
    tsr["TSR 24 V → 5 V"]
    pico["Pico"]
    adc["ADC receptacle J4"]
  end

  pc -- DP --> cable --> vga
  pc -- USB --> breakout --> usb
  brick --> din
  vga -- "RGB, H/V sync, DDC" --> adc
  usb -- "USB D+/D−" --> adc
  din -- "24 V" --> fet -- "24 V (VMON)" --> adc
  din --> tsr -- "5 V" --> pico
  vga -. "H/V sync, host +5 V" .-> pico
  pico -. "DDC wake (BSS138s)" .-> adc
  pico -. "on/off" .-> fet
  adc -. "front button" .-> pico
  adc -- "ADC cable" --> crt
```

Solid lines carry video, USB and power. Dotted lines are the Pico's sense and control signals.

The problems and how rev B solves them:

- **The display stays dark until something sends the wake command.** When H sync is 78–83 kHz, the Pico sends VCP 0xD6 = 0x01. It sends the command five times, at intervals of 2 s.
- **Host tools stop because the display does not answer the capability probe.** The Pico writes the raw packet and does not send a probe.
- **Modern PCs have no analog output.** Rev B uses an off-the-shelf DP-to-VGA dongle.
- **The CRT uses 35 W when it is idle.** When sync stops, the Pico sends soft-off. The Pico cuts the 24 V after 30 min without sync, or when the PC turns off.
- **Earlier boards had incorrect USB wiring.** Rev B connects USB D+ and D− to ADC 21 and 22, with the return on 23.

Rev B does not have these rev A functions:

- EDID clean-up. Select 1600×1200@64.33 or 1280×1024@75 on the PC. Both are in the EDID of the CRT.
- A wake confirmation from the current.
- Inrush current sensing.
- A DDC bus of its own. Rev B shares DDC with the dongle.

## Research findings

### The ADC cable

ADC is a "MicroCross" plug with 30 pins and 5 coax pins. It carries single-link and dual-link TMDS, analog RGB, DDC, USB 1.1, a soft-power line and 25 V DC (rated 4 A, 100 W). The CRT uses only the analog half. The pinout comes from Wikipedia and pinouts.ru. We compared it with wiring that operated a real M7768 (Applefritter thread) and with the copper of Jason Olshefsky's board.

| ADC pin | Signal | Used by the CRT | Rev B connection |
| --- | --- | --- | --- |
| 1, 2 | 25 V supply | Yes | Switched 24 V (VMON), from Q1 |
| 11, 12 | 25 V return | Yes | GND |
| 3 | LED | Unclear | Not connected |
| 9 / 19 | DDC data / clock | Yes | VGA 12 / 15; the Pico through the BSS138s |
| 10 | V sync | Yes | VGA 14 |
| C3 | H sync | Yes | VGA 13 |
| C4 / C2 / C1 | Red / green / blue | Yes | VGA 1 / 2 / 3 |
| C5 | RGB and DDC return | Yes | GND |
| 13 | Soft power | Yes (button) | Pico GP11 through 4.7 kΩ, 10 kΩ pull-up to 3.3 V |
| 21 / 22 / 23 | USB D+ / D− / return | Yes | J3 (USB-C breakout) D+ / D− / GND |
| 20, 6, 16, 26 | TMDS clock return and shields | No | GND |
| 4–5, 7–8, 14–15, 17–18, 24–25, 27–30 | TMDS pairs | No | Not connected |

The DVI-to-ADC adapter from Apple cannot operate this display. It has no analog pins, and its supply is for LCDs.

### Power

Apple gives the display a maximum of 113 W, and 35 W in Energy Saver. On ADC, the G4 supplies 28 V at a maximum of 4 A. Builders tell of good results at 24 V 5 A. At 24 V, the 113 W peak is 4.7 A. Thus we use a 160 W brick (Mean Well GST160A24-R7B, 24 V 6.67 A, 4-pin DIN).

### The wake command

The display does not show a picture until the host sets DDC/CI VCP 0xD6 (power mode) to 0x01 on the analog DDC pins. This was found in the `ddcctl` source code and confirmed with the "Standby Test" of WinI2C. It was then confirmed with `monitorcontrol --set-power-mode on` on a modern AMD card through a DP-to-VGA dongle (TinkerDifferent thread). The value 0x04 sets the display to soft-off. The values 0, 2 and 3 have no effect.

Why the wake command often fails:

- The display does not answer the DDC/CI capability probe. Tools that send the probe first (Twinkle Tray, ClickMonitorDDC, plain `ddcutil detect`) stop before they send a command.
- The display accepts only VCP 0xD6 over I²C. Brightness and geometry go over USB HID.

The picture does not need USB. The wake also operates through the DVI-A/VGA port of a G4, thus it is not specific to ADC.

### Timings

The tube has an almost fixed horizontal frequency of about 80 kHz. Apple lists seven modes: 1600×1200@65, 1280×1024@75, 1056×792@96, 1024×768@99, 832×624@120, 800×600@125 and 640×480@153. Each mode near 80 kHz syncs, but only these seven modes have factory geometry. The two VESA modes that agree with them are 1600×1200@65 (175.5 MHz, 81.25 kHz) and 1280×1024@75 (135 MHz, 80.0 kHz). Both are in the 210 MHz range of the RTD2166 DAC (rev A), and the mode table in the RTD2166 datasheet lists both.

### What the service manual adds

From the Apple Service Source manual (11 March 2003):

- Apple used a 28 V DC brick and an "ADC to VGA/USB adapter board" on the test bench. This project is the same type of board.
- The factory rework software turned the unit on and off over USB ("UUT ON" / "UUT OFF"). This is a second wake path. Its protocol is not published.
- If the unit stays in the rework "on" state, it uses more power in sleep, and it degausses before the Mac starts. Thus the display keeps a power-state flag in EEPROM.

The display has an IVAD-style EEPROM with geometry for seven timing formats ("Cab_1" to "Cab_7"). Its EDID has an ID that must agree with a "magic cookie" in that EEPROM. For this reason, keep and clean the EDID of the display. Do not replace it.

### Known problems in earlier builds

- Jason Olshefsky's ADC board is passive. Most builders copied it. Its current design is dated 3 Apr 2012, and the later updates did not change the board. Its author says that the result is not reliable (the display turns off at random; he related this to the contact of the ADC connector and to temperature). A TinkerDifferent user who built it from the OSH Park shared project found DVI pin 15 (ground) connected to DVI pin 6 instead of to ground.
- On several builds, a green tint went away when a Mac started and sent colour settings over USB. The cause was a stored colour setting, not a wiring fault.
- A PowerBook and a G4 both shut down when the CRT was connected to their VGA ports. Nobody found the cause. Rev A isolated the host with its DP bridge chip. In rev B the dongle is in the same position, but the grounds are still shared.

### Interlaced 4K (the Found Tech video)

The video used an IBM P275 at 2880×2160i from an Intel iGPU (with CRU and much work on drivers), and an RTX 4080 Super for rendering. NVIDIA and AMD cannot output interlaced video.

On this monitor, the result is about 71 fields/s at 80 kHz. A width of 2880 needs approximately 300 MHz. This is more than the RTD2166 (210 MHz) and the ANX9833 (270 MHz) can supply. The realistic maximum is about 1920–2048 × 2160i. This is possible only if the iGPU outputs interlaced video over DP, the RTD2166 passes interlaced video (not documented) and the CRT accepts the sync.

We also examined the ANX9833 (270 MHz, 2-lane, 6×6 QFN-48, difficult to buy) and the Parade PS8611 (250 MHz, "not recommended for new designs"). Rev A kept the RTD2166. In rev B, interlaced output depends on the dongle.

## Circuit (rev B)

The schematic is code: [`hardware/schematic/adc_bridge.py`](../hardware/schematic/adc_bridge.py). It has 42 parts. All parts are through-hole, except two BSS138s (SOT-23). The pin numbers are checked against the KiCad 10 symbols for the Pico, IRF4905, 2N7000, BSS138 and TSR 1.

### Power

- **Input**: the Mean Well GST160A24-R7B (24 V 6.67 A, DIN-4) connects to a panel-mount Kycon KPJX-PM-4S jack on the enclosure. One 20 AWG wire goes from each cup of the jack to the J1 terminal block. The R7B plug has +V on pins 1 and 4 and −V on pins 2 and 3, one pair in each row (GST160A datasheet). In the brick, −V connects to mains earth. Kycon numbers the jack differently, with 1 and 4 on a diagonal. Thus connect the jack by position: the +V pair to J1-1, the −V pair to J1-2. See [`docs/SOLDERING.md`](SOLDERING.md#wiring-the-off-board-parts).
- **Fuse**: a 7.5 A car mini blade fuse in a Keystone 3568 holder. A 220 µF 50 V bulk capacitor is after it.
- **Display switch**: an IRF4905 P-FET (TO-220, approximately 0.45 W at 4.7 A, no heatsink). A 10 kΩ resistor holds the gate at the source voltage. A 2N7000 pulls the gate to VIN/2 through another 10 kΩ resistor (Vgs about −12 V, with a 15 V zener clamp). A 1 kΩ + 330 nF Miller network makes the turn-on slower, approximately 10–20 ms. A 100 kΩ resistor keeps the 2N7000 off until the Pico drives GP9. A 1N5822 absorbs the voltage spike from the cable at turn-off.
- **Pico supply**: a TRACO TSR 1-2450 (24 → 5 V, 1 A) supplies the VSYS pin of the Pico through a 1N5817. Thus the USB of the Pico can be connected at the same time (Pico datasheet, "Powering Pico").

### Video and DDC

- The VGA socket (DE-15 female, right angle) connects directly to the ADC: R, G and B to coax C4, C2 and C1; H sync to C3; V sync to pin 10. All grounds and RGB returns go to ground and C5.
- DDC SDA and SCL (VGA 12 and 15) connect directly to ADC 9 and 19. Thus the PC reads the EDID of the display. The Pico connects to the bus through two BSS138 level shifters (4.7 kΩ to 3.3 V and to 5 V). We do not use a 2N7000 here, because its gate threshold can be as high as 3 V. This is too near 3.3 V.
- The Pico gets copies of H and V sync through 2.2 kΩ/3.3 kΩ dividers (5 V → 3 V).
- Host +5 V (VGA pin 9) goes through a 10 kΩ/15 kΩ divider to GP26. Thus the Pico knows when the PC is on.
- The RGB tracks are about 50 mm long and 0.5 mm wide, over a ground pour. At these lengths the 75 Ω impedance of the track is not important.

### USB

A USB-C breakout module (with data lines and 5.1 kΩ CC resistors) connects to the 4-pin header J3 (VBUS not used, D−, D+, GND). From J3, the lines go to ADC 22, 21 and 23. The hub of the display has its own power.

### Pico pins

- **GP2 / GP3**: I2C1 SDA / SCL to the display DDC through the BSS138s.
- **GP7**: H sync (edge counter on PWM slice 3, channel B).
- **GP8**: V sync.
- **GP9**: 24 V to the display (high = on).
- **GP11**: front button of the display (ADC 13), active low.
- **GP13 / GP14**: green / amber LED.
- **GP15**: WAKE button on the board.
- **GP26 / GP27**: host +5 V / VIN (ADC inputs).

### ADC footprint

The footprint is `hardware/kicad/AdcBridge.pretty/ADC_JAE_DV3R035N11_RA`. [`hardware/footprints/gen_adc_footprint.py`](../hardware/footprints/gen_adc_footprint.py) makes it from Jason Olshefsky's BatchPCB Gerbers ([`reference/jason-olshefsky-gerbers/`](../reference/jason-olshefsky-gerbers/)). The script checks each hole against his drill file. The dashed Dwgs.User line of the footprint is the board edge.

## Firmware

The firmware is in Rust on the Raspberry Pi Pico, with Embassy (`embassy-rp` 0.10.0). Until 29 Oct 2026 it was in MicroPython. That version is in git history (commit `5766e61`).

- `firmware/core` is a `no_std` library with no allocator. It contains the policy (`config.rs`), the DDC/CI packets, EDID parsing and clean-up, and the state machine. The state machine gets access to the board only through a `Hardware` trait. Thus `core/tests/` run it on the PC against a simulated board (`just firmware test`).
  - The tests cover the state machine, the DDC/CI packets, the EDID functions, golden copies of the fallback EDID and its description, and the sync-rate arithmetic.
  - The state machine tests include the LED patterns, a DDC bus that is not reliable, the long-press limit, and the off switches for `off_after_ms` and `host_loss_ms`.
  - 20,000 random EDIDs cause no panic, and the clean output is always valid and stable.
  - Time is a `u64` count of milliseconds since boot, thus it cannot wrap. In the MicroPython version, `ticks_ms()` wrapped approximately each 12.4 days. This stopped its timers until we fixed it.
- `firmware/pico` binds the trait to the real pins.
  - PWM slice 3 (GP7, channel B) counts H sync in rising-edge mode. The firmware reads the count at each 100 ms step. A GPIO edge task counts V sync.
  - I2C1 runs at 50 kHz with the pull-ups of the Pico off, because the board has 4.7 kΩ pull-ups.
  - The firmware feeds the 8 s hardware watchdog at each step and during DDC retries. A panic resets the Pico.
- `firmware/edidtool` is the PC EDID tool. It uses the same EDID code. We compared its output byte for byte with the output of the MicroPython version (fallback EDID, a sanitised EDID and the report text).
- `firmware/sim` runs the built firmware in the rp2040js emulator (1.4.0) and checks it from outside.
  - The tests check that host +5 V switches GP9, that in-window sync gives exactly five correct wake packets, that sync loss gives one soft-off, that a display that never sends ACK causes FAULT, and that out-of-window sync sends nothing. If MON_EN moves to an incorrect pin, most of these tests fail.
  - rp2040js is different from the chip in four places where Embassy needs the chip behaviour. `board.js` corrects them: USB OUT buffers released too early (this stopped the executor), PWM B-input edges ignored (`&&` for `&` in `pwm.ts`), GPIO pads reset with input enable off (0x36, but the datasheet gives 0x56), and no TX_EMPTY after an I2C abort (each NACK stopped the firmware). The last three are probably rp2040js bugs. On 29 Oct 2026 nobody had reported them.
  - The emulator does not check the USB log.

### The wake packet

I2C write to 0x37: `51 84 03 D6 00 01 6F` (source 0x51, length 4, Set VCP, code 0xD6, value 0x0001, XOR checksum that includes the 0x6E destination byte). Soft-off: `51 84 03 D6 00 04 6A`. Do not send a capability request or a Get VCP request first.

### Behaviour

- The firmware turns the 24 V on when host +5 V comes on, when H or V sync starts while the display is off, or when the WAKE button on the board is pushed. V sync is necessary because an unpowered CRT holds H sync low (see "Decisions and why").
- The "host +5 V on" limit is 2.5 V. The DP-to-VGA cable in use gives only 3.1–3.3 V on VGA pin 9.
- When H sync is in the window (78–83 kHz), the firmware waits 2 s after power-up. Then it sends the wake packet five times, at intervals of 2 s. If no ACK comes, the state is FAULT, and the firmware tries again after 30 s.
- If sync stops for 2 s, the firmware sends soft-off one time. When sync starts again, it sends the wake again.
- If there is no sync for 30 min, or no host +5 V for 3 s, the firmware cuts the 24 V.
- A short push of the WAKE button on the board turns the display on or off. A short push of the front button of the display only wakes it (from STANDBY or FAULT, when H sync is in the window). It does not turn the display off. When a button is held for 5 s, the firmware logs the EDID of the display. The states are OFF, SETTLING, STANDBY, WAKING, ACTIVE, HELD_OFF and FAULT.
- LEDs: green is on when the display is on and awake, and blinks briefly in standby. Amber blinks during the wake, blinks two times for a mode out of range, and flashes quickly for a fault.

The USB port of the Pico is a serial log (`just firmware logs`). It shows the start-up line with VIN and host +5 V, each state change and each DDC write. Each 10 s it shows a status line with the state, the H and V sync rates, VIN, host +5 V and the wake count. If the PC selects bad modes, use `just firmware edid` on the PC. It changes a dumped EDID into a clean EDID for an override (CRU on Windows, `drm.edid_firmware` on Linux).

## Layout and ordering

The KiCad 10 project is `hardware/kicad/adc_bridge.kicad_pro`: 2 layers, 1.6 mm, 89 × 65 mm, with an M3 hole in each corner. After a schematic change, close the PCB editor and run `just hardware board`. This runs netlist, sync, place, route, silk and DRC. The scripts are in [`hardware/layout/`](../hardware/layout/). The design rules are the published limits of PCBWay. The net classes route at 0.16 mm clearance (0.3 mm for 24 V), so the rounding in Freerouting stays in the limits.

The placement follows the signal. The 24 V terminal and the VGA socket are on the back edge, with the USB port of the Pico next to them. The ADC receptacle is alone on the front edge. The 24 V parts go down the left side to ADC pins 1 and 2. A strip between the VGA socket and the ADC coax pins stays clear for the video, sync and DDC tracks. The 5 V module and the level shifters are between that strip and the Pico. The dividers are on the right of the Pico.

Routing:

- Freerouting 2.2.4 (AUR `freerouting-bin`) does the routing. [`hardware/layout/freeroute.py`](../hardware/layout/freeroute.py) runs it from its command line.
- The widths come from the net classes: 24 V 1.5 mm (0.3 mm clearance), GND and supplies 0.5 mm, RGB 0.5 mm, USB 0.3 mm, all other nets 0.2 mm.
- There are GND pours on both layers, with stitching vias.
- Freerouting cannot make one link with this placement: VGA pin 12 to the DDC data net, which other tracks enclose on the bottom layer. The script first lays this link as a locked top-layer track. See `FIXES` in `freeroute.py`.
- The current path of the display (J1 → fuse → Q1 → ADC pins 1 and 2, 4.7 A peak) is routed at 1.5 mm. Then a 2.5 mm pour goes over it (IPC-2221: 4.7 A, 10 °C rise, 1 oz outer copper). See `HIGH_CURRENT` in `freeroute.py`. When all 24 V tracks were 2.5 mm, five connections stayed unrouted.
- The pour keeps 0.3 mm clearance, so it is narrower where there is not sufficient space. The narrowest point is 2.1 mm, for a few millimetres where VMON goes past the pad of R1. The branches to C1, C2, D1, R1, U1 and R6 carry little current and stay at 1.5 mm. `freeroute.py` shows each point that is narrower than 2.5 mm.
- At bring-up (step 4), examine the switch and fuse area by hand.

DRC: no errors, and all pins are connected. These notices stay:

- Four GND pins (VGA 5, ADC C5, C3, U1) get fewer than two thermal spokes from the pour. GND tracks also connect them.
- Two labels touch part outlines (C3 on U1, and the "K" of D3).
- The outlines of the ADC receptacle and the terminal block go past the board edge. This is intentional.

Order: OSH Park standard 2-layer (1.6 mm, 1 oz, ENIG), $5 per square inch for three boards. They are made in the US, so there is no import duty. The design is in their limits (0.15 mm track and gap, 0.25 mm drill). Upload `adc_bridge.kicad_pcb` directly. OSH Park uses the saved zone fills, thus after a change by hand, fill the zones again (B) and save. Their 2 oz / 0.8 mm option has the same price, but it is too thin for the heavy right-angle VGA and ADC connectors. Solder all parts by hand, and solder the two BSS138s first.

Parts: [`hardware/order/parts_order.csv`](../hardware/order/parts_order.csv) gives the exact part numbers in DigiKey upload format. The brick, the DIN jack, the USB-C breakout and wire are also necessary. They are not on the board. The VGA socket is a Kycon K61X-E15S-NJ. Its drawing agrees with the pin pitch, the mounting holes and the pin order of the footprint. Its rows are 1.95 mm apart, and the rows of the footprint are 1.90 mm apart. The 1.0 mm holes accept this difference.

Video: a DP-male-to-VGA-male converter cable (bought 29 Oct 2026) connects directly to J2. It operates at the CRT's preferred mode, 1600×1200@64.33 (168.75 MHz), and at 1280×1024@75 (135 MHz). If a different cable cannot do 1600×1200, use the Delock 62967 dongle (ANX9847, rated 270 MHz) and a VGA male-to-male cable.

## Bring-up

Connect the CRT only at step 5.

1. Bare board: make sure that VIN, 5 V and 3.3 V are not shorted to ground. [`docs/CONTINUITY.md`](CONTINUITY.md) gives the full multimeter check.
2. Without the Pico: apply 24 V from a bench supply with a 0.5 A limit. Make sure that the TSR output is 5.0 V, and that there is no voltage on ADC 1 and 2.
3. Install the Pico. Hold BOOTSEL while the USB is connected, then run `just firmware flash`. The start-up line in the USB log shows VIN ≈ 24 V.
4. Connect a 10 Ω 50 W load to ADC 1 and 2, and turn the display on. The 24 V increases in approximately 10–20 ms.
5. Connect the dongle and the CRT, and set the PC to 1600×1200@64.33 or 1280×1024@75. The Pico sees approximately 80 kHz and sends the wake. The tube comes on.
6. Push the front button of the display. The log shows "front button: no action in ACTIVE" (ADC pin 13 seen), and the display stays on.
7. `lsusb` shows the hub and the HID of the display. ddcutil gets access to them over USB.

## Open items

- The DP-to-VGA cable outputs 1600×1200@64.33 (168.75 MHz, the CRT's preferred mode) and passes the EDID read, but only if the CRT has 24 V when the cable reads the EDID. Otherwise it gives its own EDID ("RGT"). See [`pc/README.md`](../pc/README.md#the-pc-sees-the-edid-of-the-crt-only-if-the-crt-has-power) and [issue #1](https://github.com/palani-johnson/adc-bridge/issues/1). The Pico sends the wake itself, thus it is not necessary for the cable to pass DDC writes. Tested 29 Nov 2026.
- ADC pin 3 (LED) is not connected in rev B. The firmware reads the front button (pin 13) through 4.7 kΩ, with a pull-up to 3.3 V.
- Interlaced modes depend on the dongle. They are not tested.
- Rev B does not use the USB "UUT ON" wake path from the service manual. Its protocol is not known.

## Decisions and why

Do not change these decisions without new evidence.

- **Rev B: off-the-shelf DP-to-VGA, a simple board soldered by hand, and a Pico. Stop work on rev A.** The board must be cheap and simple to build. No off-the-shelf ADC adapter supplies power to this CRT. Source: 27 Oct 2026.
- **A DP-male-to-VGA-male cable, not a dongle and a VGA cable.** It has fewer parts. It operates at 1600×1200@64.33 (168.75 MHz) and at 1280×1024@75. Source: 29 Oct 2026; 1600×1200 tested 29 Nov 2026.
- **Wake = Set VCP 0xD6 = 1, with no capability probe first.** The display does not answer the probe, and only D6 operates over I²C. Source: TinkerDifferent M7768 thread, ddcctl, WinI2C.
- **Power up from OFF on V sync too, not only on H sync or host +5 V.** While the CRT has no 24 V, it holds H sync at 0 V, but V sync gets through. The host +5 V of the cable stays on while the PC sleeps. Thus after the 30-minute power cut, V sync is the only signal that shows that the PC is awake again. The wake still needs H sync in the window, which shows when the CRT has power. Source: board tests, 29 Nov 2026 (H 0 kHz with the CRT unpowered, 79.98 kHz with it powered; V 75 Hz in both cases; a 20 s power cut followed by a PC wake came back to ACTIVE in 11 s).
- **The front button of the display only wakes it; it does not turn it off.** The button gives a signal on ADC pin 13 only while the display has 24 V. As an on/off switch, it turned the display off, and then the next pushes did not get to the Pico. The PC's sleep and the 30-minute power cut control the power. The WAKE button on the board stays an on/off switch. Source: board test, 29 Nov 2026 (after the 24 V cut, GP11 stayed high through two more pushes).
- **Host +5 V limit 2.5 V, not 4.0 V.** The DP-to-VGA cable gives 3.1–3.3 V on VGA pin 9. With a 4.0 V limit, the Pico never powered the display. Source: board tests, 29 Nov 2026.
- **Wake only when H sync is 78–83 kHz; five writes, no confirmation.** The tube has a fixed frequency, and rev B has no current sense. Source: Apple specifications; design decision.
- **Keep the DIN-4 brick (GST160A24-R7B), not a 24 V 5 A barrel brick.** Barrel jacks have a maximum of 5 A, and the peak is 4.7 A (113 W). Source: 27 Oct 2026.
- **Power plug: pins 1 and 4 = +V, 2 and 3 = −V.** An earlier assumption (1–2 = −) was incorrect. Source: Mean Well GST160A specification.
- **A panel-mount Kycon DIN jack and a Phoenix MKDS terminal block.** The cable then pulls on the enclosure, not on the board. Source: Kycon listing (7.5 A, 48 V).
- **USB through a USB-C breakout on a header.** The 16-pin USB-C receptacle is difficult to solder by hand. Source: design decision.
- **A Pico (not a bare RP2040) on headers; flash it again over its own USB.** No custom MCU layout and no debug probe are necessary. A pin-compatible USB-C Pico board also fits. Source: 27 Oct 2026.
- **BSS138 (not 2N7000) DDC level shifters.** The gate threshold of a 2N7000 can be as high as 3 V, which is too near 3.3 V. Source: 2N7000 datasheet limits.
- **The board goes from back to front: inputs on the back edge, the ADC alone on the front.** The board is only a converter. Source: 27 Oct 2026.
- **Route with Freerouting from its command line.** AUR `freerouting-bin` is 2.2.4, which has no MCP server (a newer release is necessary for that). Source: 28 Oct 2026.
- **Make the 24 V current path wider with 2.5 mm pours over 1.5 mm tracks.** When all tracks were 2.5 mm, 5 connections stayed unrouted. IPC-2221 gives approximately 2.5 mm for 4.7 A at a 10 °C rise. Source: 28 Oct 2026.
- **THT resistors on 7.62 mm pitch (not 10.16 mm).** This gives more space around the Pico, so all nets route. Standard 1/4 W parts bend to this pitch. Source: 28 Oct 2026.
- **Firmware in Rust (Embassy), not MicroPython.** Rust has real type checks (MicroPython ignores type hints and has no `typing`). The logic is tested on the PC without a simulated `machine` module, and the clock cannot wrap. The cost is the REPL, which the USB log replaces. Source: 29 Oct 2026.
- **OSH Park, standard 1.6 mm / 1 oz; assembly by hand.** This has the lowest total cost, with no US import duty. Assembly companies cannot get the ADC receptacle. CNC milling (Nomad 3) would need a new single-sided design. Source: 29 Oct 2026.

## Tools and notes

- In KiCad 10.0.7, the Python bindings do not operate correctly after a board save or a footprint removal in the same process. Thus `sync_netlist.py` and `freeroute.py` run each step in its own process.
- [`reference/scripts/symcheck.py`](../reference/scripts/symcheck.py) compares the pins of the design with a KiCad symbols folder: `just symcheck MCU_Module:RaspberryPi_Pico Transistor_FET:BSS138 ...`
- [`reference/scripts/trace.py`](../reference/scripts/trace.py) traces the copper connections in Jason's Gerbers (it needs shapely). We found the ADC pin map with it. [`reference/scripts/plot_fp.py`](../reference/scripts/plot_fp.py) made [`reference/adc_footprint_plot.png`](../reference/adc_footprint_plot.png).
- The GitHub mirror `KiCad/kicad-footprints` has had no updates since 2020. Get current libraries from GitLab or from distribution packages.

## References

- Apple Display Connector — https://en.wikipedia.org/wiki/Apple_Display_Connector
- ADC pinout — https://pinouts.ru/Video/apple_adc.shtml
- Apple Studio Display 17 (ADC) tech specs — https://support.apple.com/en-kz/112524
- Service Source manual — https://archive.org/download/studio17adc/studio17adc.pdf
- TinkerDifferent M7768 thread — https://tinkerdifferent.com/threads/help-needed-my-work-on-an-apple-studio-display-m7768-the-transparent-adc-crt.2184/ (page 2: VCP 0xD6 confirmed; page 3: I²C answers only D6)
- Applefritter: hacking the DVI to ADC converter — https://www.applefritter.com/node/4008
- Jason Olshefsky ADC adapter board — https://jasondoesitall.com/adc/
- TinkerDifferent ground error on that board (first post) — https://tinkerdifferent.com/threads/anyone-interested-in-vga-dvi-to-adc-adapter.1908/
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
- Kycon K61X-E15S-NJ drawing — https://www.kycon.com/Pub_Eng_Draw/K61X-E15S-NJ.pdf
- OSH Park 2-layer service — https://docs.oshpark.com/services/two-layer/
- Delock 62967 — https://www.delock.com/produkt/62967/merkmale.html
- Milling PCBs on a Nomad 3 — https://thomer.com/pcb-nomad3/
- Littelfuse 452/454 datasheet — https://littelfuse.com/%7E/media/electronics/datasheets/fuses/littelfuse_fuse_452_454_datasheet.pdf.pdf
- TRACO TSR 1 — https://www.tme.eu/html/EN/converter-dc-dc-traco-power/ramka_14978_EN_pelny.html
- monitorcontrol CLI — https://monitorcontrol.readthedocs.io/en/stable/cli.html
- Analogix ANX9833 brief — https://www.analogix.com/system/files/ANX9833_product_brief_1.pdf
- Parade PS8611 — https://www.paradetech.com/?p=139
- Apple Studio 17 ADC GUI (geometry over USB) — https://github.com/mega-calibrator/GUI-for-apple-studio-17-ADC
- ddcutil USB monitors — https://www.ddcutil.com/usb/
- Raspberry Pi Pico datasheet (powering, pinout) — https://datasheets.raspberrypi.com/pico/pico-datasheet.pdf
- Keystone 3568 mini blade fuse holder — http://www.keyelco.com/product-pdf.cfm?p=306
