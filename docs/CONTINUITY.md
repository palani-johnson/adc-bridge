# Checking the board with a multimeter

Do this check after soldering and before the first power-on. Its usual names are a "continuity check" or "buzzing out" the board. It finds three types of fault: shorts between the supply rails, parts fitted the wrong way round, and joints that do not connect. All tests are done with **no power on the board**. The nets and pin numbers below come from [`hardware/out/connections.md`](../hardware/out/connections.md), and the pin positions come from [`hardware/kicad/adc_bridge.kicad_pcb`](../hardware/kicad/adc_bridge.kicad_pcb).

This guide assumes that the Pico is soldered on and that the fuse can be removed. If the Pico is not fitted yet, skip the tests that touch a Pico pin.

## Before starting

- Disconnect everything: the 24 V brick, the DP-to-VGA cable, the USB-C breakout wires, the ADC cable and the Pico's own USB.
- Pull the fuse out of F1. It goes back in at section 2.
- Set the meter to continuity (the beep mode) and touch the two probes together. It must beep. Then set the meter to resistance (Ω) and touch the probes together again. Note the value (usually 0.1–0.5 Ω): this is the resistance of the leads.
- Hold the board as in [`docs/SOLDERING.md`](SOLDERING.md#how-to-hold-the-board): component side up, back edge (VGA socket, J1) at the far side, front edge (ADC receptacle J4) at the near side.

### How to read the results

- **Beep**: the two points connect (less than about 30 Ω, which depends on the meter).
- **No beep**: they do not connect, or they connect through a resistor.
- **OL**: the meter shows "OL" or "1" at the left of the display. This means open, or more than the range.
- **Red probe first.** Where a test says "A → B", put the red probe on A and the black probe on B. Some readings go through a diode or the Pico, and then the direction changes the result.
- **Capacitors charge.** On a supply rail the meter can beep for a moment, or show a low value that then climbs for some seconds. This is normal. A fault is a beep that does not stop, or a value that stays below the limit.
- Values for resistor paths are approximate. A value within about 10 % of the expected value is good. Where a path goes into a Pico pin, a value that is a little lower is also good.

## Where to put the probes

Most points are easy to touch from the top of the board:

- **GND**: the left screw of J1 (the terminal block). Use this point each time a test says GND.
- **J1 +**: the right screw of J1.
- **Q1** (the big TO-220 transistor, standing up at the left edge): its three legs run front to back. The **front leg** is the gate, the **middle leg** is VMON (the switched 24 V that goes to the display), and the **back leg** is VIN (24 V after the fuse).
- **Q2** (the small 2N7000 right of D1): the **front leg** is GND, the **middle leg** is the gate, and the **back leg** goes to R2.
- **D2** (the big diode behind the ADC): the **left lead** (band end) is VMON. The right lead is GND.
- **D3** (back-right corner, right of the Pico): the **back lead** is +5 V, the **front lead** (band end) is the Pico's VSYS.
- **D4, D5** (the LEDs): the long leg (back) is the anode, the short leg (front, square pad) is the cathode.
- **J3** (the 4-pin header): pins 1 to 4 from left to right. Pin 1 is the square pad.
- **Pico pins**: touch the top of the header pin or the Pico's edge pad. The left row is pins 1 to 20, from back to front (pin 1 is next to the USB connector). The right row is pins 21 to 40, from front to back (pin 40 is next to the USB connector). The Pico pins this guide uses:
  - Left row, counted from the back: pin 4 (4th), 5 (5th), 10 (10th), 11 (11th), 12 (12th), 15 (15th), 17 (17th), 19 (19th), 20 (20th, the last one).
  - Right row, counted from the back: pin 39 VSYS (2nd), 38 GND (3rd), 36 3V3 (5th), 32 (9th), 31 (10th).

The VGA socket (J2) and ADC receptacle (J4) pins are only on the **underside**. To see them, turn the board over **sideways** (move the left edge over to the right). Then the ADC is still at the near side and the VGA socket is still at the far side, but left and right are mirrored. On both connectors, **pin 1 is the square pad**. Find it first, then count from it.

The maps below show each pad with its pin number and its net (`nc` = not connected). The top view is the board as it lies component side up. The underside view is the board turned over sideways, as it is during these tests. In both, the back edge is at the top. `just hardware pinmap` makes the maps from the KiCad board.

### VGA socket J2

| Top (component side)                                                         |
| ---------------------------------------------------------------------------- |
| ![J2 pads seen from the top, with pin numbers and nets](img/pins-j2-top.svg) |

| Underside (turned over sideways)                                                      |
| ------------------------------------------------------------------------------------- |
| ![J2 pads seen from the underside, with pin numbers and nets](img/pins-j2-bottom.svg) |

The middle row is offset by half a pin. The two big holes at the ends (SH) are the mounting posts (ground).

### ADC receptacle J4

| Top (component side)                                                         |
| ---------------------------------------------------------------------------- |
| ![J4 pads seen from the top, with pin numbers and nets](img/pins-j4-top.svg) |

| Underside (turned over sideways)                                                      |
| ------------------------------------------------------------------------------------- |
| ![J4 pads seen from the underside, with pin numbers and nets](img/pins-j4-bottom.svg) |

The signal pins are only 1.9 mm apart, so use sharp probe tips and touch the pad, not the gap. C1 to C5 are the six smaller pins in a group, at the left in the underside view. C5 has two pins (one above the group, one below). The two big holes at the ends (S) are the shell tabs (ground). The two dark holes without copper are the locating pegs of the receptacle.

### Pico A1

Each pin shows its Pico name (GP0, GND, 3V3 and so on) and its net on the board. In the top view, the green shape is the Pico, with its USB connector at the back edge.

| Top (component side)                                                                           |
| ---------------------------------------------------------------------------------------------- |
| ![Pico pads seen from the top, with pin numbers, Pico pin names and nets](img/pins-a1-top.svg) |

| Underside (turned over sideways)                                                                        |
| ------------------------------------------------------------------------------------------------------- |
| ![Pico pads seen from the underside, with pin numbers, Pico pin names and nets](img/pins-a1-bottom.svg) |

## 1. Supply rails: no shorts

**Do not apply power until every test in this section passes.** A short here can burn a part, a track or the brick. Use resistance mode.

- [ ] **J1 + → GND** (fuse out): OL. Nothing is connected to J1 + other than the fuse holder.
- [ ] **Q1 back leg (VIN) → GND**: the value climbs while C1 charges, then settles above about 10 kΩ (the 100 k + 10 k divider is the lowest path, so it stays at or below about 110 kΩ). Fault: less than 1 kΩ.
- [ ] **D3 back lead (+5 V) → GND**: settles at a few hundred ohms or more (the Pico is a load on this rail through D3). Fault: less than about 50 Ω.
- [ ] **Pico pin 39 (VSYS) → pin 38 (GND)**: same as +5 V, a few hundred ohms or more. Fault: less than about 50 Ω.
- [ ] **Pico pin 36 (3V3) → pin 38 (GND)**: a few hundred ohms or more. Fault: less than about 50 Ω.
- [ ] **Q1 back leg (VIN) → D3 back lead (+5 V)**: more than 1 kΩ. Fault: a low value, which can mean a solder bridge at U1 or U1 fitted the wrong way round. Do not power the board: 24 V on the 5 V rail destroys the Pico.
- [ ] **D2 left lead (VMON) → GND**: OL, or a high value. VMON goes to ADC pins 1 and 2, which sit next to ground pins 11 and 12. Fault: a beep or a low value.

## 2. Fuse and 24 V path

Put the fuse back into F1. Use continuity mode.

- [ ] **J1 + → Q1 back leg (VIN)**: beep. This is the path through the fuse. No beep: check the F1 joints and that the fuse sits fully in the holder.
- [ ] **J1 + → GND**: in resistance mode, the same as the "Q1 back leg → GND" test in section 1.
- [ ] **D2 left lead → ADC pin 1** and **D2 left lead → ADC pin 2**: beep.
- [ ] **Q1 middle leg → D2 left lead**: beep.

## 3. Parts the right way round

Use diode mode (the diode symbol on the dial). The meter shows a voltage, in volts or millivolts. Do each test in the direction given, then swap the probes and check that the other direction shows OL (or a much higher value).

- [ ] **D2: GND → D2 left lead**: about 0.15–0.35 V. Reversed: OL.
- [ ] **D3: D3 back lead → D3 front lead**: about 0.15–0.35 V (a Schottky diode). Fault: about 0.6–0.7 V means that D1 (zener) and D3 are swapped. Reversed: OL or a higher value (the Pico is on the other side).
- [ ] **Q1: Q1 middle leg → Q1 back leg**: about 0.4–0.7 V. This is the diode inside the IRF4905. Fault: close to 0 V means Q1 is shorted or bridged, and then the display gets 24 V all the time. OL in both directions: check Q1's joints and that its metal tab faces the left board edge.
- [ ] **Q2: GND → Q2 back leg**: about 0.5–0.7 V (the diode inside the 2N7000). OL in both directions: check Q2's joints and that its flat face is toward the right.
- [ ] **Q3: Pico pin 4 → VGA pin 12**: about 0.4–0.7 V (the diode inside the BSS138).
- [ ] **Q4: Pico pin 5 → VGA pin 15**: about 0.4–0.7 V.
- [ ] **D4: long leg → short leg**: about 1.8–2.5 V, and the LED can glow faintly. Reversed: OL.
- [ ] **D5: long leg → short leg**: about 1.7–2.2 V. Reversed: OL.

Some meters cannot make a green LED glow. If D4 shows OL in both directions, look at it: the short leg and the flat side of the rim must be toward the front edge.

The meter cannot check the electrolytic capacitors or U1 for direction. Look again: C1, C3 and C4 have the long leg in the square "+" pad and the stripe on the right; U1 has pin 1 (Vin) in the square front pad.

## 4. Resistors and the Pico joints

Use resistance mode. Each test goes through one resistor, so it also checks the solder joints at each end. Put the red probe on the first point.

Display switch:

- [ ] **Q1 back leg → Q1 front leg**: about 10 kΩ (R1). Fault: a low value means D1 is the wrong way round.
- [ ] **Q1 front leg → Q2 back leg**: about 10 kΩ (R2).
- [ ] **Pico pin 12 → Q2 middle leg**: about 100 Ω (R3).
- [ ] **Q2 middle leg → GND**: about 100 kΩ (R4).

Sense dividers:

- [ ] **VGA pin 13 → Pico pin 10**: about 2.2 kΩ (R10).
- [ ] **Pico pin 10 → GND**: about 3.3 kΩ (R11).
- [ ] **VGA pin 14 → Pico pin 11**: about 2.2 kΩ (R12).
- [ ] **Pico pin 11 → GND**: about 3.3 kΩ (R13).
- [ ] **VGA pin 9 → Pico pin 31**: about 10 kΩ (R8).
- [ ] **Pico pin 31 → GND**: about 15 kΩ (R9).
- [ ] **Pico pin 32 → GND**: about 10 kΩ (R7).
- [ ] **Q1 back leg → Pico pin 32**: about 100 kΩ (R6). The value can drift while C1 charges.
- [ ] **ADC pin 13 → Pico pin 15**: about 4.7 kΩ (R18).
- [ ] **Pico pin 15 → Pico pin 36**: about 10 kΩ (R19).

I²C pull-ups:

- [ ] **Pico pin 4 → Pico pin 36**: about 4.7 kΩ (R14).
- [ ] **Pico pin 5 → Pico pin 36**: about 4.7 kΩ (R16).
- [ ] **VGA pin 12 → D3 back lead**: about 4.7 kΩ (R15).
- [ ] **VGA pin 15 → D3 back lead**: about 4.7 kΩ (R17).

LEDs and button:

- [ ] **Pico pin 17 → D4 long leg**: about 330 Ω (R20).
- [ ] **Pico pin 19 → D5 long leg**: about 330 Ω (R21).
- [ ] **Pico pin 20 → GND** in continuity mode: no beep. Hold the WAKE button (SW1) down: beep.

## 5. Signal paths, VGA to ADC

Use continuity mode. Each pair must beep. No beep means a joint that does not connect, at one of the two ends.

- [ ] VGA 1 (red) → ADC C4
- [ ] VGA 2 (green) → ADC C2
- [ ] VGA 3 (blue) → ADC C1
- [ ] VGA 13 (H sync) → ADC C3
- [ ] VGA 14 (V sync) → ADC 10
- [ ] VGA 12 (SDA) → ADC 9
- [ ] VGA 15 (SCL) → ADC 19
- [ ] J3 pin 3 (D+) → ADC 21
- [ ] J3 pin 2 (D−) → ADC 22

## 6. Ground pins

Use continuity mode, with one probe on GND. Each pin must beep.

- [ ] VGA 5, 6, 7, 8, 10 and both mounting posts
- [ ] ADC 6, 11, 12, 16, 20, 23, 26
- [ ] ADC C5 (both pins) and both shell tabs (S)
- [ ] J3 pin 4
- [ ] Pico pins 3, 8, 13, 18, 23, 28, 33, 38

## 7. No bridges between neighbours

Use continuity mode. None of these may beep. They are the pairs of pins that sit next to each other and carry different signals. A beep means a solder bridge: look at that pair with the magnifier and remove the bridge with flux and a clean tip, or with solder wick.

Each signal to GND (probe the pin, then GND):

- [ ] VGA 1, 2, 3, 9, 12, 13, 14, 15
- [ ] ADC 9, 10, 13, 19, 21, 22, C1, C2, C3, C4
- [ ] J3 pins 2 and 3

The sync pins (VGA 13, 14) read about 5.5 kΩ to GND and VGA 9 reads about 25 kΩ, through their dividers. That does not beep and is correct.

Signal to signal:

- [ ] VGA 1 → 2, 2 → 3
- [ ] VGA 12 → 13, 13 → 14, 14 → 15
- [ ] VGA 9 → 3, 9 → 13, 9 → 14
- [ ] ADC 9 → 10, 9 → 19, 10 → 19, 21 → 22
- [ ] ADC C1 → C2, C3 → C4, C1 → C3, C2 → C4
- [ ] J3 pin 2 → pin 3
- [ ] Pico: each pin used in this guide → the pins on each side of it. The two BSS138s (Q3, Q4) also: look at them with the magnifier, as their pins are too small to probe one by one.

## If a test fails

- First touch the probes together, then do the test again with firm contact. Oxide and flux can stop the probe making contact. Clean the point with isopropyl alcohol.
- For a short: find the two nets in [`hardware/out/connections.md`](../hardware/out/connections.md), then look for a bridge between pins of those two nets. The VGA, ADC, Pico headers and BSS138s are the most likely places.
- For an open path: touch the probe to the pin itself, not the pad, at each end. If the pin does not connect but the pad does, reflow that joint with a little flux and solder.
- For a value that is very different from the expected value: check the resistor's value against [step 2 of `docs/SOLDERING.md`](SOLDERING.md#step-2-resistors-21). Resistors that look the same are easy to swap.

When all sections pass, go to ["Bring-up" in `docs/DESIGN.md`](DESIGN.md#bring-up), and follow the notes in ["Checking the work" in `docs/SOLDERING.md`](SOLDERING.md#checking-the-work) for a board with the Pico already fitted.
