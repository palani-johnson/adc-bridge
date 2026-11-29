# Soldering the ADC bridge (rev B)

Step-by-step assembly for the hand-soldered board. Part numbers are in
`hardware/order/parts_order.csv`; what each part does is in `docs/DESIGN.md`. Positions and pin
orientations below were read from `hardware/kicad/adc_bridge.kicad_pcb`.

## How to hold the board

Hold it component side up (the side with the white part labels) with the **back edge away from
you**. The back edge has the VGA socket (J2), the green terminal block (J1) and the Pico's USB
port. The **front edge, toward you**, has the big ADC receptacle (J4). "Left" and "right" below
are as seen from this position.

![Front of the board: silkscreen and pads, back edge at the top](img/silkscreen.png)

The board's front silkscreen and pads, rendered from the KiCad file (`just hardware silk-png`),
with the back edge at the top. Square pads are pin 1: the cathode (band) end of the diodes and
LEDs, + on the electrolytics. The shaded half of each electrolytic's circle is its − side.

## Before you start

- Tools: iron at about 330–350 °C for leaded solder (370 °C for lead-free), a chisel or
  conical tip, thin solder (0.5–0.8 mm), flux, flush cutters, tweezers, a multimeter, and a
  magnifier or phone camera for checking joints.
- Work in a ventilated spot; wash your hands after handling leaded solder.
- Sort the parts by reference (R1, R2, ...) before soldering. Tape or a labelled egg carton works.
- **Measure every resistor with the multimeter before fitting it.** Blue 1 % resistors have five
  colour bands that are hard to read, and 100 Ω, 1 k, 10 k and 100 k all start brown-black-black.
- The BSS138s, IRF4905 and 2N7000 are MOSFETs, which static can damage: touch something grounded
  before handling them, and keep them in their packaging until their step.
- General method for a through-hole part: push it in flat, bend the leads out slightly on the back
  so it stays put, flip the board, heat the pad and lead together for 1–2 s, feed solder into the
  joint (not onto the iron), remove the solder then the iron. A good joint is a shiny cone
  wrapping the lead. Clip the lead just above the joint.
- Pins on the big copper areas (ground and 24 V) take longer to heat. Hold the iron longer
  (3–5 s) until the solder flows into the hole; a dull blob sitting on top is a cold joint.

Solder in the order below: low parts first, so the board lies flat on the bench while you work.

## Step 1: BSS138 level shifters (Q3, Q4), surface mount

The only surface-mount parts. Do them first while the board is bare.

- Location: just in front of (toward you from) the right end of the VGA socket, left of the TSR
  module (U1). Q3 is the one nearer the back edge.
- Orientation: a SOT-23 fits only one way. The single pin goes toward the back edge, the two
  pins toward you.
- Method: put a little solder on one of the two front pads. Hold the part with tweezers, reheat
  that pad and slide the part into place. Check it sits flat and square on all three pads, then
  solder the other two pins. Touch up the first pin with a little flux.

- [ ] Q3
- [ ] Q4
- [ ] Check with the magnifier: no solder bridging any two pins.

## Step 2: resistors (21)

None has a polarity; either direction is fine. The holes are 7.62 mm apart, a little tighter
than usual, so bend each lead at a right angle about 0.5 mm from the body.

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

Totals as a check: 10 k ×5, 4.7 k ×5, 100 k ×2, 2.2 k ×2, 3.3 k ×2, 330 Ω ×2, 100 Ω, 1 k, 15 k.

- [ ] All 21 fitted, each one measured first.

## Step 3: diodes (D1, D2, D3)

These have a polarity. The **stripe (band) on the body is the cathode**. On the board it goes to
the **square pad**, the end with the band drawn in the silkscreen.

D1 and D3 are the same size and both black. Read the printing: **D1 is the 15 V zener 1N4744A**,
**D3 is the 1N5817**. Swapping them breaks both the display switch and the Pico supply.

| Ref | Part                      | Where                                               | Band goes          |
| --- | ------------------------- | --------------------------------------------------- | ------------------ |
| D1  | 1N4744A (15 V zener)      | left, front-to-back, right of R1                    | toward you (front) |
| D2  | 1N5822 (big, thick leads) | front-left, left-to-right, just behind the ADC      | to the left        |
| D3  | 1N5817                    | back-right corner, right of the Pico, front-to-back | toward you (front) |

- [ ] D1
- [ ] D2 (needs more heat; its leads are thick)
- [ ] D3

## Step 4: small parts

| Ref | Part                                      | Where                               | Orientation                                                                                                                                              |
| --- | ----------------------------------------- | ----------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------- |
| C2  | 330 nF ceramic (small, flat)              | back-left, right of the fuse holder | either way                                                                                                                                               |
| SW1 | WAKE push button                          | left of middle                      | four legs; it fits two ways and both are right. Press it in until it snaps flat.                                                                         |
| Q2  | 2N7000 (small black, three legs)          | left, right of D1                   | **flat face toward the right**. Its three pins run front-to-back; the square pad (source) is the one toward you. Leave about 3 mm of leg under the body. |
| J3  | 4-pin header (break 4 off a 40-pin strip) | front-left, just behind D2          | short pins into the board, long pins up. Pin 1, the square pad on the left, is the unused VBUS.                                                          |

- [ ] C2
- [ ] SW1
- [ ] Q2
- [ ] J3

## Step 5: LEDs (D4, D5)

- Location: middle, just left of R20. D4 (green) is the one nearer the back edge; D5 (yellow) is
  nearer you.
- Orientation: the **short leg / flat side of the rim is the cathode**. It goes in the **square
  pad, toward you**. The long leg goes toward the back edge.
- Height: flush with the board unless your enclosure needs them raised to reach a hole. They're
  5.08 mm apart, so keep them straight.

- [ ] D4 green
- [ ] D5 yellow

## Step 6: electrolytic capacitors (C3, C4, C1)

These have a polarity. The **long leg is +** and goes in the **square pad** marked "+". The stripe
on the can marks the **− side**. On this board every electrolytic has + on the **left** and the
stripe on the **right**.

| Ref | Value                    | Where                                                                   |
| --- | ------------------------ | ----------------------------------------------------------------------- |
| C4  | 22 µF 10 V (small)       | just in front of (toward you from) the TSR module, left one of the pair |
| C3  | 10 µF 50 V (small)       | right one of the pair                                                   |
| C1  | 220 µF 50 V (big, 10 mm) | back-left, between the fuse holder and the VGA socket                   |

Fitting an electrolytic backward can make it vent or burst once power is on, so check each one
twice.

- [ ] C4
- [ ] C3
- [ ] C1

## Step 7: power parts (U1, Q1, F1, J1)

**U1, TRACO TSR 1-2450 (5 V module)**

- Location: back edge, right of Q3/Q4, just left of the Pico.
- Orientation: pin 1 (Vin) goes in the **square pad, the pin nearest you**. The module's body
  sits over the silkscreen box, which lies mostly to the **left** of the pins. Check pin 1 against
  the marking on the module. Backward, it feeds 24 V into the 5 V side and is destroyed.

**Q1, IRF4905 (big TO-220 transistor)**

- Location: left edge, standing up, between the fuse holder and the stack of resistors.
- Orientation: its three pins run front-to-back. The **metal tab faces the left board edge** and
  the printed face faces right, into the board. The gate (pin 1, square pad) is the pin nearest
  you. Stand it straight up, body a few millimetres above the board.

**F1, fuse holder (Keystone 3568)**

- Location: back-left corner. Four pins. It is symmetric (one clip across each pair of holes),
  so either way round works.
- Use plenty of heat and solder: the full 24 V current goes through it. **Leave the fuse out**
  until the power test in "After soldering".

**J1, green terminal block**

- Location: back-left edge. The wire openings face **off the back edge**.
- Hold it flat against the board while soldering the first pin, then check before doing the
  second.

- [ ] U1
- [ ] Q1
- [ ] F1 (no fuse yet)
- [ ] J1

## Step 8: Pico headers (A1)

The Pico is soldered on after the power test, but its headers go in now. Using the Pico as a
jig keeps them straight:

1. Break two 20-pin lengths off the header strip.
2. Push them, short pins down, into the two rows of Pico holes on the board.
3. Set the Pico on top **without soldering it**: its USB connector faces the **back edge**, and
   its pin 1 (marked on the Pico, next to the USB connector) sits over the square pad, back-left
   of the footprint.
4. Flip the whole thing over and solder all 40 header pins on the **underside of the board**.
5. Lift the Pico back off.

- [ ] Both header rows soldered to the board, Pico removed.

## Step 9: VGA socket (J2) and ADC receptacle (J4)

The two big connectors go last. Both have closely spaced pins, so bridges are the risk.

**J2, VGA socket**

- Location: back edge, middle. It fits one way; the two mounting posts snap into the large holes.
- Push it down fully so it sits flat, solder the two mounting posts first (they need lots of
  heat), then the 15 pins in their staggered rows.

**J4, ADC receptacle**

- Location: front edge, opening facing off the front edge. It fits one way.
- Its 30 signal pins are only about 1.9 mm apart. Use thin solder and a fine tip, and add flux.
- Solder two pins at opposite ends first and check it sits flat before doing the rest. Then do
  the 5 coax pins (C1–C5) and the two shell tabs, which need lots of heat.

- [ ] J2 mounting posts and 15 pins
- [ ] J4 all pins, coax pins and shell tabs

## Checking your work

The finished board, held the same way as the map at the top (back edge up). The Pico here is
already soldered on and the fuse fitted; the steps below say what to do in that case.

![The soldered board, back edge up, matching the silkscreen map](img/board-soldered.jpg)

Before any power goes on:

1. Look over every joint with the magnifier. Pay most attention to the VGA and ADC pins, the Pico
   headers and the BSS138s. Remove any bridge with flux and a clean iron tip, or with solder wick.
2. With the multimeter on continuity (beep) or resistance:
   - Between the two J1 screw terminals: **no beep**. A few hundred ohms or more is fine; a dead
     short is not.
   - Between the 5 V side of C4 (left pad) and ground (right pad): no short.
   - The Pico's 3.3 V pin (header pin 36) to ground (pin 38): no short.
   - A few adjacent ADC pins and adjacent VGA pins: no beep between neighbours.
3. Recheck every polarity: D1–D5, C1/C3/C4, Q1, Q2, U1.

Then follow **Bring-up** in `docs/DESIGN.md`. Steps 1 and 2 there are done **without the
Pico**: fit the fuse, apply 24 V and check for 5.0 V at the TSR output and nothing on ADC pins
1/2. If you don't have a current-limited bench supply, use the Mean Well brick with the fuse
fitted, and unplug at once if anything gets hot or smells. Only after that, solder the Pico onto
its headers (all 40 pins from the top) and continue with bring-up step 3.

If the Pico is already soldered on, do bring-up steps 1 and 2 with it fitted. The TSR 1-2450 is a
regulated module, so the risk is small. Probe the 5 V at C4's left pad rather than at the TSR
pins, watch the Pico's LED and feel U1, D3 and the Pico in the first seconds, and unplug at once
if anything gets hot. A good result is 5.0 V at C4 (the TSR output, before D3).

## Wiring the off-board parts

![Pin diagram: the brick plug and DIN jack, and J3 to the USB-C breakout](img/off-board-pins.png)

- **J1, 24 V in**: left terminal = ground, right terminal = +24 V (J1 pin 1, the square pad, is
  +24 V). Don't tin stranded wire going into a screw terminal (the solder creeps and the screw
  loosens); use a ferrule or bare twisted strands.
- **The DIN jack's 4 cups are two pairs.** Hold the jack as in the diagram: solder cups facing
  you, mounting ears left and right, and the two cups that sit closer together (A, B) at the top.
  - **Right pair, B + D = +24 V (red). Left pair, A + C = ground (black).** OnLogic's pinout for
    the same socket (mating plug Kycon KPPX-4P) shows, looking into the front with the closer
    pins at the top, DC+ on the left two pins and DC− on the right two; from the back that swaps.
  - **Wire: 20 AWG silicone stranded, one wire per cup** (the cups take up to 18 AWG, which is a
    tight fit). Twist the two red wires together into J1's right terminal and the two black wires
    into the left. Two 20 AWG wires per side carry more than one 18 AWG. Slide heat-shrink over
    each cup before soldering.
  - **Never join A to B** (the close cups: one is +24 V, one is ground), and never a diagonal
    (A–D or B–C). Either one shorts the brick.
  - **Ignore pin numbers.** Mean Well numbers the plug 1+4 = +V and 2+3 = −V, but Kycon numbers
    the jack differently, with 1 and 4 on a diagonal.
  - **Check with a meter before soldering.** With nothing soldered yet, plug the brick into the
    jack and switch it on. Set the meter to DC volts. A to C should read 0 V, and B to D 0 V
    (those are the pairs). Black probe on A, red on B: it must read **+24 V**. If it reads
    −24 V, stop: the pairs are the other way round, so swap the colours.
  - **After soldering, before plugging in:** with the meter on continuity, each red wire beeps to
    J1's right screw, each black wire to the left screw, and red to black does not beep.
- **J3, USB**: from the USB-C breakout, pin 2 = D−, pin 3 = D+, pin 4 = GND. Pin 1 (square,
  left) is VBUS, leave it unconnected. On the breakout, use the pins printed D−, D+ and GND,
  and leave VBUS, CC1, CC2 and SBU unconnected.
- Full details: "Wiring off the board" in `README.md`.
