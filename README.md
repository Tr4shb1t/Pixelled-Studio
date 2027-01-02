# Pixelled Studio 0.2.1

**English** · [Deutsch](README.de.md)

[**Download the setup wizard**](https://github.com/Tr4shb1t/Pixelled-Studio/releases/download/v0.2.1/Pixelled-Studio-Setup-0.2.1.html) · [API and MCP](API.md) · [Changelog](CHANGELOG.md) · [MIT license](LICENSE) · [Tr4shb1t on GitHub](https://github.com/Tr4shb1t)

**Draw pixel art, scroll text and run animations on a Raspberry Pi Pico W over Wi-Fi.** The Pico serves the editor and runs the display. Once a scene is running, you can close the browser. Save it as the startup scene to bring it back after a power cycle.

![Pixelled Studio in dark mode with a sunset on a 32 × 16 matrix](docs/studio.png)

*Offline preview. The editor and wizard are in German. This guide gives the button labels as they appear on screen.*

[Quick start](#quick-start) · [Hotspot](#pico-hotspot) · [First animation](#first-animation) · [Expert mode](#expert-mode) · [AI clients](#ai-clients) · [Updates](#updates) · [Troubleshooting](#troubleshooting)

## What's new in 0.2.1

- **Diagnose** shows recent requests, Wi-Fi events and the display mode at the lowest free RAM reading. Select **Aktualisieren** and **JSON speichern** before restarting. Live status does not fetch additional diagnostic reports.
- **Pico neu starten** in expert mode keeps the current library slot. Studio reconnects automatically if the IP stays the same.
- **RGB output** with Pixelled 1.2.0 defaults to gamma 1.8 and 110% saturation. Previews, saved scenes and snapshots retain their original values. For linear output, add `COLOR_PROFILE = False` to `plsettings.py` on the board and restart. RGBW and Pixelled 1.1.0 stay linear.
- **Wi-Fi** station mode requests `PM_NONE` to reduce latency. This can increase power consumption. Hotspot settings stay unchanged.

[Long-run test results](RELEASE.md) · [Diagnostics and macOS checks](docs/diagnostics-test.md#english)

## Quick start

Download **Pixelled-Studio-Setup-0.2.1.html** from the release. That single file includes the editor, Pico modules, [Pixelled 1.2.0](https://github.com/Tr4shb1t/Pixelled/releases/tag/v1.2.0) and local Python tools. It runs offline. The Pico needs [MicroPython 1.29.0 for Pico W](https://micropython.org/download/RPI_PICO_W/) installed separately.

| What you need | Supported configuration |
|---|---|
| Controller | Raspberry Pi Pico W, RP2040 |
| Matrix | Up to 512 addressable LEDs, 8–64 pixels per axis. The standard editor uses RGB and leaves white at zero on RGBW hardware. |
| Default wiring | GP0, two 32 × 8 RGB panels stacked vertically, columns wired in a zigzag. First LED at bottom right on the top panel and top left on the bottom panel. |
| Network | 2.4 GHz Wi-Fi or the Pico's own hotspot |
| Computer | Current desktop browser and [Thonny](https://thonny.org/) for installation. Python 3.10+ for diagnostics and expert mode. |

**Power and access.** Power the panels separately, with a common ground. Disconnect any direct external 5 V feed to the Pico before using USB unless the supplies are properly isolated. See [Powering Raspberry Pi Pico W](https://datasheets.raspberrypi.com/picow/pico-w-datasheet.pdf). Start at low brightness. The manual limit does not measure or regulate current. Use a trusted network. HTTP traffic, including access tokens, is unencrypted. Do not forward the Pico's port to the internet.

1. Back up the entire board and your existing private folder. Open the downloaded HTML file locally. Choose **Neuinstallation** for a blank MicroPython board. Already running Studio? See [Updates](#updates).
2. Enter the panel dimensions, data pin and start corners. Use **Verdrahtung** to trace the wiring from the front. Set a conservative brightness limit.
3. Choose **Heimnetz** for your existing network or **Pico-Hotspot** for standalone operation. Under **Zugriff**, set a separate Studio password of at least eight characters. Leave MCP off until needed.
4. Choose **ZIP erstellen** and extract the archive locally. The ZIP contains the Wi-Fi password and keys in plain text. **Keep the ZIP and the entire Privat folder private.** Use a new folder for each device.
5. In Thonny, select the Pico interpreter and stop the running application. Copy the **contents** of `Pico/` to the root of the board. Transfer the subdirectories first, then the remaining files and `main.py` last. Keep `Privat/` on the computer.
6. Restart. In home network mode, open the HTTP address shown on the display, in Thonny or in the router's DHCP list. Sign in, select **Pixelbild** → **Sonnenuntergang** and send it at low brightness. Check the orientation of both panels.

<details>
<summary>Panel setup preview</summary>

![Panel dimensions and start corners in the wizard](docs/setup.png)

</details>

## Pico hotspot

Join the configured Wi-Fi network and stay connected if the phone reports no internet. Open [http://192.168.4.1/](http://192.168.4.1/). The private `Privat/Hotspot.html` card has QR codes for both steps. The Wi-Fi password is separate from the Studio login. The wizard generates 16 characters by default and accepts 8–63 printable ASCII characters without spaces at either end.

**Einrichtung bearbeiten** switches between hotspot and home network. Save the previous configuration separately before switching. The two modes are exclusive. Losing home Wi-Fi does not launch a fallback hotspot. A cloud model needs its own internet connection.

## First animation

In **Python** on the Pico web page, paste this example and choose **LED-Programm senden**. A small dot crosses the middle row once every `80 × width` milliseconds.

```python
def draw(m, frame, state):
    x = frame % m.width
    m.set_pixel(x, m.height // 2, (255, 80, 20))
    return 80
```

The browser translates this restricted LED language into drawing commands. The Pico checks them again. Use integer expressions, `abs`, `frame`, dimensions and the drawing commands in the editor help. Programs are limited to 32 instructions, six shapes and a frame interval of 16–2000 ms. For full MicroPython use expert mode.

Choose **Aktive Anzeige als Startbild** to save. **Panel aus** turns off the LEDs while Wi-Fi remains available. Send another scene to light them again.

For a quick playback check, go to **Animation → Einzelbilder**, select **Nachtflug**, choose **60 FPS** and click **An Panel senden**. See [Check frame rate](#check-frame-rate).

## Expert mode

Open a terminal in the generated `Privat/` directory. Replace the hotspot IP below with your Pico's IP when on home Wi-Fi. On Windows substitute `py` for `python3`.

```sh
python3 test_pico.py 192.168.4.1
python3 studio.py 192.168.4.1
```

The first command checks versions, web files and enabled MCP tools without changing the display. The second opens the [local expert interface](http://127.0.0.1:8765/). Stop it with Ctrl+C. Expert code has full device access. Only run trusted programs and never paste `admin.key` into a web page.

The normal UI supports a shared password, a display key or disabled direct access. Password mode also accepts `display.key` for API calls. **Angemeldet bleiben** remembers a session for up to 12 hours or until reboot or logout. The Pico keeps up to four sessions. Login can take longer on phones. The footer separates password processing from the status request.

## AI clients

Enable MCP during setup or in local expert mode. Start with **Status lesen** in the wizard or **Status abfragen** in expert mode. **Alle aktivieren** selects all [29 tools](MCP.md). Save only the permissions you intend to give. Clients connect directly to the Pico, even when the expert server is stopped.

| Client | Configuration |
|---|---|
| Bionic | Select web address, enter `http://192.168.4.1/mcp` in hotspot mode and choose access token. Paste only the contents of the matching `Privat/mcp-<ID>.key`. Leave out the Bearer prefix and remove any manual Authorization header. |
| Strata | Merge the entry in `Privat/strata.json` into the existing MCP settings. Replace `PICO-IP` if needed. Start a new chat. |

On home Wi-Fi replace the host in the URL. Try “Call panel_status with no arguments and report the free memory.” Check that an actual tool call appears. [API and tool examples](API.md) cover text, pixel art, brightness, animations and effects.

## Check frame rate

<details>
<summary>Nachtflug with eight frames and a 60 FPS target</summary>

![Nachtflug with eight frames and a 60 FPS target](docs/nightflight.png)

</details>

Open **Animation**, select **Nachtflug** and **60 FPS**, then click **An Panel senden**. The selected rate is a target. The Pico measures completed scene submissions to the display driver over at least one second. **Live** refreshes the readings every three seconds while the page is visible. **Status** requests a single reading. Compare the same scene at the same brightness. Wi-Fi activity, RGBW and complex effects may lower the result.

**Viper** reports availability of Pixelled's accelerated core. **Parallel Mix** indicates whether Pixelled can compose the next frame while DMA sends the previous one. Pixelled disables this option if the extra buffer cannot be allocated. For 512 RGB LEDs the buffer uses 1536 bytes when needed.

In the 32 × 16 RGB hardware test with Pixelled 1.2.0, **Nachtflug** reached about 59–60 FPS with Live enabled. Free RAM settled at 57–61 KiB. These figures describe this scene with DMA, Viper and parallel mixing enabled.

If a live read times out, Studio shows **Keine Daten** after 3.5 seconds and tries again. Keep one Studio tab open when troubleshooting connectivity. The local server sends commands to the Pico in sequence.

## Updates

Use the new [0.2.1 setup wizard](https://github.com/Tr4shb1t/Pixelled-Studio/releases/download/v0.2.1/Pixelled-Studio-Setup-0.2.1.html). Older wizards only list compatible packages. To verify the HTML on macOS, optionally download `SHA256SUMS` from the same release into the same directory and run `shasum -a 256 -c SHA256SUMS`.

**Moving from Studio 0.2.0.** Back up the board and your `Privat` folder. Choose **Update vorbereiten** and import the matching `Privat/device.json` or personal ZIP. Keep Pixelled 1.2.0 installed. In USB maintenance mode, copy `studio/`, then `studio.gz`, then `main.py`. Restart the Pico and run expert mode from the new `Privat` folder. Existing MCP permissions stay in place. To enable `panel_diagnostics`, grant **Diagnose lesen** under **MCP**.

**Moving from Studio 0.1.2.** Back up the board and private folder. Leave the base library checkbox clear. Transfer Studio over USB and verify that 0.2.1 starts with your existing library. Copy any current `mcp-*.key` files from the backup to the new `Privat` directory. Run expert mode from there, open **Bibliothek** and try the included `Pixelled-1.2.0-Pico-W.zip`. Confirm within 120 seconds after checking the display. This preserves the previous base slot.

| Task | Procedure |
|---|---|
| Update Studio | Select **Update vorbereiten**, import the latest matching `Privat/device.json` or personal ZIP and transfer the generated Studio files by USB. The default update replaces `studio/`, `studio.gz` and `main.py`. Wi-Fi settings, keys, brightness, startup scene and MCP permissions stay on the Pico. |
| Edit configuration | **Einrichtung bearbeiten** also writes `plsettings.py`. Clear incompatible startup content before changing the layout. Keep the latest private files. |
| Replace the base library | Select **Pixelled-Bibliothek im Basis-Slot mitliefern** only when needed. It replaces `pixelled/`. An active A/B slot still takes precedence. |
| Test a library over Wi-Fi | In expert mode open **Bibliothek**, upload a trusted Pixelled release ZIP and confirm the trial within 120 seconds. Unconfirmed trials fall back. The uploader accepts library packages only. |

**USB-Wartung** pauses Studio for exactly the next boot. Use that boot to transfer the files in Thonny. Restart again to resume. Back up before every transfer. An older HTTPS test installation switches to plain HTTP with this update.

**Auf Updates prüfen** fetches a public compatibility list only on request. **Auswahl von GitHub laden** checks both downloads against SHA-256 values from that list. A failed check keeps the previous selection. **Offline-Version nutzen** restores the bundled files. The wizard never contacts the board or uploads private settings. Make online selections before switching to the hotspot.

## Troubleshooting

| Symptom | Check |
|---|---|
| No IP on the panel | Check Thonny or the router. A saved program, display-off state or library trial can suppress the startup message. |
| Wrong orientation | Verify panel order, start corners and row versus column wiring using **Verdrahtung**. |
| Login fails after an update | Check the device configuration used for the update. A previous ZIP can contain a different password salt. |
| MCP cannot connect | Verify the Wi-Fi network, URL and token. Check `test_pico.py` from the correct private folder. A GET 405 can be normal. POST tools/list must succeed. |
| Private folder out of date | Expert changes do not rewrite `device.json`. Back up current MCP key files separately. Reissue a missing MCP key in expert mode and update clients. |

## Project and AI assistance

[Tr4shb1t](https://github.com/Tr4shb1t) develops Pixelled Studio separately from the Pixelled graphics library. ChatGPT by OpenAI assisted with design, code, tests and documentation. Hardware checks for 0.2.1 RC5 used a Pico W and two 32 × 8 panels in RGB mode. The earlier Bionic check covered tool discovery and status. See [build and tests](docs/build.md) and [third-party notices](docs/licenses.md).

Report issues [on GitHub](https://github.com/Tr4shb1t/Pixelled-Studio/issues) with board, versions and steps to reproduce. Remove passwords, tokens and identifying network details. Never attach a generated installation ZIP.
