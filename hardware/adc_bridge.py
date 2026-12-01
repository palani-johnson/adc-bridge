# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""ADC bridge, rev A: DisplayPort + USB + 24 V in, Apple Display Connector out.

Run:  uv run hardware/adc_bridge.py
Writes hardware/out/{adc_bridge.net, bom.csv, connections.md} and fails on ERC errors.

Pin numbers marked "datasheet" were checked against the manufacturer's document while
writing this; "memory" ones are standard pinouts that must be checked against the KiCad
symbol or datasheet before layout (see VERIFY in the design doc).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from netlib import (Design, PASSIVE as P, INPUT as I, OUTPUT as O, BIDI as B,
                    PWR_IN as PI, PWR_OUT as PO, OC)

d = Design("ADC bridge rev A")
N = d.net

# ---------------------------------------------------------------- generic parts
FP_R = "Resistor_SMD:R_0402_1005Metric"
FP_C = "Capacitor_SMD:C_0402_1005Metric"


def R(value, a, b, fp=FP_R, **kw):
  r = d.part("R", value, fp, [(1, "1", P), (2, "2", P)], lib="Device", sym="R", **kw)
  N(a).__iadd__(r[1]) if isinstance(a, str) else None
  N(b).__iadd__(r[2]) if isinstance(b, str) else None
  return r


def C(value, a, b, fp=FP_C, **kw):
  c = d.part("C", value, fp, [(1, "1", P), (2, "2", P)], lib="Device", sym="C", **kw)
  N(a).__iadd__(c[1])
  N(b).__iadd__(c[2])
  return c


def CP(value, plus, minus, fp, **kw):
  c = d.part("C", value, fp, [(1, "+", P), (2, "-", P)], lib="Device", sym="C_Polarized", **kw)
  N(plus).__iadd__(c[1])
  N(minus).__iadd__(c[2])
  return c


def decouple(net, values, fp=FP_C):
  for v in values:
    C(v, net, "GND", fp=fp if v in ("100n", "1u") else "Capacitor_SMD:C_0603_1608Metric")


def nfet(gate, drain, source="GND"):
  # 2N7002, SOT-23: 1 G, 2 S, 3 D (memory)
  q = d.part("Q", "2N7002", "Package_TO_SOT_SMD:SOT-23",
             [(1, "G", I), (2, "S", P), (3, "D", P)], mpn="2N7002", lcsc="C8545",
             lib="Transistor_FET", sym="2N7002")
  N(gate).__iadd__(q["G"])
  N(drain).__iadd__(q["D"])
  N(source).__iadd__(q["S"])
  return q


def pfet(gate, drain, source, note):
  # AOD4185, TO-252-2: 1 G, 2 D (tab), 3 S (datasheet: AOS AOD4185)
  q = d.part("Q", "AOD4185", "Package_TO_SOT_SMD:TO-252-2",
             [(1, "G", I), (2, "D", P), (3, "S", P)], mpn="AOD4185L", lcsc="C77993",
             note=note, lib="Transistor_FET", sym="Q_PMOS_GDS")
  N(gate).__iadd__(q["G"])
  N(drain).__iadd__(q["D"])
  N(source).__iadd__(q["S"])
  return q


def zener(cathode, anode, value, mpn):
  z = d.part("D", value, "Diode_SMD:D_SOD-123", [(1, "K", P), (2, "A", P)], mpn=mpn,
             lib="Device", sym="D_Zener")
  N(cathode).__iadd__(z["K"])
  N(anode).__iadd__(z["A"])
  return z


def clamp(signal, rail="+3V3"):
  # BAT54S, SOT-23 series pair: 1 A1, 2 K2, 3 K1/A2 common (memory)
  u = d.part("D", "BAT54S", "Package_TO_SOT_SMD:SOT-23", [(1, "A1", P), (2, "K2", P), (3, "K1A2", P)],
             mpn="BAT54S", lcsc="C81093", note="clamps a 3.3 V MCU input to GND..3V3",
             lib="Device", sym="D_Schottky_x2_Serial_AKC")
  N("GND").__iadd__(u["A1"])
  N(rail).__iadd__(u["K2"])
  N(signal).__iadd__(u["K1A2"])


def led(anode_net, color, label):
  ln = f"LED_{label}"
  R("330", anode_net, ln)
  l = d.part("D", f"LED {color}", "LED_SMD:LED_0603_1608Metric", [(1, "K", P), (2, "A", P)],
             note=label, lib="Device", sym="LED")
  N(ln).__iadd__(l["A"])
  N("GND").__iadd__(l["K"])


def testpoint(net):
  t = d.part("TP", net, "TestPoint:TestPoint_Pad_D1.5mm", [(1, "1", P)], lib="Connector", sym="TestPoint")
  N(net).__iadd__(t[1])


# ---------------------------------------------------------------- supply nets
for s in ("GND", "VIN_RAW", "+5V", "+3V3", "+1V1", "+3V3_RTD"):
  N(s, supply=True)

# ================================================================ 1. power input
# 24 V enters through a panel-mount Kycon KPJX-PM-4S power DIN jack (mates the Mean Well
# GST160A24-R7B's KPPX-4P plug) wired to this terminal block with 18 AWG.
# Mean Well GST160A spec, R7B plug: pins 1 and 4 = +V, pins 2 and 3 = -V (-V tied to mains earth).
# Wire jack pins 1+4 to terminal 1 (+24V) and 2+3 to terminal 2 (GND). Q1 protects a mistake.
j = d.part("J", "24V IN", "TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-2_1x02_P5.00mm_Horizontal",
           [(1, "+24V", P), (2, "GND", P)], mpn="Phoenix 1715721 (MKDS 1,5/2-5,08)",
           note="wire from the panel DIN jack: 1 = jack pins 1+4, 2 = jack pins 2+3",
           lib="Connector", sym="Screw_Terminal_01x02")
N("GND").__iadd__(j[2])
N("VIN_RAW").__iadd__(j[1])

f = d.part("F", "7A slow", "Fuse:Fuse_Littelfuse-NANO2-451_453", [(1, "1", P), (2, "2", P)],
           mpn="Littelfuse 0452007.MRL",
           note="NANO2 Slo-Blo 7 A, 75 V, 50 A @ 60 VDC; pad layout matches the 452 datasheet "
                "(alt: Bel 0680L7000-01, 2410)", lib="Device", sym="Fuse")
N("VIN_RAW").__iadd__(f[1])
N("VIN_F").__iadd__(f[2])

# Reverse-polarity P-FET: drain at input, source at load, gate held to GND, Vgs clamped.
pfet("Q1_G", "VIN_F", "VIN", "reverse-polarity protection")
zener("VIN", "Q1_G", "15V", "BZT52C15")
R("47k", "Q1_G", "GND")

tvs = d.part("D", "SMBJ30A", "Diode_SMD:D_SMB", [(1, "K", P), (2, "A", P)], mpn="SMBJ30A",
             note="30 V standoff TVS", lib="Device", sym="D_TVS")
N("VIN").__iadd__(tvs["K"])
N("GND").__iadd__(tvs["A"])
CP("220u 50V", "VIN", "GND", "Capacitor_SMD:CP_Elec_10x10.5")
C("10u 50V", "VIN", "GND", fp="Capacitor_SMD:C_1210_3225Metric")
C("100n 50V", "VIN", "GND", fp="Capacitor_SMD:C_0603_1608Metric")
N("VIN", supply=True)

# VIN monitor: 100k/10k -> 28 V reads 2.55 V
R("100k", "VIN", "VIN_SENSE")
R("10k", "VIN_SENSE", "GND")
C("100n", "VIN_SENSE", "GND")

# Logic rails: TRACO TSR 1 modules, SIP-3: 1 +Vin, 2 GND, 3 +Vout (memory; 4.75/6.5-36 V in)
for value, out in (("TSR 1-2450", "+5V"), ("TSR 1-2433", "+3V3")):
  u = d.part("U", value, "Converter_DCDC:Converter_DCDC_TRACO_TSR-1_THT",
             [(1, "VIN", PI), (2, "GND", PI), (3, "VOUT", PO)], mpn=value,
             note="1 A buck module, 36 V max in", lib="Converter_DCDC", sym="TSR_1-2450")
  N("VIN").__iadd__(u["VIN"])
  N("GND").__iadd__(u["GND"])
  N(out).__iadd__(u["VOUT"])
  C("10u 50V", "VIN", "GND", fp="Capacitor_SMD:C_1210_3225Metric")
  C("22u", out, "GND", fp="Capacitor_SMD:C_0805_2012Metric")
led("+3V3", "green", "POWER")

# ================================================================ 2. monitor power switch
# High-side P-FET with Miller soft-start: Cgd 330n via 1k, gate pulled to source by 47k,
# NMOS pulls 47k divider low -> Vgs about -12 V (zener clamped).
pfet("Q2_G", "VMON_SW", "VIN", "monitor 24 V switch, soft-start ~20 ms")
R("47k", "VIN", "Q2_G")
zener("VIN", "Q2_G", "12V", "BZT52C12")
R("47k", "Q2_G", "Q2_PULL")
nfet("MON_EN_G", "Q2_PULL")
R("100", "MON_EN", "MON_EN_G")
R("100k", "MON_EN_G", "GND")
R("1k", "Q2_G", "Q2_MILLER")
C("330n 50V", "Q2_MILLER", "VMON_SW", fp="Capacitor_SMD:C_0805_2012Metric")

# Current shunt (Kelvin) and INA139 (SOT-23-5: 1 OUT, 2 GND, 3 VIN+, 4 VIN-, 5 V+; datasheet TI SBOS181F)
d.part("R", "10m 1W", "Resistor_SMD:R_2512_6332Metric", [(1, "1", P), (2, "2", P)],
       note="Kelvin-connect to U_ISENSE", lib="Device", sym="R_Shunt")
sh = d.parts[f"R{d.counters['R']}"]
N("VMON_SW").__iadd__(sh[1])
N("VMON").__iadd__(sh[2])
ina = d.part("U", "INA139", "Package_TO_SOT_SMD:SOT-23-5",
             [(1, "OUT", O), (2, "GND", PI), (3, "VIN+", I), (4, "VIN-", I), (5, "V+", PI)],
             mpn="INA139NA/3K", note="0.5 V/A with RL 49.9k", lib="Amplifier_Current", sym="INA139")
N("I_SENSE_RAW").__iadd__(ina["OUT"])
N("GND").__iadd__(ina["GND"])
N("VMON_SW").__iadd__(ina["VIN+"])
N("VMON").__iadd__(ina["VIN-"])
N("VIN").__iadd__(ina["V+"])
C("100n 50V", "VIN", "GND", fp="Capacitor_SMD:C_0603_1608Metric")
R("49.9k", "I_SENSE_RAW", "GND")
R("1k", "I_SENSE_RAW", "I_SENSE")
C("100n", "I_SENSE", "GND")
clamp("I_SENSE")

# Output side: catch diode for cable inductance, local ceramic
cd = d.part("D", "SS54", "Diode_SMD:D_SMC", [(1, "K", P), (2, "A", P)], mpn="SS54",
            note="catch diode on switched rail", lib="Device", sym="D_Schottky")
N("VMON").__iadd__(cd["K"])
N("GND").__iadd__(cd["A"])
C("1u 50V", "VMON", "GND", fp="Capacitor_SMD:C_1206_3216Metric")

# ================================================================ 3. ADC receptacle
adc_pins = [(n, f"P{n}", P) for n in range(1, 31)] + [(f"C{n}", f"C{n}", P) for n in range(1, 6)]
adc_pins.append(("S", "SHELL", P))
adc = d.part("J", "ADC female", "AdcBridge:ADC_JAE_DV3R035N11_RA", adc_pins,
             mpn="JAE DV3R035N11",
             note="right-angle PCB-mount ADC receptacle, Surplus Sales CPC DV3R035N11; consigned; "
                  "footprint from Jason Olshefsky's board or caliper measurement")
N("VMON").__iadd__([adc[1], adc[2]])
N("GND").__iadd__([adc[11], adc[12], adc[23], adc[20], adc[6], adc[16], adc[26], adc["S"]])
N("ADC_LED").__iadd__(adc[3])
N("MON_SDA").__iadd__(adc[9])
N("VSYNC_OUT").__iadd__(adc[10])
N("ADC_SOFTPWR").__iadd__(adc[13])
N("MON_SCL").__iadd__(adc[19])
N("MON_USB_DP").__iadd__(adc[21])
N("MON_USB_DM").__iadd__(adc[22])
N("VGA_B").__iadd__(adc["C1"])
N("VGA_G").__iadd__(adc["C2"])
N("HSYNC_OUT").__iadd__(adc["C3"])
N("VGA_R").__iadd__(adc["C4"])
N("AGND_RGB").__iadd__(adc["C5"])
adc.nc(4, 5, 7, 8, 14, 15, 17, 18, 24, 25, 27, 28, 29, 30)
# RGB/DDC return joins GND at the DAC through a 0 ohm link (lets layout star the return)
R("0", "AGND_RGB", "GND", fp="Resistor_SMD:R_0603_1608Metric", note="star point under RTD2166 DAC")

# ESD on the slow ADC lines. SRV05-4 SOT-23-6: 1 IO1, 2 GND, 3 IO2, 4 IO3, 5 VCC, 6 IO4 (memory)
esd = d.part("U", "SRV05-4", "Package_TO_SOT_SMD:SOT-23-6",
             [(1, "IO1", P), (2, "GND", P), (3, "IO2", P), (4, "IO3", P), (5, "VCC", P), (6, "IO4", P)],
             mpn="SRV05-4", note="ESD for DDC, soft power, LED", lib="Power_Protection", sym="SRV05-4")
N("MON_SDA").__iadd__(esd["IO1"])
N("MON_SCL").__iadd__(esd["IO2"])
N("ADC_SOFTPWR").__iadd__(esd["IO3"])
N("ADC_LED").__iadd__(esd["IO4"])
N("GND").__iadd__(esd["GND"])
N("+5V").__iadd__(esd["VCC"])

# Soft power (ADC 13): display button pulls low (Applefritter measurement); 4.7k series into MCU.
R("4.7k", "ADC_SOFTPWR", "SOFTPWR_SENSE")
R("10k", "SOFTPWR_SENSE", "+3V3")
clamp("SOFTPWR_SENSE")
# LED (ADC 3): sensed 10k/20k, 5 V -> 3.33 V. DNP drive option from +5V.
R("10k", "ADC_LED", "ADC_LED_SENSE")
R("20k", "ADC_LED_SENSE", "GND")
C("100n", "ADC_LED_SENSE", "GND")
clamp("ADC_LED_SENSE")
R("1k", "+5V", "ADC_LED", dnp=True, note="populate only if pin 3 turns out to be a host-driven LED")

# ================================================================ 4. DisplayPort input (sink receptacle)
# Sink-side numbering (lanes reversed vs source side), checked against TI DP141 EVM schematic.
dp = d.part("J", "DP receptacle", "AdcBridge:DisplayPort_Molex_47272-0001_Horizontal",
            [(1, "ML3-", P), (2, "GND", P), (3, "ML3+", P), (4, "ML2-", P), (5, "GND", P), (6, "ML2+", P),
             (7, "ML1-", P), (8, "GND", P), (9, "ML1+", P), (10, "ML0-", P), (11, "GND", P), (12, "ML0+", P),
             (13, "CONFIG1", P), (14, "CONFIG2", P), (15, "AUX+", P), (16, "GND", P), (17, "AUX-", P),
             (18, "HPD", P), (19, "RETURN", P), (20, "DP_PWR", P), ("S", "SHELL", P)],
            mpn="Molex 47272-0001", note="full-size DP receptacle, right angle SMT; footprint from DPSwitch")
dp.nc(1, 3, 4, 6, 20)
N("GND").__iadd__([dp[2], dp[5], dp[8], dp[11], dp[16], dp[19], dp["S"]])
N("DP_L1N_C").__iadd__(dp[7])
N("DP_L1P_C").__iadd__(dp[9])
N("DP_L0N_C").__iadd__(dp[10])
N("DP_L0P_C").__iadd__(dp[12])
N("DP_CFG1").__iadd__(dp[13])
N("DP_CFG2").__iadd__(dp[14])
N("DP_AUXP_C").__iadd__(dp[15])
N("DP_AUXN_C").__iadd__(dp[17])
N("DP_HPD_CONN").__iadd__(dp[18])
R("1M", "DP_CFG1", "GND")
R("1M", "DP_CFG2", "GND")
# AUX idle bias at the sink: AUX+ up, AUX- down (source-detect convention)
R("1M", "DP_AUXP_C", "+3V3")
R("1M", "DP_AUXN_C", "GND")
FP_C0201 = "Capacitor_SMD:C_0201_0603Metric"
for a, b in (("DP_L0P_C", "DP_L0P"), ("DP_L0N_C", "DP_L0N"), ("DP_L1P_C", "DP_L1P"),
             ("DP_L1N_C", "DP_L1N"), ("DP_AUXP_C", "DP_AUXP"), ("DP_AUXN_C", "DP_AUXN")):
  C("100n", a, b, fp=FP_C0201, note="AC coupling")

# HPD: RTD2166 drives through 1k; MCU can force it low to make the source re-read EDID.
R("1k", "RTD_HPD", "DP_HPD_CONN")
nfet("HPD_FORCE_G", "DP_HPD_CONN")
R("100", "HPD_FORCE_LOW", "HPD_FORCE_G")
R("100k", "HPD_FORCE_G", "GND")
R("100k", "RTD_HPD", "GND", note="HPD idle low, as in the Rockchip RTD2166 reference")

# ================================================================ 5. RTD2166 DP->VGA bridge
# Pinout: Realtek RTD2166 product brief rev 1.0, table 1 (datasheet).
rtd = d.part("U", "RTD2166-CG", "Package_DFN_QFN:QFN-32-1EP_4x4mm_P0.4mm_EP2.65x2.65mm_ThermalVias",
             [(1, "AVCC_33", PI), (2, "AUX_P", B), (3, "AUX_N", B), (4, "AVCC_12", P),
              (5, "LANE0_P", I), (6, "LANE0_N", I), (7, "LANE1_P", I), (8, "LANE1_N", I),
              (9, "POL2", I), (10, "POL1/SPI_CEB", B), (11, "GPI1/SPI_CLK", B), (12, "GPI2/SPI_SI", B),
              (13, "GPI3/SPI_SO", B), (14, "VCC_33", PI), (15, "VGA_SCL", OC), (16, "VGA_SDA", OC),
              (17, "HVSYNC_PWR", PI), (18, "VSYNC", O), (19, "HSYNC", O), (20, "VDD_DAC_33", PI),
              (21, "BLUE_P", O), (22, "GREEN_P", O), (23, "RED_P", O), (24, "GND", PI),
              (25, "VCCK_12", P), (26, "PVCC_33", PI), (27, "LDO_RSTB", I), (28, "EXT_CLK_IN", I),
              (29, "SMB_SDA", OC), (30, "SMB_SCL", OC), (31, "EXT1.2V_CTRL", O), (32, "HPD", O),
              (33, "EP", PI)],
             mpn="RTD2166-CG", lcsc="C2891522", note="DP 1.2 2-lane to VGA, 210 MHz DAC",
             lib="AdcBridge", sym="RTD2166")
N("+3V3_RTD").__iadd__([rtd["AVCC_33"], rtd["VDD_DAC_33"]])
N("+3V3").__iadd__([rtd["VCC_33"], rtd["PVCC_33"]])
N("RTD_1V2").__iadd__([rtd["AVCC_12"], rtd["VCCK_12"]])
N("GND").__iadd__([rtd["GND"], rtd["EP"]])
N("+5V").__iadd__(rtd["HVSYNC_PWR"])
N("DP_AUXP").__iadd__(rtd["AUX_P"])
N("DP_AUXN").__iadd__(rtd["AUX_N"])
N("DP_L0P").__iadd__(rtd["LANE0_P"])
N("DP_L0N").__iadd__(rtd["LANE0_N"])
N("DP_L1P").__iadd__(rtd["LANE1_P"])
N("DP_L1N").__iadd__(rtd["LANE1_N"])
N("BUSA_SCL").__iadd__(rtd["VGA_SCL"])
N("BUSA_SDA").__iadd__(rtd["VGA_SDA"])
N("RTD_VSYNC").__iadd__(rtd["VSYNC"])
N("RTD_HSYNC").__iadd__(rtd["HSYNC"])
N("VGA_B_SRC").__iadd__(rtd["BLUE_P"])
N("VGA_G_SRC").__iadd__(rtd["GREEN_P"])
N("VGA_R_SRC").__iadd__(rtd["RED_P"])
N("RTD_HPD").__iadd__(rtd["HPD"])
N("STRAP_POL2").__iadd__(rtd["POL2"])
N("STRAP_POL1").__iadd__(rtd["POL1/SPI_CEB"])
N("STRAP_LDO").__iadd__(rtd["LDO_RSTB"])
N("RTD_SMB_SDA").__iadd__(rtd["SMB_SDA"])
N("RTD_SMB_SCL").__iadd__(rtd["SMB_SCL"])
rtd.nc("GPI1/SPI_CLK", "GPI2/SPI_SI", "GPI3/SPI_SO", "EXT_CLK_IN", "EXT1.2V_CTRL")

# Rails and decoupling
fb = d.part("FB", "600R@100MHz", "Inductor_SMD:L_0603_1608Metric", [(1, "1", P), (2, "2", P)],
            note="ferrite for RTD analog/DAC 3.3 V", lib="Device", sym="FerriteBead")
N("+3V3").__iadd__(fb[1])
N("+3V3_RTD").__iadd__(fb[2])
for net in ("+3V3_RTD",):
  decouple(net, ["100n", "100n", "10u"])
decouple("+3V3", ["100n", "100n"])
decouple("RTD_1V2", ["100n", "100n", "4.7u"])   # embedded LDO output, 4.7u per reference

# Straps, copied from Rockchip RK_NVR_DEMO_RK3568 V1.2 sheet 28 "VO-VGA Output (RTD2166)":
# POL2 4.7k up, POL1 4.7k down, LDO_RSTB 4.7k up (embedded 1.2 V LDO; EXT_CLK_IN and
# EXT1.2V_CTRL unconnected). The opposite pull is footprinted, not fitted.
STRAPS = {"STRAP_POL2": "+3V3", "STRAP_POL1": "GND", "STRAP_LDO": "+3V3"}
for strap, fit in STRAPS.items():
  for rail in ("+3V3", "GND"):
    R("4.7k", strap, rail, dnp=(rail != fit),
      note=f"{strap} {'pull-up' if rail == '+3V3' else 'pull-down'} " + ("(Rockchip reference)" if rail == fit else "alternative, not fitted"))

# SMBus slave of the RTD2166: idle-high, optional link to bus A for future configuration
R("4.7k", "RTD_SMB_SDA", "+3V3")
R("4.7k", "RTD_SMB_SCL", "+3V3")
R("0", "RTD_SMB_SDA", "BUSA_SDA", dnp=True, note="optional: RTD2166 SMBus on bus A")
R("0", "RTD_SMB_SCL", "BUSA_SCL", dnp=True, note="optional: RTD2166 SMBus on bus A")

# RGB: 75 ohm source termination at the DAC, 0 ohm series link (swap for ferrite/filter if EMI)
for col in ("R", "G", "B"):
  R("75 1%", f"VGA_{col}_SRC", "GND", note="DAC source termination, as in the Rockchip reference")
  R("0", f"VGA_{col}_SRC", f"VGA_{col}", note="series link, 75 ohm trace to ADC coax pin")

# Sync: 33 ohm series to the display; buffered copy to the MCU
R("33", "RTD_HSYNC", "HSYNC_OUT")
R("33", "RTD_VSYNC", "VSYNC_OUT")
# 74LVC2G17 SOT-23-6 (DBV): 1 1A, 2 GND, 3 2A, 4 2Y, 5 VCC, 6 1Y (memory); 5 V tolerant inputs
buf = d.part("U", "74LVC2G17", "Package_TO_SOT_SMD:SOT-23-6",
             [(1, "1A", I), (2, "GND", PI), (3, "2A", I), (4, "2Y", O), (5, "VCC", PI), (6, "1Y", O)],
             mpn="SN74LVC2G17DBVR", note="sync to 3.3 V for the MCU", lib="74xGxx", sym="74LVC2G17")
N("RTD_HSYNC").__iadd__(buf["1A"])
N("RTD_VSYNC").__iadd__(buf["2A"])
N("HSYNC_SENSE").__iadd__(buf["1Y"])
N("VSYNC_SENSE").__iadd__(buf["2Y"])
N("GND").__iadd__(buf["GND"])
N("+3V3").__iadd__(buf["VCC"])
decouple("+3V3", ["100n"])

# ================================================================ 6. DDC buses and EDID EEPROM
# Bus A (3.3 V): RTD2166 DDC master <-> EDID EEPROM 0x50, MCU I2C0 as occasional master.
R("2.2k", "BUSA_SDA", "+3V3")
R("2.2k", "BUSA_SCL", "+3V3")
ee = d.part("U", "24LC02B", "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm",
            [(1, "A0", P), (2, "A1", P), (3, "A2", P), (4, "VSS", PI), (5, "SDA", B), (6, "SCL", I),
             (7, "WP", I), (8, "VCC", PI)],
            mpn="24LC02B-I/SN", note="256-byte EDID store served to the RTD2166", lib="Memory_EEPROM", sym="24LC02")
N("GND").__iadd__([ee["A0"], ee["A1"], ee["A2"], ee["VSS"]])
N("BUSA_SDA").__iadd__(ee["SDA"])
N("BUSA_SCL").__iadd__(ee["SCL"])
N("EE_WP").__iadd__(ee["WP"])
N("+3V3").__iadd__(ee["VCC"])
R("10k", "EE_WP", "+3V3", note="write-protected unless MCU pulls low")
decouple("+3V3", ["100n"])

# Bus B (5 V): display DDC. PCA9306 (VSSOP-8: 1 GND 2 VREF1 3 SCL1 4 SDA1 5 SDA2 6 SCL2 7 VREF2 8 EN; datasheet TI)
lv = d.part("U", "PCA9306", "Package_SO:VSSOP-8_2.3x2mm_P0.5mm",
            [(1, "GND", PI), (2, "VREF1", PI), (3, "SCL1", B), (4, "SDA1", B), (5, "SDA2", B),
             (6, "SCL2", B), (7, "VREF2", P), (8, "EN", I)],
            mpn="PCA9306DCUR", note="3.3 V MCU <-> 5 V display DDC", lib="Interface", sym="PCA9306")
N("GND").__iadd__(lv["GND"])
N("+3V3").__iadd__(lv["VREF1"])
N("MCU_MON_SCL").__iadd__(lv["SCL1"])
N("MCU_MON_SDA").__iadd__(lv["SDA1"])
N("MON_SDA").__iadd__(lv["SDA2"])
N("MON_SCL").__iadd__(lv["SCL2"])
N("PCA_VREF2").__iadd__([lv["VREF2"], lv["EN"]])
R("200k", "PCA_VREF2", "+5V", note="PCA9306 VREF2/EN bias per datasheet")
C("100n", "PCA_VREF2", "GND")
R("4.7k", "MCU_MON_SDA", "+3V3")
R("4.7k", "MCU_MON_SCL", "+3V3")
R("4.7k", "MON_SDA", "+5V")
R("4.7k", "MON_SCL", "+5V")

# ================================================================ 7. USB to the display (passthrough)
# The board's only USB port: USB-C (USB 2.0 device side) straight through to ADC 21/22.
# The RP2040 is not on USB; firmware goes in over the SWD and UART headers.


def usblc6(dp_net, dm_net, vbus_net):
  # USBLC6-2SC6 SOT-23-6: 1 IO1, 2 GND, 3 IO2, 4 IO2, 5 VBUS, 6 IO1 (memory)
  u = d.part("U", "USBLC6-2SC6", "Package_TO_SOT_SMD:SOT-23-6",
             [(1, "IO1", P), (2, "GND", P), (3, "IO2", P), (4, "IO2b", P), (5, "VBUS", P), (6, "IO1b", P)],
             mpn="USBLC6-2SC6", lcsc="C7519", note="USB ESD, route D+/D- through pins 1-6 and 3-4",
             lib="Power_Protection", sym="USBLC6-2SC6")
  N(dp_net).__iadd__([u["IO1"], u["IO1b"]])
  N(dm_net).__iadd__([u["IO2"], u["IO2b"]])
  N(vbus_net).__iadd__(u["VBUS"])
  N("GND").__iadd__(u["GND"])


usblc6("MON_USB_DP", "MON_USB_DM", "HOST_VBUS")
C("100n", "HOST_VBUS", "GND")
# Host VBUS is only sensed: the display's hub is self-powered.
R("10k", "HOST_VBUS", "HOST_VBUS_SENSE")
R("15k", "HOST_VBUS_SENSE", "GND")

# ================================================================ 8. RP2040 controller
# RP2040 QFN-56 pinout (memory, matches Raspberry Pi Pico schematic; VERIFY vs KiCad symbol)
mcu_pins = [(1, "IOVDD", PI), (10, "IOVDD", PI), (22, "IOVDD", PI), (33, "IOVDD", PI), (42, "IOVDD", PI),
            (49, "IOVDD", PI), (23, "DVDD", PI), (50, "DVDD", PI), (43, "ADC_AVDD", PI),
            (44, "VREG_VIN", PI), (45, "VREG_VOUT", PO), (48, "USB_VDD", PI), (46, "USB_DM", B),
            (47, "USB_DP", B), (19, "TESTEN", I), (20, "XIN", I), (21, "XOUT", O), (24, "SWCLK", I),
            (25, "SWDIO", B), (26, "RUN", I), (51, "QSPI_SD3", B), (52, "QSPI_SCLK", O),
            (53, "QSPI_SD0", B), (54, "QSPI_SD2", B), (55, "QSPI_SD1", B), (56, "QSPI_SS", B),
            (57, "GND", PI)]
gpio_pin = {0: 2, 1: 3, 2: 4, 3: 5, 4: 6, 5: 7, 6: 8, 7: 9, 8: 11, 9: 12, 10: 13, 11: 14, 12: 15,
            13: 16, 14: 17, 15: 18, 16: 27, 17: 28, 18: 29, 19: 30, 20: 31, 21: 32, 22: 34, 23: 35,
            24: 36, 25: 37, 26: 38, 27: 39, 28: 40, 29: 41}
for g, pin in gpio_pin.items():
  mcu_pins.append((pin, f"GPIO{g}", B))
mcu = d.part("U", "RP2040", "Package_DFN_QFN:QFN-56-1EP_7x7mm_P0.4mm_EP3.2x3.2mm", mcu_pins,
             mpn="RP2040", lcsc="C2040", lib="MCU_RaspberryPi", sym="RP2040")
N("+3V3").__iadd__(mcu.all("IOVDD") + [mcu["VREG_VIN"], mcu["USB_VDD"], mcu["ADC_AVDD"]])
N("+1V1").__iadd__(mcu.all("DVDD"))
N("+1V1").__iadd__(mcu["VREG_VOUT"])
N("+1V1").supply = False
N("GND").__iadd__([mcu["GND"], mcu["TESTEN"]])

gpio_map = {
  0: "UART_TX", 1: "UART_RX", 2: "MCU_MON_SDA", 3: "MCU_MON_SCL", 4: "BUSA_SDA", 5: "BUSA_SCL",
  6: "EE_WP", 7: "HSYNC_SENSE", 8: "VSYNC_SENSE", 9: "MON_EN", 10: "HPD_FORCE_LOW",
  11: "SOFTPWR_SENSE", 12: "PCPWR_DRV", 13: "LED_A_DRV", 14: "LED_B_DRV", 15: "BTN_USER",
  26: "ADC_LED_SENSE", 27: "VIN_SENSE", 28: "HOST_VBUS_SENSE", 29: "I_SENSE",
  16: "EXP_GP16", 17: "EXP_GP17", 18: "EXP_GP18", 19: "EXP_GP19",
}
for g, net in gpio_map.items():
  N(net).__iadd__(mcu[f"GPIO{g}"])
mcu.nc("GPIO20", "GPIO21", "GPIO22", "GPIO23", "GPIO24", "GPIO25")

# Decoupling: one 100n per IOVDD, DVDD; 1u on VREG in/out; bulk 10u
decouple("+3V3", ["100n"] * 6 + ["1u", "10u"])
decouple("+1V1", ["100n", "100n", "1u"])

# Crystal 12 MHz (ABM8-272-T3, 3.2x2.5: 1 XIN side, 3 XOUT side, 2/4 GND) with 1k on XOUT
x = d.part("Y", "12MHz", "Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm",
           [(1, "1", P), (2, "GND", P), (3, "3", P), (4, "GND2", P)], mpn="ABM8-272-T3",
           lib="Device", sym="Crystal_GND24")
N("XIN").__iadd__([mcu["XIN"], x[1]])
N("XOUT_X").__iadd__(x[3])
N("GND").__iadd__([x["GND"], x["GND2"]])
R("1k", "XOUT", "XOUT_X")
N("XOUT").__iadd__(mcu["XOUT"])
C("15p", "XIN", "GND")
C("15p", "XOUT_X", "GND")

# QSPI flash W25Q16JVSNIQ SOIC-8: 1 /CS 2 DO 3 /WP 4 GND 5 DI 6 CLK 7 /HOLD 8 VCC (memory)
fl = d.part("U", "W25Q16JVSNIQ", "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm",
            [(1, "CS", I), (2, "DO", B), (3, "WP", B), (4, "GND", PI), (5, "DI", B), (6, "CLK", I),
             (7, "HOLD", B), (8, "VCC", PI)], mpn="W25Q16JVSNIQ", lib="Memory_Flash", sym="W25Q16JVSNIQ")
for fpin, mpin, net in (("CS", "QSPI_SS", "QSPI_SS"), ("DO", "QSPI_SD1", "QSPI_SD1"),
                        ("WP", "QSPI_SD2", "QSPI_SD2"), ("DI", "QSPI_SD0", "QSPI_SD0"),
                        ("CLK", "QSPI_SCLK", "QSPI_SCLK"), ("HOLD", "QSPI_SD3", "QSPI_SD3")):
  N(net).__iadd__([fl[fpin], mcu[mpin]])
N("GND").__iadd__(fl["GND"])
N("+3V3").__iadd__(fl["VCC"])
decouple("+3V3", ["100n"])


def button(net, label, series=None):
  s = d.part("SW", label, "Button_Switch_SMD:SW_SPST_TL3342", [(1, "1", P), (2, "2", P)],
             mpn="TL3342F160QG", lib="Switch", sym="SW_Push")
  if series:
    mid = f"{net}_BTN"
    R(series, net, mid)
    N(mid).__iadd__(s[1])
  else:
    N(net).__iadd__(s[1])
  N("GND").__iadd__(s[2])


# No BOOTSEL button: USB boot is unreachable without USB, and SWD can always reprogram the flash.
N("RUN").__iadd__(mcu["RUN"])
R("10k", "RUN", "+3V3")
C("100n", "RUN", "GND")
button("RUN", "RESET")
button("BTN_USER", "WAKE")

# USB-C to the display (section 7 has its ESD and VBUS sense). GCT USB4105 16-pin pads;
# 5.1k on each CC makes it a USB 2.0 device port. It sits here so the refs after it stay put.
uc = d.part("J", "USB-C", "Connector_USB:USB_C_Receptacle_GCT_USB4105-xx-A_16P_TopMnt_Horizontal",
            [("A1", "GND", P), ("A4", "VBUS", P), ("A5", "CC1", P), ("A6", "D+", P), ("A7", "D-", P),
             ("A8", "SBU1", P), ("A9", "VBUS2", P), ("A12", "GND2", P), ("B1", "GND3", P), ("B4", "VBUS3", P),
             ("B5", "CC2", P), ("B6", "D+2", P), ("B7", "D-2", P), ("B8", "SBU2", P), ("B9", "VBUS4", P),
             ("B12", "GND4", P), ("SH", "SHIELD", P)],
            mpn="USB4105-GF-A", note="host USB for the display's HID controls and its 2 USB 1.1 ports",
            lib="Connector", sym="USB_C_Receptacle_USB2.0_16P")
N("GND").__iadd__([uc["A1"], uc["A12"], uc["B1"], uc["B12"], uc["SH"]])
N("HOST_VBUS").__iadd__([uc["A4"], uc["A9"], uc["B4"], uc["B9"]])
N("MON_USB_DP").__iadd__([uc["A6"], uc["B6"]])
N("MON_USB_DM").__iadd__([uc["A7"], uc["B7"]])
N("CC1").__iadd__(uc["A5"])
N("CC2").__iadd__(uc["B5"])
uc.nc("A8", "B8")
R("5.1k", "CC1", "GND")
R("5.1k", "CC2", "GND")
# RP2040 USB unused (firmware over SWD). VERIFY against the RP2040 datasheet that USB_DP/DM
# may float when USB is unused.
mcu.nc("USB_DP", "USB_DM")

# Status LEDs, PC power-switch relay, headers
led("LED_A_DRV", "green", "ACTIVE")
led("LED_B_DRV", "amber", "STATUS")

# PC817 (DIP-4: 1 A, 2 K, 3 E, 4 C; memory) isolates the PC front-panel power switch
oc = d.part("U", "PC817", "Package_DIP:DIP-4_W7.62mm", [(1, "A", P), (2, "K", P), (3, "E", P), (4, "C", P)],
            mpn="PC817C", note="relays the display's power button to the PC", lib="Isolator", sym="PC817")
R("330", "PCPWR_DRV", "OPTO_A")
N("OPTO_A").__iadd__(oc["A"])
N("GND").__iadd__(oc["K"])
N("PCPWR_C").__iadd__(oc["C"])
N("PCPWR_E").__iadd__(oc["E"])


def header(nets, label):
  n = len(nets)
  h = d.part("J", label, f"Connector_PinHeader_2.54mm:PinHeader_1x{n:02d}_P2.54mm_Vertical",
             [(i + 1, str(i + 1), P) for i in range(n)], note=label, lib="Connector_Generic",
             sym=f"Conn_01x{n:02d}")
  for i, net in enumerate(nets):
    N(net).__iadd__(h[i + 1])


header(["PCPWR_C", "PCPWR_E"], "PC_PWR_SW (C to +, E to -)")
header(["UART_TX", "UART_RX", "GND"], "UART")
N("SWCLK").__iadd__(mcu["SWCLK"])
N("SWDIO").__iadd__(mcu["SWDIO"])
header(["SWCLK", "GND", "SWDIO"], "SWD")
header(["+3V3", "EXP_GP16", "EXP_GP17", "EXP_GP18", "EXP_GP19", "GND"], "EXPANSION")

for tp in ("VIN", "+5V", "+3V3", "+1V1", "RTD_1V2", "VMON", "GND"):
  testpoint(tp)

# ---------------------------------------------------------------- output
if __name__ == "__main__":
  errors, warnings = d.erc()
  for w in warnings:
    print("WARN ", w)
  for e in errors:
    print("ERROR", e)
  out = os.path.join(os.path.dirname(__file__), "out")
  os.makedirs(out, exist_ok=True)
  d.kicad_netlist(os.path.join(out, "adc_bridge.net"))
  rows = d.bom(os.path.join(out, "bom.csv"))
  d.connections(os.path.join(out, "connections.md"))
  print(f"{len(d.parts)} parts, {len(d.nets)} nets, {len(rows)} BOM lines, "
        f"{len(errors)} errors, {len(warnings)} warnings")
  sys.exit(1 if errors else 0)
