# Build and test

**English** · [Deutsch](build.de.md) · [Home](../README.md)

Run from the Studio repository root. Extract the **release asset** [Pixelled-1.2.0.zip](https://github.com/Tr4shb1t/Pixelled/releases/download/v1.2.0/Pixelled-1.2.0.zip) into a sibling directory named `Pixelled`. It must contain both `pixelled/` and `pico_w_mpy/pixelled/`. The automatic GitHub source archive lacks the compiled modules. Use Python 3.10+, mpy-cross 1.29.0, Node.js and Playwright for Python with Chromium.

```sh
python3 build.py --pixelled ../Pixelled --mpy-cross mpy-cross
PYTHONPATH=../Pixelled:. python3 -m unittest discover -s tests
node tests/theme.cjs
python3 tests/browser_live.py
python3 tests/browser_diagnostics.py
python3 tests/browser_restart.py
python3 tests/browser_setup.py Pixelled-Studio-Setup-0.2.1.html
python3 tests/browser_versions.py Pixelled-Studio-Setup-0.2.1.html
```

Open the generated `web/studio.html` for a local preview. The installer generates device files using the settings you entered. The browser tests use fictional credentials and a simulated GitHub catalogue. Set `CHROMIUM` to an optional executable path. Set `PL_MICROPYTHON` and `PL_PIXELLED` to the absolute paths of Unix MicroPython 1.29.0 and the Pixelled source directory for the integration test. This uses the compiled release modules, a simulated radio and an in-memory matrix. It alternates stills and animations five times with live polling in each interface. Unix MicroPython uses a 210 KiB heap for 64-bit objects. Measure free memory and frame rate on the Pico separately. Run `tests/bionic_queue.py` in a temporary directory with the compiled Studio modules under `studio/` using Unix MicroPython.

A preview build blocks `--catalog` while the `build` marker is present. For a new release, update version constants and `versions.json`. Build with `--catalog` to stage a compatible pair in `updates/`. Never replace an already published package in place. Check the board, direct login, expert mode, MCP permissions and recovery before tagging. Keep all private data out of Git.

The browser dependencies are bundled. To rebuild the optional WebAssembly module use Zig 0.13.0 and `sh vendor/build-wasm.sh /path/to/mbedtls` with Mbed TLS 3.6.6. For JavaScript run the following in `vendor/`.

```sh
npm ci
npx esbuild entry.js --bundle --minify --outfile=password.js
npx esbuild node_modules/qrcode-generator/qrcode.js --bundle --minify --global-name=makeQR --outfile=qr.js
```

For the live hardware check, use the generated `Privat/test_pico.py` and inspect the physical output. Verify the USB maintenance boot with Thonny. Keep the matching setup ZIP, the full board backup and the latest private keys off GitHub.

A normal build stages a test catalogue in `dist/updates/` and leaves the public list unchanged. Also run the integration test with Pixelled 1.1.0 to cover the transition before the Wi-Fi update. Unix MicroPython verifies the RP2040 files in the inactive slot. Use a Pico W for native execution and panel timing.
