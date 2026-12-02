# PC setup for the Studio Display

This folder has the PC side of the CRT: the EDID, the colour profile, the udev rule and a tool for the USB controls of the display. We tested on 29 Nov–2 Dec 2026 with a Linux PC (CachyOS, kernel 7.3.6, AMD GPU, KDE Plasma 6.8.3 on Wayland), the DP-to-VGA cable and the rev B board.

The folder contains:

- `edid/studio-display-edid.bin`: the 128-byte EDID of the CRT. We read it over USB (feature report 0x02). It is the same as the EDID on the DDC bus.
- `icc/studio-display-edid-g27.icc`: a display profile made from this EDID. It has the primaries and the white point of the EDID, with gamma 2.7.
- `udev/60-apple-studio-display.rules`: a udev rule. It gives the user at the seat access to the USB controls of the display.
- `src/studio_crt_config/`: the `studio-crt-config` tool, a CLI and a terminal UI for the USB controls (geometry, degauss, save, EDID). This folder is its uv package.

## EDID

`edid-decode edid/studio-display-edid.bin` shows these data:

- Manufacturer APP (Apple), product 0x9213, made in 2000, name "StudioDisplay".
- Analog input, separate sync, gamma 2.70.
- Primaries: red 0.6259, 0.3378; green 0.2783, 0.6005; blue 0.1503, 0.0683. White 0.2832, 0.2978 (approximately 9300 K).
- Two modes: 1280×1024@75.02 (79.98 kHz, 135 MHz) and 1600×1200@64.33 (79.90 kHz, 168.75 MHz). The 1600×1200 mode is the preferred mode.
- Range limits: V 60–180 Hz, H 78–82 kHz, pixel clock 170 MHz maximum. The wake window of the firmware is 78–83 kHz.

We use the 1600×1200@64.33 mode (168.75 MHz). The cable operates at this pixel clock.

### The PC gets the EDID of the CRT only when the CRT has power

The cable reads the EDID over the DDC bus when you connect it or when the PC starts. If the CRT has no 24 V at that time, the EDID memory of the CRT does not answer. The cable then sends its own EDID: "RGT", product 0x1252, with 1920×1080 and other modes that the CRT cannot show. KDE then shows a different screen, with no name, no 1600×1200 mode and none of the settings of the CRT.

If KDE shows the display as "RGT", do these steps:

1. Make sure that the CRT is on.
2. Disconnect the DP cable at the PC.
3. Connect the DP cable again.

Test, 29 Nov 2026: with the CRT on, these steps gave the EDID of the CRT, with no EDID override in the kernel. The bytes are the same as `edid/studio-display-edid.bin`. A permanent fix is for the firmware to supply the EDID (see [issue #1](https://github.com/palani-johnson/adc-bridge/issues/1)).

An EDID override through debugfs (`/sys/kernel/debug/dri/*/DP-1/edid_override`) also operates. But after the amdgpu `trigger_hotplug` file, DP-1 stayed "disconnected". A disconnect and a connect of the cable applied the override. We did not install a permanent override (`drm.edid_firmware`).

## Colour

Use these KDE settings for the CRT (System Settings → Display):

- Resolution: 1600 × 1200, 64.33 Hz.
- RGB range: Full.
- Color profile: ICC profile, `pc/icc/studio-display-edid-g27.icc`.
- Color accuracy: Prefer color accuracy.
- Brightness: 100%.

KWin keeps the path of the ICC profile. If you move the file, select it again.

The black level of the CRT is low. We used the [Lagom black level test](http://www.lagom.nl/lcd-test/black.php) (full screen, dark room). These are the first squares that we saw:

- RGB range Full with sRGB (the default): square 20–25.
- RGB range Limited with sRGB: square 6, but white is 8% darker.
- RGB range Full with `studio-display-edid-g27.icc`: square 10–11, and white is full.

We also tried a Rec. 1886 profile with a black level of 0.5 cd/m². It looked worse, and we do not use it.

The KDE brightness control for this display is software dimming: KWin scales the video signal. The CRT has no brightness control (VCP 0x10) over USB. Contrast (0x12) is at its maximum, 96. The black level of the tube is set inside the display, with the G2 ("screen") control on the flyback transformer.

**WARNING:** The G2 control is near approximately 25 kV. Only a trained technician must adjust it.

### How we made the profile

We used DisplayCAL 3.9.17 (ArgyllCMS 3.5.0), Tools → Create synthetic ICC profile, with these values:

| Row        | X       | Y        | Z        | x       | y       |
| ---------- | ------- | -------- | -------- | ------- | ------- |
| Whitepoint | 95.0974 | 100.0000 | 140.6985 | 0.28320 | 0.29780 |
| Red        | 39.7562 | 21.4565  | 2.3057   | 0.62590 | 0.33780 |
| Green      | 31.3477 | 67.6402  | 13.6519  | 0.27830 | 0.60050 |
| Blue       | 23.9935 | 10.9032  | 124.7408 | 0.15030 | 0.06830 |

The other settings:

- Black point: off.
- White level: 100 cd/m².
- Black level: 0.
- Tone curve: Rec. 1886 with gamma 2.7. With black level 0, this is a 2.7 power curve.
- Black point compensation: off.
- Technology: Cathode Ray Tube.

`iccdump -v 2` shows an ICC 2.2 display profile with a gamma of 2.699 on each channel.

## Geometry over USB

The display has only a power button. You must adjust the geometry over USB. The display is a USB HID monitor (USB Monitor Control Class). Its controls are feature reports on the VESA virtual controls page (usage page 0x82). The report ID is the VCP code.

The display keeps a set of values for each mode. The table shows the values in the two modes:

| Code | Control                                              | Range   | 1280×1024@75 (29 Nov) | 1600×1200@64.33 (2 Dec) |
| ---- | ---------------------------------------------------- | ------- | --------------------- | ----------------------- |
| 0x12 | Contrast                                             | 0–96    | 96                    | 96                      |
| 0x20 | Horizontal position                                  | 0–96    | 63                    | 64                      |
| 0x30 | Vertical position                                    | 0–96    | 59                    | 56                      |
| 0x22 | Horizontal size                                      | 0–96    | 73                    | 64                      |
| 0x32 | Vertical size                                        | 0–96    | 70                    | 64                      |
| 0x24 | Pincushion                                           | 0–96    | 75                    | 77                      |
| 0x42 | Trapezoid (keystone)                                 | 0–96    | 48                    | 48                      |
| 0x40 | Parallelogram                                        | 0–96    | 67                    | 48                      |
| 0x44 | Rotation (tilt)                                      | 0–255   | 116                   | 135                     |
| 0x28 | Horizontal convergence                               | 0–255   | 99                    | 181                     |
| 0x38 | Vertical convergence                                 | 0–255   | 126                   | 125                     |
| 0x01 | Degauss: write 1                                     | 0–1     | —                     | —                       |
| 0xb0 | Settings: write 1 to store all values in the display | 0–2     | —                     | —                       |
| 0xd6 | Power state (read-only): 1 on, 2 sleep, 4 off        | 0–4     | 1                     | 1                       |
| 0xae | Vertical frequency (read-only)                       | 0–65535 | 7600                  | 6500                    |
| 0x02 | The EDID (128 bytes)                                 | —       | —                     | —                       |

A value that you set without 0xb0 stays until the display loses power or the mode changes.

Apple-specific codes: 0xe0 accepts a write (0 → 64 read back), but the screen did not change. 0xe2, 0xf0, 0xf2, 0xf4, 0xf6, 0xf8 and 0xfa always read 255 and do not accept a write. We did not find a black-level control.

### USB quirks of the display

The display is USB 1.0, with an 8-byte control endpoint. A program must obey these rules:

- Use a GET_REPORT length that is a multiple of 8. The display does not answer other lengths, and the request times out. The kernel hiddev path rounds the length up to 8. The hidraw path sends the length that the program gives.
- Expect a short answer. The display sends the report ID and the value only: 2 bytes, 3 bytes for 0xae and 129 bytes for the EDID. The report descriptor gives 2 value bytes for most controls, but the display sends 1.
- Send a SET_REPORT with the report ID and the value only.
- Wait 20 ms between requests. With no gap, some requests time out, each after the 5 s timeout of the kernel. In a test of 195 reads, 10 failed with no gap, and 0 failed with a gap of 20 ms.

## Adjust the geometry

### Give the user access to the controls

The hidraw and hiddev nodes of the display are root-only by default. Install the udev rule:

1. Copy `udev/60-apple-studio-display.rules` to `/etc/udev/rules.d/`.
2. Run `sudo udevadm control --reload`.
3. Run `sudo udevadm trigger --action=change --subsystem-match=usbmisc --subsystem-match=hidraw`.
4. Run `getfacl /dev/hidrawN` for the node of the display. Make sure that it shows `user:<name>:rw-`.

### Use studio-crt-config

`studio-crt-config` finds the display by its USB ID (05ac:9213) and uses the first one. On Linux it uses the hidraw node, so the kernel driver keeps the device.

To adjust the geometry in the terminal UI:

1. Run `just pc run`. You can also run `uv run studio-crt-config` in `pc/`.
2. Select a control with ↑ and ↓.
3. Change the value with ← and → (step 1) or Shift+← and Shift+→ (step 10). You can also drag the slider with the mouse. The tool sends the value 0.15 s after the slider stops, and reads it back.
4. Push `s` to store the values in the display (0xb0). Select Save to confirm.

Other keys: `r` sends the start values again, `l` reads all values again, `d` degausses, and `q` quits.

For scripts, use these commands:

- `list`: show each control and its value.
- `get 0x22`: show one value. The code can be hex or decimal.
- `set 0x22 73`: set one value. The display does not store it.
- `save`: store the current values in the display.
- `degauss`: degauss the tube.
- `edid FILE`: write the EDID to a file.

### Other tools

- **usbmonctl** ([github.com/ondrej-zary/usbmonctl](https://github.com/ondrej-zary/usbmonctl), v1.4, commit 9e74130) also operates. Build it with `make`. You do not have to run `make install`. `usbmonctl -l` shows all controls and values. `usbmonctl -g F,0x22 /dev/usb/hiddevN` reads one control, and `usbmonctl -s F,0x22=73 /dev/usb/hiddevN` writes one. Only `-s` writes. The hiddev number can change after a restart.
- **ddcutil 3.0.2 with `--enable-usb` does not operate** on this PC. It stops with an assertion in `dpms_check_drm_asleep_by_dref`, a double free at exit, or a segfault with `--trace`. We reported it as [ddcutil issue #666](https://github.com/rockowitz/ddcutil/issues/666).
