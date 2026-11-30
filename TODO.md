# To do

Open work for the rev B board. When an item is done, remove it and record the result in [`README.md`](README.md) or [`docs/DESIGN.md`](docs/DESIGN.md).

## Open

- [ ] **The Pico supplies the EDID while the CRT is off.** The cable reads the EDID when it is connected or when the PC starts. If the CRT has no 24 V then, the cable gives its own EDID ("RGT"), and KDE loses the name, 1600×1200 and the colour profile of the display ([`pc/README.md`](pc/README.md#the-pc-sees-the-edid-of-the-crt-only-if-the-crt-has-power)). Plan: the Pico answers at I2C address 0x50 on the DDC bus with a copy of the CRT's EDID (`pc/studio-display-edid.bin`) while the 24 V is off, and is silent while the CRT is on. Find out first: I2C target mode in embassy-rp on GP2/GP3 together with the controller mode for the wake writes, and the BSS138 shifters with the Pico as target. Check it against the EDID rule in `docs/DESIGN.md` ("keep the EDID of the display").
- [ ] **24 V plug orientation.** The plug of the brick can go into the jack the wrong way round, and the board has no reverse-polarity protection. With the plug reversed, the body diode of Q1 and D2 probably put a near short across the brick (from the schematic; not measured). Mark the plug and the panel, or key the jack, so that the plug goes in only one way. A reverse-polarity diode or P-FET on a later board revision is also possible.
- [ ] **VIN reads 1.3–1.7 V with no brick.** With only the USB of the Pico connected, the log shows VIN 1.3–1.7 V. The meter check at J1 (USB only) was good on 29 Nov 2026, so it is probably not a backfeed. Find out if it is ADC offset or leakage into the 100k/10k divider, and if the firmware must correct it.
- [ ] **Geometry adjustment (optional).** The geometry controls operate over USB with usbmonctl ([`pc/README.md`](pc/README.md#geometry-over-usb)). A simple GUI and a full-screen crosshatch test pattern at 1600×1200 are not in the repo yet.
- [ ] **USB-C Pico.** The installed Pico (SC0915) has micro-USB. All plug-in modules must be USB-C. A pin-compatible USB-C Pico board fits the same footprint (`docs/DESIGN.md`).
