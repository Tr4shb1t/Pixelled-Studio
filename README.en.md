# Pixelled Studio 0.1.2

[Deutsch](README.md) · [Setup download](https://github.com/Tr4shb1t/Pixelled-Studio/releases/download/v0.1.2/Pixelled-Studio-Setup-0.1.2.html) · [Pixelled library](https://github.com/Tr4shb1t/Pixelled)

Build a browser-controlled LED matrix with a Raspberry Pi Pico W running MicroPython 1.29.0. The standalone HTML file includes the web UI, the controller modules, Pixelled 1.1.0 for RP2040 and a local Python client. It also works without internet access.

1. Back up the entire board and your previous private folder. Open the downloaded HTML file locally in a current desktop browser. The wizard and studio interface are in German.
2. Select **Neuinstallation** for a blank MicroPython board, **Einrichtung bearbeiten** to change an existing setup or **Update vorbereiten** to update the Studio files. Import the latest matching `Privat/device.json` or the original ZIP when updating. Leave the optional library checkbox off to keep Pixelled 1.1.0 on the device.
3. For a new installation check the panel geometry, wiring and brightness limit. The defaults are GP0, two stacked 32 × 8 RGB panels and BR/TL starting corners. Set up a 2.4 GHz network or a password-protected Pico hotspot. Use separate passwords for the hotspot and the studio.
4. Save the generated ZIP privately. It contains credentials. Follow `START.txt` before connecting USB. Disconnect a direct external 5 V feed to the Pico before using USB. Power the LED panels separately. Check the [Pico W datasheet](https://datasheets.raspberrypi.com/picow/pico-w-datasheet.pdf) for power options.
5. Stop the application in Thonny and copy only the contents of `Pico/` to the root of the board. Transfer subdirectories first and `main.py` last. On reboot, open the displayed address. In hotspot mode join the panel's Wi-Fi and open [the studio](http://192.168.4.1/). QR codes are in `Privat/Hotspot.html`.
6. From the new `Privat` directory, run `python3 test_pico.py PICO_IP` for a read-only check, replacing PICO_IP with the actual address. Send a small animation at low brightness and check the physical panel.

Use the direct web UI for drawing, text, animations and a restricted LED language. Run `python3 studio.py PICO_IP` in the same folder for the local expert client, then open [localhost](http://127.0.0.1:8765/). This mode allows arbitrary Python with full device access. Optional MCP tools connect directly to `http://PICO_IP/mcp`. Enable only the tools you want. See [API.md](API.md) for examples.

**Privacy and limits.** HTTP traffic is unencrypted. Use a trusted network without public port forwarding. Remembered display sessions expire after 12 hours or a board reboot. Brightness is manually limited, with no automatic power budgeting. The studio supports up to 512 LEDs and uses RGB channels even on RGBW devices.

**Updates.** The wizard fetches public version metadata only when you click **Auf Updates prüfen**. Choose a compatible pair and click **Auswahl von GitHub laden** to check and use both packages locally. This affects the current browser session. Keep the offline version available. The wizard never sends Wi-Fi credentials or contacts the Pico.

This project was developed with AI assistance.
