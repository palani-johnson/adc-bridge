"""Board pin map and policy settings. Edit the policy values to taste."""

# Raspberry Pi Pico GPIO numbers (must match the gpio map in hardware/adc_bridge.py, rev B)
PIN_MON_SDA = 2        # I2C1 -> BSS138 shifters -> display DDC (5 V, shared with the VGA dongle)
PIN_MON_SCL = 3
PIN_HSYNC = 7          # PWM slice 3 channel B, used as an edge counter
PIN_VSYNC = 8
PIN_MON_EN = 9         # high = 24 V to the display
PIN_SOFTPWR = 11       # display front button (ADC pin 13), active low, external 10k pull-up
PIN_LED_A = 13         # green: display active
PIN_LED_B = 14         # amber: status / fault
PIN_BTN = 15           # on-board WAKE button, active low
ADC_HOST_5V = 26       # VGA pin 9 (+5 V from the dongle) through 10k/15k
ADC_VIN = 27           # 24 V input through 100k/10k

VIN_SCALE = 11.0
HOST_5V_SCALE = 25.0 / 15.0
HOST_5V_MIN_V = 4.0    # above this the PC (or the dongle) is on

# Sync window the CRT accepts (kHz). Outside it the bridge will not send the wake command.
H_MIN_KHZ = 78.0
H_MAX_KHZ = 83.0
H_PRESENT_KHZ = 10.0    # anything above this counts as "video present"

# Timing policy (seconds unless noted)
POWER_SETTLE_S = 2.0    # after applying 24 V, before talking to the display
WAKE_RETRIES = 5        # wake writes per attempt; the display gives no confirmation, so all are sent
WAKE_SPACING_S = 2.0
FAULT_RETRY_S = 30.0    # when the display never ACKed a wake write, try again after this
SIGNAL_LOSS_S = 2.0     # no sync for this long = host asleep: send soft-off once
OFF_AFTER_S = 30 * 60   # cut 24 V after this long without sync (0 = never)
HOST_LOSS_S = 3.0       # host +5 V gone this long = PC off: cut 24 V (0 = ignore host +5 V)
LONG_PRESS_S = 5.0      # long presses are logged only (free for future use)

# EDID tools (tools/edidtool.py, and bridge.show_edid() on the board). The board itself does
# not change the EDID the PC sees; a sanitised copy can be loaded on the PC as an EDID override.
# ALLOW_INTERLACED keeps interlaced timings that are inside the H window (the display's own EDID
# has none, so this matters mostly for EXTRA_MODES). Whether the DP-to-VGA dongle passes an
# interlaced stream depends on the dongle: test it.
ALLOW_INTERLACED = False
# EDID pixel-clock ceiling in MHz: set it to what your DP-to-VGA dongle's DAC handles.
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
