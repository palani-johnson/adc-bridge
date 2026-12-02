# PC setup for the Studio Display

This folder has the PC side of the CRT: the EDID, the colour profile and the geometry controls over USB. The results are from tests on 29–30 Nov 2026, with a Linux PC (CachyOS, kernel 7.3.6, AMD GPU, KDE Plasma 6.8.3 on Wayland), the DP-to-VGA cable and the rev B board.

| File                            | Content                                                                                                           |
| ------------------------------- | ----------------------------------------------------------------------------------------------------------------- |
| `studio-display-edid.bin`       | The 128-byte EDID of the CRT, read over its USB (feature report 0x02). It is the same as the EDID on the DDC bus. |
| `studio-display-edid-g27.icc`   | Display profile made from that EDID: its primaries and white point, gamma 2.7.                                    |
| `60-apple-studio-display.rules` | udev rule: the logged-on user can open the USB controls of the display.                                           |

## EDID

`edid-decode studio-display-edid.bin` shows:

- Manufacturer APP (Apple), product 0x9213, made in 2000, name "StudioDisplay".
- Analog input, separate sync, gamma 2.70.
- Primaries: red 0.6259, 0.3378; green 0.2783, 0.6005; blue 0.1503, 0.0683. White 0.2832, 0.2978 (approximately 9300 K).
- Two modes only: 1280×1024@75.02 (79.98 kHz, 135 MHz) and the preferred mode 1600×1200@64.33 (79.90 kHz, 168.75 MHz).
- Range limits: 60–180 Hz V, 78–82 kHz H, 170 MHz maximum. (The firmware wake window is 78–83 kHz.)

### The PC sees the EDID of the CRT only if the CRT has power

The cable reads the EDID over the DDC bus when it is connected or when the PC starts. If the CRT has no 24 V at that time, the EDID memory of the CRT does not answer. The cable then gives its own EDID: "RGT", product 0x1252, with 1920×1080 and other modes that the CRT cannot show. KDE then treats the display as a different screen, with no name, no 1600×1200 and none of its settings.

Test, 29 Nov 2026: with the CRT on, a disconnect and connect of the DP cable at the PC gave the CRT's EDID, the same bytes as `studio-display-edid.bin`, with no EDID override in the kernel.

Until the firmware supplies the EDID (see [issue #1](https://github.com/palani-johnson/adc-bridge/issues/1)): if KDE shows the display as "RGT", make sure that the CRT is on, then disconnect and connect the DP cable at the PC.

The cable operates at 1600×1200@64.33 (168.75 MHz). This is now the mode in use.

An EDID override through debugfs (`/sys/kernel/debug/dri/*/DP-1/edid_override`) also works, but the amdgpu `trigger_hotplug` file then left DP-1 "disconnected". A real disconnect and connect of the cable applied the override. A permanent override (`drm.edid_firmware`) was not installed.

## Colour

KDE settings for the CRT (System Settings → Display):

| Setting        | Value                                         |
| -------------- | --------------------------------------------- |
| Resolution     | 1600 × 1200, 64.33 Hz                         |
| RGB range      | Full                                          |
| Color profile  | ICC profile: `pc/studio-display-edid-g27.icc` |
| Color accuracy | Prefer color accuracy                         |
| Brightness     | 100%                                          |

The black level of the CRT is low. In the [Lagom black level test](http://www.lagom.nl/lcd-test/black.php) (full screen, dark room), the first square that shows is:

| Setup                                         | First square seen         |
| --------------------------------------------- | ------------------------- |
| RGB range Full, sRGB (the default)            | 20–25                     |
| RGB range Limited, sRGB                       | 6 (but white is 8% lower) |
| RGB range Full, `studio-display-edid-g27.icc` | 10–11 (white is full)     |

A second profile, Rec. 1886 with a black level of 0.5 cd/m², looked worse and is not used.

The KDE brightness control for this display is software dimming: KWin scales the video signal. The CRT has no brightness control (VCP 0x10) over USB. Contrast (0x12) is at its maximum, 96. The black level of the tube itself is set inside the display, with the G2 ("screen") control on the flyback transformer. Only a trained technician must adjust it, because it is near approximately 25 kV.

### How the profile was made

DisplayCAL 3.9.17 (ArgyllCMS 3.5.0), Tools → Create synthetic ICC profile:

| Row        | X       | Y        | Z        | x       | y       |
| ---------- | ------- | -------- | -------- | ------- | ------- |
| Whitepoint | 95.0974 | 100.0000 | 140.6985 | 0.28320 | 0.29780 |
| Red        | 39.7562 | 21.4565  | 2.3057   | 0.62590 | 0.33780 |
| Green      | 31.3477 | 67.6402  | 13.6519  | 0.27830 | 0.60050 |
| Blue       | 23.9935 | 10.9032  | 124.7408 | 0.15030 | 0.06830 |

Black point off, white level 100 cd/m², black level 0, tone curve Rec. 1886 with gamma 2.7 (with black level 0 this is a 2.7 power curve), black point compensation off, technology Cathode Ray Tube. `iccdump -v 2` shows an ICC 2.2 display profile with a gamma of 2.699 on each channel.

## Geometry over USB

The display is a USB HID monitor (USB Monitor Control Class, usage page 0x82). Its controls are feature reports. The report ID is the VCP code.

| Code | Control                                              | Range   | Value on 29 Nov 2026 |
| ---- | ---------------------------------------------------- | ------- | -------------------- |
| 0x12 | Contrast                                             | 0–96    | 96                   |
| 0x20 | Horizontal position                                  | 0–96    | 63                   |
| 0x30 | Vertical position                                    | 0–96    | 59                   |
| 0x22 | Horizontal size                                      | 0–96    | 73                   |
| 0x32 | Vertical size                                        | 0–96    | 70                   |
| 0x24 | Pincushion                                           | 0–96    | 75                   |
| 0x42 | Trapezoid (keystone)                                 | 0–96    | 48                   |
| 0x40 | Parallelogram                                        | 0–96    | 67                   |
| 0x44 | Rotation (tilt)                                      | 0–255   | 116                  |
| 0x28 | Horizontal convergence                               | 0–255   | 99                   |
| 0x38 | Vertical convergence                                 | 0–255   | 126                  |
| 0x01 | Degauss: write 1                                     | 0–1     | —                    |
| 0xb0 | Settings: write 1 to store all values in the display | 0–2     | —                    |
| 0xd6 | Power state (read-only): 1 on, 2 sleep, 4 off        | 0–4     | 1                    |
| 0xae | Vertical frequency (read-only)                       | 0–65535 | 7600                 |
| 0x02 | The EDID (128 bytes)                                 | —       | —                    |

Values set without 0xb0 stay until the display loses power or the mode changes.

Apple-specific codes: 0xe0 accepts a write (0 → 64 read back) but showed no change on the screen. 0xe2 and 0xf0, 0xf2, 0xf4, 0xf6, 0xf8, 0xfa always read 255 and do not accept a write. We did not find a black-level control.

### Tools

- **usbmonctl** ([github.com/ondrej-zary/usbmonctl](https://github.com/ondrej-zary/usbmonctl), v1.4, commit 9e74130): build it with `make`; `make install` is not necessary. `usbmonctl -l` lists all controls and values. `usbmonctl -g F,0x22 /dev/usb/hiddevN` reads one, and `usbmonctl -s F,0x22=73 /dev/usb/hiddevN` writes one. Only `-s` writes.
- **ddcutil 3.0.2 does not operate with `--enable-usb`** on this PC. It aborts (an assertion in `dpms_check_drm_asleep_by_dref`, a double free at exit, or a segfault with `--trace`), so use usbmonctl.
- The hiddev node is root-only by default. Install `60-apple-studio-display.rules` (see its header). Then the user at the seat has read/write access (`getfacl` shows `user:<name>:rw-`). Reported as [Issue#666](https://github.com/rockowitz/ddcutil/issues/666)
