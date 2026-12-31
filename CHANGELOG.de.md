# Änderungen

[English](CHANGELOG.md) · **Deutsch** · [Startseite](README.de.md)

## 0.2.0

- Der Assistent liefert Pixelled 1.2.0 mit dem Modul `_native.mpy`. Bei einem Update liegt das separate Bibliotheks-ZIP im Ordner `Privat`.
- Studio startet weiterhin mit 1.1.0. Mit 1.2.0 nutzt es Parallel Mix bei DMA. Die Bildsteuerung unterstützt bis zu 60 FPS und verwirft nach langen Pausen überfällige Zeitvorgaben.
- Kurze Bildfolgen und Effektmotive werden für die beschleunigte Bitmap-Ausgabe vorbereitet. Der Zwischenspeicher für Bildfolgen ist auf 12 KiB begrenzt.
- Beim ersten Senden nach dem Start konnte die Bildfolge trotz ausreichendem RAM langsam laufen. Falls der Bildspeicher beim Laden fehlt, prüft Studio den verfügbaren RAM nach Freigabe der alten Anzeige erneut.
- Schnee und Sternschnuppe verwenden pro Bild eine einzige RGB-Bitmap. Studio berechnet die Startpositionen, Farbstufen und die Bahn der Sternschnuppe beim Start des Effekts.
- Der Herzschlag mit mehrfarbigem Einzelbild verwendet vorberechnete Helligkeitsstufen und einen wiederverwendbaren RGB-Puffer. Die Rundung der Farbwerte bleibt gleich. Fehlt zusammenhängender Speicher für ein Bild, zeichnet Studio das Motiv zeilenweise.
- Studio, API und MCP zeigen Bildrate, freien RAM, Viper und Parallel Mix. Die Freigaben der neun MCP-Werkzeuge bleiben bestehen.
- Live-Abfragen laufen im Hintergrund und enden nach spätestens 3,5 Sekunden. Im Expertenmodus nimmt der lokale Server weitere Browser-Verbindungen an und sendet Befehle nacheinander an den Pico.
- Der lokale Studio-Server sendet HTTP-Kopf und Inhalt gemeinsam. Nur bei MCP wartet er nach dem Verbindungsaufbau 40 ms, um die Antwortzeit am Pico-W-Hotspot zu verkürzen. Externe MCP-Clients bestimmen ihren Sendezeitpunkt selbst.
- [19 weitere MCP-Werkzeuge](MCP.de.md) für Zeichenbefehle, Ebenen, lokale Uhr, mitgelieferte Wetterdaten, RGB-Speicherplätze und zeitgesteuerte Wiedergabe. Neue Rechte bleiben beim Update aus.

- Uhr und Laufschrift nutzen vorbereitete Pixelmasken. Wiedergabelisten und Zeitpläne berücksichtigen die Zeit für den Bildaufbau.
- Der Assistent benennt ZIPs für Installation, Änderung und Update einheitlich.

### Wechsel von 0.1.2

Verwende den [Assistenten für 0.2.0](README.de.md#updates). Sichere den Pico und den aktuellen privaten Ordner. Aktualisiere Studio per USB. Für die Bibliothek kannst du anschließend den WLAN-Test im Expertenmodus starten. Prüfe nach dem Wechsel das Startbild und die Freigaben unter **MCP**.

## 0.1.2

Erste öffentliche Studio-Version für Raspberry Pi Pico W, MicroPython 1.29.0 und Pixelled 1.1.0.

- Eine offline nutzbare HTML-Datei enthält Editor, Grafikbibliothek, Gerätemodule und Expertenwerkzeuge. Zur Wahl stehen Heimnetz und passwortgeschützter Hotspot mit QR-Codes.
- Pixelbilder zeichnen, Laufschrift senden, Bildfolgen und Effekte abspielen oder LED-Programme schreiben. Die aktive Szene lässt sich als Startbild speichern. Der Editor unterstützt Tab, Blockeinrückung und Rückgängig.
- Passwort, Anzeigeschlüssel oder gesperrten Direktzugriff wählen. Einen Start für USB-Wartung reservieren. Der Expertenmodus verwaltet freies Python, Bibliothekstests und MCP-Freigaben.
- Bis zu neun Werkzeuge einzeln freigeben. Die Warteschlange nimmt gleichzeitige Anfragen an, etwa wenn ein Client den Ereignisstrom prüft und die Werkzeugliste abruft. Die Verarbeitung erfolgt nacheinander.
- Studio-Version beim Start, WLAN-Status und getrennte Zeitmessung für Anmeldung und Statusabruf. Auf Mobilgeräten kann die Passwortberechnung mehrere Sekunden dauern.

### Wechsel von 0.1.1-test.1

Board und private Dateien sichern. Unter **Update vorbereiten** das ursprüngliche ZIP oder die passende Konfiguration einlesen. Bei älteren Installationen gegebenenfalls die ursprüngliche `private/board/plsettings.py` verwenden. Wenn Pixelled 1.1.0 bereits installiert ist, die optionale Basisbibliothek abgewählt lassen. Über USB zuerst `studio/`, dann `studio.gz` und zuletzt `main.py` übertragen. Passende MCP-Schlüssel lokal aufbewahren. Eine ältere HTTPS-Testversion wechselt auf HTTP. Nur im vertrauenswürdigen Netz betreiben.
