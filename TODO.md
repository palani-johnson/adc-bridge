# To do

Open work for the rev B board. When an item is done, remove it and record the result in [`README.md`](README.md) or [`docs/DESIGN.md`](docs/DESIGN.md).

## Open

- [ ] **1600×1200@65 through the DP-to-VGA cable.** Find out if the PC accepts this mode through the cable (175.5 MHz pixel clock). At this time the PC does not offer it, so the display uses 1280×1024@75. Probable cause: `ddcutil detect` shows the EDID on DP-1 as "RGT" (product 0x1252, 2020), which is the cable's own EDID, not the EDID of the CRT (29 Nov 2026). `just firmware edid` can make an EDID for an override (`drm.edid_firmware` on Linux).
- [ ] **Name the display correctly.** The PC shows the CRT with the cable's EDID ("RGT", no model name), not as the Apple Studio Display. Explore an EDID override with the CRT's own EDID: a 5 s push on a button logs it, and `just firmware edid` can clean it (`drm.edid_firmware` on Linux). The same override can also give the 1600×1200@65 mode (the item above).
- [ ] **24 V plug orientation.** The plug of the brick can go into the jack the wrong way round, and the board has no reverse-polarity protection. With the plug reversed, the body diode of Q1 and D2 probably put a near short across the brick (from the schematic; not measured). Mark the plug and the panel, or key the jack, so that the plug goes in only one way. A reverse-polarity diode or P-FET on a later board revision is also possible.
- [ ] **VIN reads 1.3–1.7 V with no brick.** With only the USB of the Pico connected, the log shows VIN 1.3–1.7 V. The meter check at J1 (USB only) was good on 29 Nov 2026, so it is probably not a backfeed. Find out if it is ADC offset or leakage into the 100k/10k divider, and if the firmware must correct it.
- [ ] **USB-C Pico.** The installed Pico (SC0915) has micro-USB. All plug-in modules must be USB-C. A pin-compatible USB-C Pico board fits the same footprint (`docs/DESIGN.md`).
