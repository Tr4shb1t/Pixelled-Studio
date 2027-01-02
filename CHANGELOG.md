# Changelog

**English** · [Deutsch](CHANGELOG.de.md) · [Home](README.md)

## 0.2.1

- In expert mode, **Pico neu starten** restarts the Pico after confirmation and preserves the active library slot. Export diagnostics first. Counters start over on reboot. Minimum free RAM now includes the display mode, effect ID or animation frame count and RGB cache state.
- Studio defaults to **gamma 1.8 and 110% saturation** on RGB panels running Pixelled 1.2.0. Studio corrects the output after layer blending and before global brightness. The preview, saved scenes and MCP snapshots retain their original RGB values. RGBW panels and Pixelled 1.1.0 keep linear output.
- Send the exact HTTP content length for `panel_snapshot`. Prefer one write and fall back to smaller blocks under memory pressure.
- Track local snapshot writes and early garbage collections. Compare 120 frames with their transmission records on macOS.
- Accept up to 6144 bytes including metadata on MCP. Keep the 4096-byte Studio API limit.
- Discard excess input within bounded time and size limits and send HTTP 413 with JSON in one write.
- Show per-stage RAM minima, the latest size rejection and connection failures. Include a macOS test for request boundaries, animations and uploads.
- Inspect the last ten requests and events in RAM using Studio diagnostics or the separately enabled `panel_diagnostics` MCP tool.
- A preconnected socket waiting for HTTP headers leaves the request handler available to other clients.
- Request `PM_NONE` on each station connection and report the actual mode in status and diagnostics. Access point settings stay unchanged.
- Include the three-hour macOS WLAN test in Privat. Keep the 40 ms client delay for MCP.

## 0.2.0

- Bundle Pixelled 1.2.0 including `_native.mpy`. Update packages include a separate library ZIP under `Privat`.
- Keep 1.1.0 boot compatibility. Enable parallel mixing with 1.2.0 on DMA. Schedule frames at up to 60 FPS and reset missed deadlines after a stall.
- Prepare short animations and effect sprites for bitmap rendering. Limit the frame cache to 12 KiB.
- Fix slow playback on the first send after boot. If Studio cannot cache a frame sequence while loading it, it retries once after releasing the previous scene.
- Render snow and shooting stars with one RGB bitmap per frame. Precompute particle positions, color levels and the meteor path when starting the scene.
- Speed up the heartbeat effect on multicolor frames using compact brightness tables and a reusable RGB buffer. Preserve the original color rounding. Fall back to drawing rows if the heap lacks a contiguous frame buffer.
- Report measured FPS, free heap, Viper and parallel mixing in Studio, HTTP and MCP. Preserve existing permissions for all nine tools.
- Run live status checks in the background with a 3.5-second timeout. The local expert server accepts new browser connections while keeping Pico commands in sequence.
- Send HTTP headers and body together in the desktop client. For MCP only, wait 40 ms after connecting to reduce latency on the Pico W hotspot. External MCP clients control their own timing.
- [19 additional MCP tools](MCP.md) for drawing, overlays, local time, supplied weather readings, RGB storage and scheduled playback. Updates leave new permissions off.

- Use prepared pixel masks for clocks and tickers. Account for render time when scheduling media and overlay updates.
- Use consistent ZIP names for new installations, configuration edits and updates.

### Updating from 0.1.2

Use the [0.2.0 wizard](README.md#updates). Back up the Pico and the current private folder. Update Studio over USB. You can then try the library over Wi-Fi in expert mode. Check startup content and MCP permissions after the change.

## 0.1.2

First public Studio release for Raspberry Pi Pico W, MicroPython 1.29.0 and Pixelled 1.1.0.

- Package the editor, graphics library, device modules and expert tools in one offline HTML wizard. Choose a home network or a password-protected hotspot with QR codes.
- Draw images, scroll text, play frames and effects, or write LED programs. Save the active scene for startup. The editor supports Tab, block indentation and undo.
- Choose password, display key or disabled direct access. Reserve one boot for USB maintenance. Manage trusted Python, library trials and MCP permissions in expert mode.
- Allow up to nine MCP tools. Queue concurrent requests so a client's event-stream probe can run alongside tool discovery. The Pico still processes only one request at a time.
- Report the Studio version at boot, show Wi-Fi status and separate login timing from the status request. Password derivation can take several seconds on mobile devices.

### Updating from 0.1.1-test.1

Back up the board and private files. Import the original ZIP or matching configuration into **Update vorbereiten**. For an older installation use its original `private/board/plsettings.py` if needed. Keep the existing Pixelled 1.1.0 library selected on the board by leaving the optional base-library checkbox clear. Transfer `studio/`, `studio.gz` and finally `main.py` over USB. Retain the matching MCP key files locally. An older HTTPS trial switches to HTTP. Use a trusted network.
