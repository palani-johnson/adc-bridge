"""ADC bridge, rev B: VGA + USB + 24 V in, Apple Display Connector out.

Run:  just hardware netlist  (uv run --project hardware hardware/schematic/adc_bridge.py)
Writes hardware/out/{adc_bridge.net, bom.csv, connections.md} and fails on ERC errors.

Rev B is the simple version that you can solder by hand. A store-bought DisplayPort-to-VGA dongle makes the analog video. This 2-layer board connects its VGA output, a USB-C breakout and the 24 V brick to the ADC receptacle of the display.
A Raspberry Pi Pico module switches the 24 V of the display. When it sees video, it sends the DDC/CI wake command (VCP 0xD6 = 0x01). Rev A (custom DP bridge, 4-layer, factory assembly) is in git history under the rev-a tag.

All parts are through-hole, except the two BSS138 level shifters (SOT-23) and the fuse holder. The pin numbers are checked against the KiCad 10 symbols (Pico, IRF4905, 2N7000, BSS138, TSR 1).
"""

import os
import sys

from netlib import BIDI as B
from netlib import INPUT as I
from netlib import PASSIVE as P
from netlib import PWR_IN as PI
from netlib import PWR_OUT as PO
from netlib import Design

d = Design("ADC bridge rev B", rev="B")
N = d.net

FP_R = "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal"
FP_DISC = "Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P5.00mm"


def R(value, a, b, **kw):
  r = d.part("R", value, FP_R, [(1, "1", P), (2, "2", P)], lib="Device", sym="R", **kw)
  N(a).__iadd__(r[1])
  N(b).__iadd__(r[2])
  return r


def C(value, a, b, fp=FP_DISC, **kw):
  c = d.part("C", value, fp, [(1, "1", P), (2, "2", P)], lib="Device", sym="C", **kw)
  N(a).__iadd__(c[1])
  N(b).__iadd__(c[2])


def CP(value, plus, minus, fp, **kw):
  c = d.part("C", value, fp, [(1, "+", P), (2, "-", P)], lib="Device", sym="C_Polarized", **kw)
  N(plus).__iadd__(c[1])
  N(minus).__iadd__(c[2])


def diode(cathode, anode, value, fp, mpn, sym="D", **kw):
  x = d.part("D", value, fp, [(1, "K", P), (2, "A", P)], mpn=mpn, lib="Device", sym=sym, **kw)
  N(cathode).__iadd__(x["K"])
  N(anode).__iadd__(x["A"])


for s in ("GND", "VIN", "+5V", "+3V3", "PICO_VSYS"):
  N(s, supply=True)

# ================================================================ 1. 24 V in
# The Mean Well GST160A24-R7B connects to a panel-mount Kycon KPJX-PM-4S DIN jack on the enclosure. One 20 AWG wire goes from each cup to this terminal block: the +V pair of the jack -> J1-1, the -V pair -> J1-2. The pairs are by position (one row each).
# Mean Well numbers the plug 1+4 = +V, 2+3 = -V, but Kycon numbers the jack differently, with 1 and 4 on a diagonal; see docs/SOLDERING.md.
j = d.part(
  "J",
  "24V IN",
  "TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-2_1x02_P5.00mm_Horizontal",
  [(1, "+24V", P), (2, "GND", P)],
  mpn="Phoenix 1715022 (MKDS 1,5/ 2, 5.0 mm)",
  note="from the panel DIN jack: 1 = its +V pair, 2 = its -V pair (by position, check with a meter)",
  lib="Connector",
  sym="Screw_Terminal_01x02",
)
N("VIN_RAW").__iadd__(j[1])
N("GND").__iadd__(j[2])
f = d.part(
  "F",
  "7.5A mini blade",
  "Fuse:Fuseholder_Blade_Mini_Keystone_3568",
  [(1, "1", P), (2, "2", P)],
  mpn="Keystone 3568 holder + 7.5 A mini blade fuse",
  note="standard car mini blade fuse",
  lib="Device",
  sym="Fuse",
)
N("VIN_RAW").__iadd__(f[1])
N("VIN").__iadd__(f[2])
CP("220u 50V", "VIN", "GND", "Capacitor_THT:CP_Radial_D10.0mm_P5.00mm")

# ================================================================ 2. display 24 V switch
# IRF4905 P-FET high side (TO-220: 1 G, 2 D, 3 S). R holds the gate at the source voltage. The 2N7000 pulls the gate to VIN/2 (Vgs about -12 V, with a 15 V zener clamp). The 1k + 330n Miller network makes the turn-on slower, approximately 10-20 ms, so the input capacitance of the display does not blow the fuse.
q = d.part(
  "Q",
  "IRF4905",
  "Package_TO_SOT_THT:TO-220-3_Vertical",
  [(1, "G", I), (2, "D", P), (3, "S", P)],
  mpn="IRF4905PBF",
  note="display 24 V switch, ~0.45 W at 4.7 A, no heatsink",
  lib="Transistor_FET",
  sym="IRF4905",
)
N("Q1_G").__iadd__(q["G"])
N("VMON").__iadd__(q["D"])
N("VIN").__iadd__(q["S"])
R("10k", "VIN", "Q1_G")
diode(
  "VIN",
  "Q1_G",
  "15V",
  "Diode_THT:D_DO-41_SOD81_P10.16mm_Horizontal",
  "1N4744A",
  sym="D_Zener",
  note="gate-source clamp",
)
R("10k", "Q1_G", "Q1_PULL")
n = d.part(
  "Q",
  "2N7000",
  "Package_TO_SOT_THT:TO-92_Inline",
  [(1, "S", P), (2, "G", I), (3, "D", P)],
  mpn="2N7000",
  lib="Transistor_FET",
  sym="2N7000",
)
N("Q1_PULL").__iadd__(n["D"])
N("GND").__iadd__(n["S"])
N("MON_EN_G").__iadd__(n["G"])
R("100", "MON_EN", "MON_EN_G")
R("100k", "MON_EN_G", "GND", note="display off until the Pico says otherwise")
R("1k", "Q1_G", "Q1_MILLER")
C("330n 50V", "Q1_MILLER", "VMON", note="soft-start (Miller) capacitor")
diode(
  "VMON",
  "GND",
  "1N5822",
  "Diode_THT:D_DO-201AD_P15.24mm_Horizontal",
  "1N5822",
  sym="D_Schottky",
  note="catch diode for the cable's inductance at switch-off",
)

# ================================================================ 3. 5 V for the Pico
u = d.part(
  "U",
  "TSR 1-2450",
  "Converter_DCDC:Converter_DCDC_TRACO_TSR-1_THT",
  [(1, "Vin", PI), (2, "GND", PI), (3, "Vout", PO)],
  mpn="TSR 1-2450",
  note="1 A buck module, 36 V max in",
  lib="Converter_DCDC",
  sym="TSR_1-2450",
)
N("VIN").__iadd__(u["Vin"])
N("GND").__iadd__(u["GND"])
N("+5V").__iadd__(u["Vout"])
CP("10u 50V", "VIN", "GND", "Capacitor_THT:CP_Radial_D5.0mm_P2.00mm")
CP("22u 10V", "+5V", "GND", "Capacitor_THT:CP_Radial_D5.0mm_P2.00mm")
# Schottky into VSYS, so the USB of the Pico (to flash it again) and this supply can be connected at the same time (Raspberry Pi Pico datasheet, "Powering Pico").
diode(
  "PICO_VSYS",
  "+5V",
  "1N5817",
  "Diode_THT:D_DO-41_SOD81_P10.16mm_Horizontal",
  "1N5817",
  sym="D_Schottky",
)

# ================================================================ 4. Raspberry Pi Pico
pico_pins = [
  (1, "GPIO0", B),
  (2, "GPIO1", B),
  (3, "GND", PI),
  (4, "GPIO2", B),
  (5, "GPIO3", B),
  (6, "GPIO4", B),
  (7, "GPIO5", B),
  (8, "GND", PI),
  (9, "GPIO6", B),
  (10, "GPIO7", B),
  (11, "GPIO8", B),
  (12, "GPIO9", B),
  (13, "GND", PI),
  (14, "GPIO10", B),
  (15, "GPIO11", B),
  (16, "GPIO12", B),
  (17, "GPIO13", B),
  (18, "GND", PI),
  (19, "GPIO14", B),
  (20, "GPIO15", B),
  (21, "GPIO16", B),
  (22, "GPIO17", B),
  (23, "GND", PI),
  (24, "GPIO18", B),
  (25, "GPIO19", B),
  (26, "GPIO20", B),
  (27, "GPIO21", B),
  (28, "GND", PI),
  (29, "GPIO22", B),
  (30, "RUN", I),
  (31, "GPIO26_ADC0", B),
  (32, "GPIO27_ADC1", B),
  (33, "AGND", PI),
  (34, "GPIO28_ADC2", B),
  (35, "ADC_VREF", P),
  (36, "3V3", PO),
  (37, "3V3_EN", I),
  (38, "GND", PI),
  (39, "VSYS", PI),
  (40, "VBUS", P),
]
pico = d.part(
  "A",
  "Raspberry Pi Pico",
  "Module:RaspberryPi_Pico_Common_THT",
  pico_pins,
  mpn="Raspberry Pi Pico (or a pin-compatible USB-C Pico board)",
  note="soldered on headers; its own USB is for firmware updates",
  lib="MCU_Module",
  sym="RaspberryPi_Pico",
)
N("GND").__iadd__(pico.all("GND") + [pico["AGND"]])
N("PICO_VSYS").__iadd__(pico["VSYS"])
N("+3V3").__iadd__(pico["3V3"])
gpio = {
  "GPIO2": "SDA_3V3",
  "GPIO3": "SCL_3V3",  # I2C1 to the display DDC (via BSS138s)
  "GPIO7": "HSYNC_SENSE",  # PWM slice 3 B input: edge counter
  "GPIO8": "VSYNC_SENSE",
  "GPIO9": "MON_EN",  # high = 24 V to the display
  "GPIO11": "SOFTPWR_SENSE",  # display front button, active low
  "GPIO13": "LED_A_DRV",
  "GPIO14": "LED_B_DRV",
  "GPIO15": "BTN_USER",  # on-board WAKE button, active low
  "GPIO26_ADC0": "HOST_5V_SENSE",  # VGA pin 9 (+5 V from the dongle)
  "GPIO27_ADC1": "VIN_SENSE",  # 24 V through 100k/10k
}
for pin, net in gpio.items():
  N(net).__iadd__(pico[pin])
pico.nc(*[p.name for p in pico.pins if p.net is None and p.name not in ("VBUS",)], "VBUS")

R("100k", "VIN", "VIN_SENSE")
R("10k", "VIN_SENSE", "GND")

# ================================================================ 5. VGA in (from the dongle)
# DE-15 female, right angle. 1 R, 2 G, 3 B, 6/7/8 their returns, 5 and 10 ground, 9 +5 V from the host, 12 SDA, 13 H sync, 14 V sync, 15 SCL; 4 and 11 not used.
vga = d.part(
  "J",
  "VGA IN",
  "Connector_Dsub:DSUB-15-HD_Socket_Horizontal_P2.29x1.90mm_EdgePinOffset3.03mm_Housed_MountingHolesOffset4.94mm",
  [
    (1, "RED", P),
    (2, "GREEN", P),
    (3, "BLUE", P),
    (4, "ID2", P),
    (5, "GND", P),
    (6, "RED_RET", P),
    (7, "GREEN_RET", P),
    (8, "BLUE_RET", P),
    (9, "KEY_5V", P),
    (10, "SYNC_GND", P),
    (11, "ID0", P),
    (12, "SDA", P),
    (13, "HSYNC", P),
    (14, "VSYNC", P),
    (15, "SCL", P),
    ("SH", "SHIELD", P),
  ],
  mpn="Kycon K61X-E15S-NJ",
  note="right-angle DE-15 socket with 4-40 jackscrews; rows 1.95 mm on the part vs 1.90 mm in the footprint, fits the 1.0 mm holes; the DP-to-VGA cable plugs in here",
  lib="Connector",
  sym="DE15_Socket_HighDensity_MountingHoles",
)
N("VGA_R").__iadd__(vga["RED"])
N("VGA_G").__iadd__(vga["GREEN"])
N("VGA_B").__iadd__(vga["BLUE"])
N("GND").__iadd__(
  [vga["GND"], vga["RED_RET"], vga["GREEN_RET"], vga["BLUE_RET"], vga["SYNC_GND"], vga["SHIELD"]]
)
N("HOST_5V").__iadd__(vga["KEY_5V"])
N("MON_SDA").__iadd__(vga["SDA"])
N("MON_SCL").__iadd__(vga["SCL"])
N("HSYNC").__iadd__(vga["HSYNC"])
N("VSYNC").__iadd__(vga["VSYNC"])
vga.nc("ID2", "ID0")

R("10k", "HOST_5V", "HOST_5V_SENSE")
R("15k", "HOST_5V_SENSE", "GND")
# Sync copies for the Pico: 5 V TTL divided to 3 V (2.2k/3.3k, 5.5k load on the dongle's driver)
for sig in ("HSYNC", "VSYNC"):
  R("2.2k", sig, f"{sig}_SENSE")
  R("3.3k", f"{sig}_SENSE", "GND")

# DDC: the dongle and the display share the bus directly, so the PC reads the EDID of the display. The Pico connects to the bus through two BSS138 level shifters (SOT-23: 1 G, 2 S, 3 D).
for low, high in (("SDA_3V3", "MON_SDA"), ("SCL_3V3", "MON_SCL")):
  m = d.part(
    "Q",
    "BSS138",
    "Package_TO_SOT_SMD:SOT-23",
    [(1, "G", I), (2, "S", P), (3, "D", P)],
    mpn="BSS138",
    note="I2C level shifter",
    lib="Transistor_FET",
    sym="BSS138",
  )
  N("+3V3").__iadd__(m["G"])
  N(low).__iadd__(m["S"])
  N(high).__iadd__(m["D"])
  R("4.7k", low, "+3V3")
  R("4.7k", high, "+5V")

# ================================================================ 6. USB (display passthrough)
# A USB-C breakout module (USB 2.0 data, 5.1k CC resistors on the module) wired to this header.
usb = d.part(
  "J",
  "USB-C breakout",
  "Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical",
  [(1, "VBUS", P), (2, "D-", P), (3, "D+", P), (4, "GND", P)],
  note="to a USB-C breakout with data lines: VBUS unused, D-, D+, GND",
  lib="Connector_Generic",
  sym="Conn_01x04",
)
usb.nc("VBUS")
N("USB_DM").__iadd__(usb["D-"])
N("USB_DP").__iadd__(usb["D+"])
N("GND").__iadd__(usb["GND"])

# ================================================================ 7. ADC receptacle (output)
adc_pins = [(n, f"P{n}", P) for n in range(1, 31)] + [(f"C{n}", f"C{n}", P) for n in range(1, 6)]
adc_pins.append(("S", "SHELL", P))
adc = d.part(
  "J",
  "ADC female",
  "AdcBridge:ADC_JAE_DV3R035N11_RA",
  adc_pins,
  mpn="JAE DV3R035N11",
  note="right-angle PCB-mount ADC receptacle (owned); footprint from Jason Olshefsky's board",
)
N("VMON").__iadd__([adc[1], adc[2]])
N("GND").__iadd__(
  [adc[6], adc[11], adc[12], adc[16], adc[20], adc[23], adc[26], adc["C5"], adc["S"]]
)
N("MON_SDA").__iadd__(adc[9])
N("VSYNC").__iadd__(adc[10])
N("ADC_SOFTPWR").__iadd__(adc[13])
N("MON_SCL").__iadd__(adc[19])
N("USB_DP").__iadd__(adc[21])
N("USB_DM").__iadd__(adc[22])
N("VGA_B").__iadd__(adc["C1"])
N("VGA_G").__iadd__(adc["C2"])
N("HSYNC").__iadd__(adc["C3"])
N("VGA_R").__iadd__(adc["C4"])
adc.nc(3, 4, 5, 7, 8, 14, 15, 17, 18, 24, 25, 27, 28, 29, 30)

# Display front button (ADC 13 pulls low when pressed): 4.7k series, 10k up to 3.3 V
R("4.7k", "ADC_SOFTPWR", "SOFTPWR_SENSE")
R("10k", "SOFTPWR_SENSE", "+3V3")

# ================================================================ 8. LEDs and button
for drv, color, label in (("LED_A_DRV", "green", "ACTIVE"), ("LED_B_DRV", "amber", "STATUS")):
  R("330", drv, f"LED_{label}")
  diode("GND", f"LED_{label}", f"LED {color}", "LED_THT:LED_D3.0mm", "", sym="LED", note=label)
sw = d.part(
  "SW",
  "WAKE",
  "Button_Switch_THT:SW_PUSH_6mm",
  [(1, "1", P), (2, "2", P)],
  note="6 mm tactile",
  lib="Switch",
  sym="SW_Push",
)
N("BTN_USER").__iadd__(sw[1])
N("GND").__iadd__(sw[2])

# ---------------------------------------------------------------- output
if __name__ == "__main__":
  errors, warnings = d.erc()
  for w in warnings:
    print("WARN ", w)
  for e in errors:
    print("ERROR", e)
  out = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "out")
  os.makedirs(out, exist_ok=True)
  d.kicad_netlist(os.path.join(out, "adc_bridge.net"))
  rows = d.bom(os.path.join(out, "bom.csv"))
  d.connections(os.path.join(out, "connections.md"))
  print(
    f"{len(d.parts)} parts, {len(d.nets)} nets, {len(rows)} BOM lines, "
    f"{len(errors)} errors, {len(warnings)} warnings"
  )
  sys.exit(1 if errors else 0)
