# Build und Tests

[English](build.md) · **Deutsch** · [Startseite](../README.de.md)

Führe die Befehle im Hauptverzeichnis des Studio-Repositorys aus. Entpacke die **Release-Datei** [Pixelled-1.2.0.zip](https://github.com/Tr4shb1t/Pixelled/releases/download/v1.2.0/Pixelled-1.2.0.zip) neben dem Studio-Verzeichnis als `Pixelled`. Es müssen sowohl `pixelled/` als auch `pico_w_mpy/pixelled/` vorhanden sein. Das automatische Quellarchiv von GitHub enthält keine kompilierten Module. Benötigt werden Python ab 3.10, mpy-cross 1.29.0, Node.js und Playwright für Python mit Chromium.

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

Öffne die erzeugte `web/studio.html` für eine lokale Vorschau. Die eigentlichen Gerätedateien entstehen im Einrichtungsassistenten. Die Browsertests verwenden erfundene Zugangsdaten und einen simulierten GitHub-Katalog. Optional kannst du mit `CHROMIUM` den Browserpfad setzen. Für den Integrationstest setze `PL_MICROPYTHON` und `PL_PIXELLED` auf die absoluten Pfade zu Unix-MicroPython 1.29.0 und zum Pixelled-Quellordner. Der Test nutzt die kompilierten Module aus dem Release, simuliert WLAN und LED-Matrix und wechselt mit aktiver Live-Anzeige in beiden Oberflächen jeweils fünfmal zwischen Standbild und Animation. Der Unix-Test verwendet einen Heap von 210 KiB für 64-Bit-Objekte. RAM und Bildrate auf dem Pico separat messen. Starte `tests/bionic_queue.py` unter Unix-MicroPython in einem temporären Verzeichnis mit den kompilierten Studio-Modulen in `studio/`.

Ein Vorab-Build blockiert `--catalog`, solange die Kennung `build` gesetzt ist. Für eine neue Version die Konstanten und `versions.json` anpassen. Mit `--catalog` eine kompatible Kombination in `updates/` erstellen. Veröffentlichte Pakete nicht überschreiben. Vor dem Tag das Board, direkte Anmeldung, Expertenmodus, MCP-Freigaben und Wiederherstellung prüfen. Keine privaten Daten in Git aufnehmen.

Die Browserabhängigkeiten sind enthalten. Für das optionale WebAssembly-Modul Zig 0.13.0 und `sh vendor/build-wasm.sh /pfad/zu/mbedtls` mit Mbed TLS 3.6.6 verwenden. Für die JavaScript-Dateien in `vendor/` ausführen.

```sh
npm ci
npx esbuild entry.js --bundle --minify --outfile=password.js
npx esbuild node_modules/qrcode-generator/qrcode.js --bundle --minify --global-name=makeQR --outfile=qr.js
```

Für den Hardwaretest das erzeugte `Privat/test_pico.py` verwenden und das tatsächliche Bild kontrollieren. Den USB-Wartungsstart mit Thonny prüfen. Das passende Setup-ZIP, die vollständige Board-Sicherung und die aktuellen privaten Schlüssel gehören nicht auf GitHub.

Der lokale Build legt den Testkatalog in `dist/updates/` ab. Der öffentliche Katalog bleibt unverändert. Prüfe mit der bisherigen Bibliothek 1.1.0 auch den Start vor dem WLAN-Update. Die Unix-Simulation prüft das Schreiben der RP2040-Dateien in den inaktiven Slot. Nur ein Pico W kann deren native Ausführung und die Bildrate auf dem Panel bestätigen.
