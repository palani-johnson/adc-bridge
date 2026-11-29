# Soldering the ADC bridge (rev B)

This is the step-by-step procedure to solder the board by hand. The part numbers are in [`hardware/order/parts_order.csv`](../hardware/order/parts_order.csv). [`docs/DESIGN.md`](DESIGN.md) tells what each part does. The positions and pin orientations below come from [`hardware/kicad/adc_bridge.kicad_pcb`](../hardware/kicad/adc_bridge.kicad_pcb).

## How to hold the board

Hold the board with the component side up (the side with the white part labels) and the **back edge away from you**. The back edge has the VGA socket (J2), the green terminal block (J1) and the USB port of the Pico. The **front edge, toward you**, has the large ADC receptacle (J4). In this procedure, "left" and "right" are as you see them from this position.

![Front of the board: silkscreen and pads, back edge at the top](img/silkscreen.png)

This is the front silkscreen and pads of the board, made from the KiCad file (`just hardware silk-png`). The back edge is at the top. Square pads are pin 1: the cathode (band) end of the diodes and LEDs, and the + end of the electrolytic capacitors. On each electrolytic capacitor, the shaded half of the circle is the − side.

## Before you start

- Tools:
  - a soldering iron at approximately 330–350 °C for leaded solder (370 °C for lead-free solder)
  - a chisel tip or a conical tip
  - thin solder (0.5–0.8 mm) and flux
  - flush cutters and tweezers
  - a multimeter
  - a magnifier or a phone camera to examine the joints
- Work in an area with good airflow. Wash your hands after you touch leaded solder.
- Sort the parts by reference (R1, R2, ...) before you solder. You can use tape or an egg carton with labels.
- **Measure each resistor with the multimeter before you install it.** Blue 1 % resistors have five colour bands that are difficult to read. Also, the bands of 100 Ω, 1 k, 10 k and 100 k all start with brown-black-black.
- The BSS138s, the IRF4905 and the 2N7000 are MOSFETs. Static electricity can damage them. Touch a grounded object before you touch them. Keep them in their packages until their step.
- The general procedure for a through-hole part:
  1. Push the part in flat.
  2. On the back, bend the leads out a small distance, so the part stays in position.
  3. Turn the board over.
  4. Heat the pad and the lead together for 1–2 s.
  5. Put solder into the joint, not onto the iron.
  6. Remove the solder, then the iron.
  7. Make sure that the joint is a shiny cone around the lead.
  8. Cut the lead just above the joint.
- Pins on the large copper areas (ground and 24 V) need more time to heat. Hold the iron there longer (3–5 s), until the solder flows into the hole. A dull drop of solder on top of the hole is a cold joint.

Solder the parts in the sequence below. Install the low parts first, so the board stays flat on the bench while you work.

## Step 1: BSS138 level shifters (Q3, Q4), surface mount

These are the only surface-mount parts. Solder them first, while the board is empty.

- Location: just in front of (toward you from) the right end of the VGA socket, on the left of the TSR module (U1). Q3 is nearer to the back edge.
- Orientation: a SOT-23 fits only one way. The single pin goes toward the back edge, and the two pins go toward you.
- Procedure:
  1. Put a small quantity of solder on one of the two front pads.
  2. Hold the part with tweezers. Heat that pad again and move the part into position.
  3. Make sure that the part is flat and straight on all three pads.
  4. Solder the other two pins.
  5. Add a small quantity of flux to the first pin and heat it again.

- [ ] Q3
- [ ] Q4
- [ ] Examine the pins with the magnifier. Make sure that no solder connects two pins.

## Step 2: resistors (21)

Resistors have no polarity. You can install them in each direction. The holes are 7.62 mm apart, which is a little less than usual. Thus bend each lead at a right angle, approximately 0.5 mm from the body.

| Ref | Value | Colour bands (5-band 1 %)       | Where                                                |
| --- | ----- | ------------------------------- | ---------------------------------------------------- |
| R1  | 10 k  | brown black black red brown     | left, standing front-to-back next to D1              |
| R2  | 10 k  | brown black black red brown     | left edge, middle of the stack of three              |
| R3  | 100 Ω | brown black black black brown   | left, right of the stack, level with R5/R2           |
| R4  | 100 k | brown black black orange brown  | left edge, bottom of the stack (nearest you)         |
| R5  | 1 k   | brown black black brown brown   | left edge, top of the stack                          |
| R6  | 100 k | brown black black orange brown  | right edge, inner column, upper                      |
| R7  | 10 k  | brown black black red brown     | right edge, outer column, upper                      |
| R8  | 10 k  | brown black black red brown     | right edge, inner column, middle                     |
| R9  | 15 k  | brown green black red brown     | right edge, outer column, middle                     |
| R10 | 2.2 k | red red black brown brown       | right edge, lower, front-to-back                     |
| R11 | 3.3 k | orange orange black brown brown | front-right corner, right one of the pair            |
| R12 | 2.2 k | red red black brown brown       | front-right, nearest the front edge                  |
| R13 | 3.3 k | orange orange black brown brown | front-right, left one of the pair                    |
| R14 | 4.7 k | yellow violet black brown brown | middle, first of the stack of four left of the Pico  |
| R15 | 4.7 k | yellow violet black brown brown | same stack, third                                    |
| R16 | 4.7 k | yellow violet black brown brown | same stack, second                                   |
| R17 | 4.7 k | yellow violet black brown brown | same stack, fourth (nearest you)                     |
| R18 | 4.7 k | yellow violet black brown brown | left of middle, front-to-back, near the ADC          |
| R19 | 10 k  | brown black black red brown     | left of middle, front-to-back, below the WAKE button |
| R20 | 330 Ω | orange orange black black brown | middle, front-to-back, just right of the LEDs        |
| R21 | 330 Ω | orange orange black black brown | front, left of R13, below the Pico                   |

Use these totals as a check: 10 k ×5, 4.7 k ×5, 100 k ×2, 2.2 k ×2, 3.3 k ×2, 330 Ω ×2, 100 Ω, 1 k, 15 k.

- [ ] All 21 resistors installed. Each one measured first.

## Step 3: diodes (D1, D2, D3)

Diodes have a polarity. The **stripe (band) on the body is the cathode**. On the board, the cathode goes in the **square pad**, at the end where the silkscreen shows the band.

D1 and D3 have the same size, and both are black. Read the printing: **D1 is the 15 V zener 1N4744A**, and **D3 is the 1N5817**. If you install them in the incorrect positions, the display switch and the Pico supply do not operate.

| Ref | Part                      | Where                                               | Band goes          |
| --- | ------------------------- | --------------------------------------------------- | ------------------ |
| D1  | 1N4744A (15 V zener)      | left, front-to-back, right of R1                    | toward you (front) |
| D2  | 1N5822 (big, thick leads) | front-left, left-to-right, just behind the ADC      | to the left        |
| D3  | 1N5817                    | back-right corner, right of the Pico, front-to-back | toward you (front) |

- [ ] D1
- [ ] D2 (it needs more heat, because its leads are thick)
- [ ] D3

## Step 4: small parts

- **C2**, 330 nF ceramic (small, flat): back-left, on the right of the fuse holder. You can install it in each direction.
- **SW1**, WAKE push button: on the left of the middle. It has four legs and fits two ways. Both ways are correct. Push it in until it snaps flat.
- **Q2**, 2N7000 (small, black, three legs): on the left, on the right of D1. Put the **flat face toward the right**. Its three pins go from front to back. The square pad (source) is the pad toward you. Leave approximately 3 mm of leg below the body.
- **J3**, 4-pin header (break 4 pins off a 40-pin strip): front-left, just behind D2. Put the short pins into the board, with the long pins up. Pin 1, the square pad on the left, is VBUS, which is not used.

- [ ] C2
- [ ] SW1
- [ ] Q2
- [ ] J3

## Step 5: LEDs (D4, D5)

- Location: in the middle, just on the left of R20. D4 (green) is nearer to the back edge. D5 (yellow) is nearer to you.
- Orientation: the **short leg and the flat side of the rim are the cathode**. The cathode goes in the **square pad, toward you**. The long leg goes toward the back edge.
- Height: install the LEDs flat on the board, unless your enclosure needs them higher to reach a hole. They are 5.08 mm apart, so keep them straight.

- [ ] D4 green
- [ ] D5 yellow

## Step 6: electrolytic capacitors (C3, C4, C1)

Electrolytic capacitors have a polarity. The **long leg is +**. It goes in the **square pad** with the "+" mark. The stripe on the can shows the **− side**. On this board, each electrolytic capacitor has + on the **left** and the stripe on the **right**.

| Ref | Value                    | Where                                                                   |
| --- | ------------------------ | ----------------------------------------------------------------------- |
| C4  | 22 µF 10 V (small)       | just in front of (toward you from) the TSR module, left one of the pair |
| C3  | 10 µF 50 V (small)       | right one of the pair                                                   |
| C1  | 220 µF 50 V (big, 10 mm) | back-left, between the fuse holder and the VGA socket                   |

**WARNING: an electrolytic capacitor that you install backward can vent or burst when you apply power. Examine each one two times.**

- [ ] C4
- [ ] C3
- [ ] C1

## Step 7: power parts (U1, Q1, F1, J1)

**U1, TRACO TSR 1-2450 (5 V module)**

- Location: on the back edge, on the right of Q3/Q4, just on the left of the Pico.
- Orientation: pin 1 (Vin) goes in the **square pad, the pin nearest to you**. The body of the module is above the silkscreen box, which is mostly on the **left** of the pins. Compare pin 1 with the mark on the module. **If you install U1 backward, it puts 24 V on the 5 V side, and this destroys it.**

**Q1, IRF4905 (large TO-220 transistor)**

- Location: on the left edge, standing up, between the fuse holder and the stack of resistors.
- Orientation: its three pins go from front to back. The **metal tab is toward the left edge of the board**, and the printed face is toward the right, into the board. The gate (pin 1, square pad) is the pin nearest to you. Install it straight up, with the body a few millimetres above the board.

**F1, fuse holder (Keystone 3568)**

- Location: the back-left corner. It has four pins. It is symmetrical (one clip across each pair of holes), so you can install it in each direction.
- Use much heat and solder, because the full 24 V current goes through it. **Do not install the fuse** until the power test in ["Checking your work"](#checking-your-work).

**J1, green terminal block**

- Location: the back-left edge. The wire openings point **off the back edge**.
- Hold it flat against the board while you solder the first pin. Then make sure that it is correct before you solder the second pin.

- [ ] U1
- [ ] Q1
- [ ] F1 (no fuse yet)
- [ ] J1

## Step 8: Pico headers (A1)

You solder the Pico on after the power test, but you install its headers now. If you use the Pico as a jig, the headers stay straight:

1. Break two 20-pin lengths off the header strip.
2. Push them, with the short pins down, into the two rows of Pico holes on the board.
3. Put the Pico on top, **but do not solder it**. Its USB connector points to the **back edge**. Its pin 1 (marked on the Pico, next to the USB connector) is above the square pad, at the back-left of the footprint.
4. Turn the assembly over. Solder all 40 header pins on the **bottom of the board**.
5. Lift the Pico off again.

- [ ] Both header rows soldered to the board, Pico removed.

## Step 9: VGA socket (J2) and ADC receptacle (J4)

Install the two large connectors last. Both have pins that are near together, so solder bridges are the risk.

**J2, VGA socket**

- Location: the back edge, in the middle. It fits only one way. The two mounting posts snap into the large holes.
- Push it fully down, so it is flat. Solder the two mounting posts first (they need much heat). Then solder the 15 pins in their offset rows.

**J4, ADC receptacle**

- Location: the front edge, with the opening off the front edge. It fits only one way.
- Its 30 signal pins are only approximately 1.9 mm apart. Use thin solder and a fine tip, and add flux.
- Solder two pins at opposite ends first. Make sure that the receptacle is flat before you solder the other pins. Then solder the 5 coax pins (C1–C5) and the two shell tabs, which need much heat.

- [ ] J2 mounting posts and 15 pins
- [ ] J4 all pins, coax pins and shell tabs

## Checking your work

This is the finished board, held as in the map at the top (back edge up). In this photo, the Pico is already soldered on and the fuse is installed. The steps below tell you what to do in that case.

![The soldered board, back edge up, matching the silkscreen map](img/board-soldered.jpg)

Before you apply power:

1. Examine each joint with the magnifier. Look most carefully at the VGA and ADC pins, the Pico headers and the BSS138s. Remove each bridge with flux and a clean iron tip, or with solder wick.
2. Check the board with the multimeter as in [`docs/CONTINUITY.md`](CONTINUITY.md): no shorts on the supply rails, parts in the correct direction, all paths connected and no bridges between adjacent pins.
3. Examine the polarity of these parts again: D1–D5, C1/C3/C4, Q1, Q2, U1.

Then do the [Bring-up in `docs/DESIGN.md`](DESIGN.md#bring-up). Do steps 1 and 2 of the bring-up **without the Pico**: install the fuse, apply 24 V, and make sure that the TSR output is 5.0 V and that ADC pins 1 and 2 have no voltage. If you do not have a bench supply with a current limit, use the Mean Well brick with the fuse installed. If a part becomes hot or you smell burning, disconnect the power immediately. Only after these steps, solder the Pico onto its headers (all 40 pins from the top), and continue with step 3 of the bring-up.

If the Pico is already soldered on, do steps 1 and 2 of the bring-up with the Pico installed. The TSR 1-2450 is a regulated module, so the risk is small. Measure the 5 V at the left pad of C4, not at the TSR pins. During the first seconds, watch the LED of the Pico, and touch U1, D3 and the Pico. If a part becomes hot, disconnect the power immediately. The correct result is 5.0 V at C4 (the TSR output, before D3).

## Wiring the off-board parts

![Pin diagram: the brick plug and DIN jack, and J3 to the USB-C breakout](img/off-board-pins.png)

- **J1, 24 V in**: the left terminal is ground, and the right terminal is +24 V (J1 pin 1, the square pad, is +24 V). Do not put solder on stranded wire that goes into a screw terminal, because the solder moves and the screw becomes loose. Use a ferrule or bare twisted strands.
- **The 4 cups of the DIN jack are two pairs.** Hold the jack as in the diagram: solder cups toward you, mounting ears on the left and right, and the two cups that are nearer together (A, B) at the top.
  - **Right pair, B + D = +24 V (red). Left pair, A + C = ground (black).** The OnLogic pinout for the same socket (mating plug Kycon KPPX-4P) is from the front, with the nearer pins at the top. It shows DC+ on the two left pins and DC− on the two right pins. From the back, the sides change.
  - **Wire: 20 AWG silicone stranded wire, one wire for each cup.** The cups accept a maximum of 18 AWG, which is a tight fit. Twist the two red wires together into the right terminal of J1, and the two black wires into the left terminal. Two 20 AWG wires on each side carry more current than one 18 AWG wire. Put heat-shrink over each cup before you solder.
  - **WARNING: never connect A to B** (the near cups: one is +24 V and one is ground), and never connect a diagonal (A–D or B–C). Each of these causes a short circuit on the brick.
  - **Do not use the pin numbers.** Mean Well numbers the plug 1+4 = +V and 2+3 = −V, but Kycon numbers the jack differently, with 1 and 4 on a diagonal.
  - **Measure with a meter before you solder.** Before you solder anything, connect the brick to the jack and turn it on. Set the meter to DC volts. A to C must show 0 V, and B to D must show 0 V (these are the pairs). Put the black probe on A and the red probe on B. The meter must show **+24 V**. If it shows −24 V, stop: the pairs are the other way round, so change the colours.
  - **After you solder, before you connect the brick:** set the meter to continuity. Each red wire must beep to the right screw of J1, and each black wire to the left screw. Red to black must not beep.
- **J3, USB**: from the USB-C breakout, pin 2 = D−, pin 3 = D+, pin 4 = GND. Pin 1 (square, left) is VBUS. Do not connect it. On the breakout, use the pins with the labels D−, D+ and GND. Do not connect VBUS, CC1, CC2 and SBU.
- More details: ["Wiring off the board" in `README.md`](../README.md#wiring-off-the-board).
