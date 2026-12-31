# Änderungen

[English](CHANGELOG.md) · **Deutsch** · [Startseite](README.de.md)

## 0.1.2

Erste öffentliche Studio-Version für Raspberry Pi Pico W, MicroPython 1.29.0 und Pixelled 1.1.0.

- Eine offline nutzbare HTML-Datei enthält Editor, Grafikbibliothek, Gerätemodule und Expertenwerkzeuge. Zur Wahl stehen Heimnetz und passwortgeschützter Hotspot mit QR-Codes.
- Pixelbilder zeichnen, Laufschrift senden, Bildfolgen und Effekte abspielen oder LED-Programme schreiben. Die aktive Szene lässt sich als Startbild speichern. Der Editor unterstützt Tab, Blockeinrückung und Rückgängig.
- Passwort, Anzeigeschlüssel oder gesperrten Direktzugriff wählen. Einen Start für USB-Wartung reservieren. Der Expertenmodus verwaltet freies Python, Bibliothekstests und MCP-Freigaben.
- Bis zu neun Werkzeuge einzeln freigeben. Die Warteschlange nimmt gleichzeitige Anfragen an, etwa wenn ein Client den Ereignisstrom prüft und die Werkzeugliste abruft. Die Verarbeitung erfolgt nacheinander.
- Studio-Version beim Start, WLAN-Status und getrennte Zeitmessung für Anmeldung und Statusabruf. Auf Mobilgeräten kann die Passwortberechnung mehrere Sekunden dauern.

### Wechsel von 0.1.1-test.1

Board und private Dateien sichern. Unter **Update vorbereiten** das ursprüngliche ZIP oder die passende Konfiguration einlesen. Bei älteren Installationen gegebenenfalls die ursprüngliche `private/board/plsettings.py` verwenden. Wenn Pixelled 1.1.0 bereits installiert ist, die optionale Basisbibliothek abgewählt lassen. Über USB zuerst `studio/`, dann `studio.gz` und zuletzt `main.py` übertragen. Passende MCP-Schlüssel lokal aufbewahren. Eine ältere HTTPS-Testversion wechselt auf HTTP. Nur im vertrauenswürdigen Netz betreiben.
