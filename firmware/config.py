"""Board pin map and policy settings. Edit the policy values to taste."""

# RP2040 GPIO numbers (must match hardware/adc_bridge.py gpio_map)
PIN_UART_TX = 0
PIN_UART_RX = 1
PIN_MON_SDA = 2        # I2C1 -> PCA9306 -> display DDC (5 V bus B)
PIN_MON_SCL = 3
PIN_BUSA_SDA = 4       # I2C0 -> EDID EEPROM + RTD2166 DDC (3.3 V bus A)
PIN_BUSA_SCL = 5
PIN_EE_WP = 6          # low = EEPROM writable
PIN_HSYNC = 7          # PWM slice 3 channel B, used as an edge counter
PIN_VSYNC = 8
PIN_MON_EN = 9         # high = 24 V to the display
PIN_HPD_FORCE_LOW = 10 # high = DP hot-plug forced low (host sees an unplug)
PIN_SOFTPWR = 11       # display front button, active low
PIN_PC_PWR = 12        # high = close the PC power-switch opto
PIN_LED_A = 13         # green: display active
PIN_LED_B = 14         # amber: status / fault
PIN_BTN = 15           # on-board WAKE button, active low
ADC_LED = 26           # ADC pin 3 through 10k/20k
ADC_VIN = 27           # 24 V input through 100k/10k
ADC_VBUS = 28          # host USB VBUS through 10k/15k
ADC_ISENSE = 29        # INA139 output, 0.5 V per amp

VIN_SCALE = 11.0
VBUS_SCALE = 25.0 / 15.0
LED_SCALE = 1.5
AMPS_PER_VOLT = 2.0

# Sync window the CRT accepts (kHz). Outside it the bridge will not send the wake command.
H_MIN_KHZ = 78.0
H_MAX_KHZ = 83.0
H_PRESENT_KHZ = 10.0    # anything above this counts as "video present"

# Timing policy (seconds unless noted)
POWER_SETTLE_S = 2.0    # after applying 24 V, before talking to the display
READY_TIMEOUT_S = 12.0  # give up waiting for the display's I2C to ACK
WAKE_RETRIES = 5
WAKE_SPACING_S = 2.0
WAKE_CONFIRM_S = 1.5
SIGNAL_LOSS_S = 2.0     # no sync for this long = host asleep
OFF_AFTER_S = 30 * 60   # cut 24 V after this long without sync (0 = never)
LONG_PRESS_S = 2.0

# Wake confirmation: the display draws much more with the tube running than in standby.
# Learned automatically at first wake if left None; or set a fixed threshold in amps.
I_ON_THRESHOLD_A = None
I_ON_MIN_DELTA_A = 0.6

# Front-button behaviour: short press toggles the display, long press pulses the PC power switch.
BUTTON_LONG_PULSES_PC = True
PC_PULSE_MS = 300

# EDID policy: "display" = cache and sanitise the display's own EDID, "fallback" = always the built-in one
EDID_SOURCE = "display"

# Experimental modes. Defaults keep the EDID to the Apple modes; nothing here changes the wake
# logic, which only cares that H sync is inside H_MIN_KHZ..H_MAX_KHZ.
# ALLOW_INTERLACED keeps interlaced timings that are inside the H window (the display's own EDID
# has none, so this matters mostly for EXTRA_MODES). Whether the RTD2166 passes an interlaced
# stream is not documented: test it.
ALLOW_INTERLACED = False
# EDID pixel-clock ceiling in MHz. The RTD2166 DAC is rated to 210 MHz; 180 leaves margin.
PCLK_MAX_MHZ = 180
# Modes added to the EDID after the preferred one (the EDID has room for two extras).
# Tuple: (name, pclk kHz, hact, hblank, hfp, hsync, vact, vblank, vfp, vsync, interlaced)
# vertical numbers are per field for interlaced modes. All of these are ~80 kHz horizontal.
EXTRA_MODES = (
  # ("1440x1080@71", 151600, 1440, 455, 32, 152, 1080, 45, 1, 3, False),     # 4:3, 151.6 MHz
  # ("1920x2160i@71", 202000, 1920, 605, 40, 176, 1080, 45, 2, 4, True),     # needs ALLOW_INTERLACED and PCLK_MAX_MHZ = 205
)

# Hardware watchdog (8 s). Turn off while debugging at the REPL.
USE_WATCHDOG = True
