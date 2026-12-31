## Pixelled Studio 0.2.0

[**Download setup · Einrichtungsassistent**](https://github.com/Tr4shb1t/Pixelled-Studio/releases/download/v0.2.0/Pixelled-Studio-Setup-0.2.0.html) · [English guide](https://github.com/Tr4shb1t/Pixelled-Studio/blob/v0.2.0/README.md) · [Deutsche Anleitung](https://github.com/Tr4shb1t/Pixelled-Studio/blob/v0.2.0/README.de.md)

### English

Use a Raspberry Pi Pico W to run a Wi-Fi pixel editor, scrolling text, animations and a local MCP endpoint. Install MicroPython 1.29.0 separately. **Download just the HTML file** and open it locally. It includes Pixelled 1.2.0 and works offline. The interface is in German.

- [28 MCP tools with examples](https://github.com/Tr4shb1t/Pixelled-Studio/blob/v0.2.0/MCP.md) now cover overlays, drawing, image readback, storage, playlists and daily schedules. The client supplies weather readings and local time. New permissions stay off on upgrade.
- The first animation after boot can reuse memory from the previous scene. Live status reads time out in the background. In our 32 × 16 RGB Pico W test, **Nachtflug** ran at roughly 59–60 FPS with Live enabled.
- Choose home Wi-Fi or a password-protected hotspot. Copy the generated Pico files via USB before using the browser.
- Try the 60 FPS target and check the measured rate, Viper, parallel mixing and free RAM in Studio or via `panel_status`. Actual frame rates depend on the scene and hardware.
- From Studio 0.1.2, download the new wizard, back up the board and private folder, keep the base library and update Studio over USB first. Then try the included library ZIP from the new private folder over Wi-Fi. Confirm within 120 seconds after checking the display.
- Keep generated ZIPs private. HTTP is unencrypted. Use a trusted network and a conservative brightness limit. There is no automatic current limiting.

[Upgrade instructions and changelog](https://github.com/Tr4shb1t/Pixelled-Studio/blob/v0.2.0/CHANGELOG.md) · [HTTP and MCP](https://github.com/Tr4shb1t/Pixelled-Studio/blob/v0.2.0/API.md)

### Deutsch

Der Raspberry Pi Pico W steuert Pixelbilder, Laufschrift und Animationen über WLAN und stellt einen lokalen MCP-Server bereit. Installiere MicroPython 1.29.0 separat. **Lade nur die HTML-Datei herunter** und öffne sie lokal. Sie enthält Pixelled 1.2.0 und funktioniert offline.

- [28 MCP-Werkzeuge mit Beispielen](https://github.com/Tr4shb1t/Pixelled-Studio/blob/v0.2.0/MCP.de.md) unterstützen unter anderem Ebenen, Zeichnen, Bildabfragen, Motivspeicher, Wiedergabelisten und tägliche Zeitpläne. Der Client liefert Wetterdaten und Ortszeit. Neue Rechte bleiben beim Update aus.
- Die erste Animation nach dem Start kann Speicher der vorherigen Szene nutzen. Live-Abfragen laufen mit Zeitlimit im Hintergrund. Auf dem Pico W mit 32 × 16 RGB-Pixeln erreichte **Nachtflug** im Test rund 59–60 FPS bei aktivierter Live-Anzeige.
- Heimnetz oder geschützten Hotspot auswählen. Die erzeugten Pico-Dateien vor der ersten Nutzung per USB übertragen.
- Das Ziel von 60 FPS ausprobieren und Bildrate, Viper, Parallel Mix und freien RAM im Studio oder über `panel_status` prüfen. Die tatsächliche Bildrate hängt von Szene und Hardware ab.
- Beim Wechsel von Studio 0.1.2 den neuen Assistenten herunterladen, Board und privaten Ordner sichern. Zuerst Studio über USB aktualisieren und die Basis-Bibliothek behalten. Dann das Bibliotheks-ZIP aus dem neuen privaten Ordner über WLAN testen. Nach der Prüfung innerhalb von 120 Sekunden bestätigen.
- Erzeugte ZIPs privat aufbewahren. HTTP ist unverschlüsselt. Verwende ein vertrauenswürdiges Netz und eine niedrige Helligkeitsgrenze. Es gibt keine automatische Strombegrenzung.

[Update-Anleitung und Änderungen](https://github.com/Tr4shb1t/Pixelled-Studio/blob/v0.2.0/CHANGELOG.de.md) · [HTTP und MCP](https://github.com/Tr4shb1t/Pixelled-Studio/blob/v0.2.0/API.de.md)
