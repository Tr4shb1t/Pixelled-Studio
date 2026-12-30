## Pixelled Studio 0.1.2

[**Einrichtungsassistent herunterladen**](https://github.com/Tr4shb1t/Pixelled-Studio/releases/download/v0.1.2/Pixelled-Studio-Setup-0.1.2.html) · [Anleitung](https://github.com/Tr4shb1t/Pixelled-Studio/blob/v0.1.2/README.md) · [API und MCP](https://github.com/Tr4shb1t/Pixelled-Studio/blob/v0.1.2/API.md)

Zum Einrichten genügt die HTML-Datei. Sie enthält Studio 0.1.2 und Pixelled 1.1.0 für den Raspberry Pi Pico W. Auf dem Board wird MicroPython 1.29.0 benötigt.

- Das Setup erstellt offline ein persönliches ZIP für Heimnetz oder Pico-Hotspot. Auf Wunsch prüft es auf GitHub, welche Versionen von Studio und Pixelled zusammenpassen.
- Direkt im Browser lassen sich Pixelbilder, Laufschriften, Animationen und Programme im LED-Modus erstellen. Für freies Python gibt es den lokalen Expertenmodus.
- Studio- und Hotspot-Passwörter akzeptieren jeweils mindestens acht Zeichen. Die automatische Hotspot-Vorgabe bleibt bei 16 Zeichen.
- Der Browser berechnet den Anmeldewert im Hintergrund. Die Fußzeile zeigt die Zeiten für Passwort und Status getrennt an. „Angemeldet bleiben“ gilt höchstens zwölf Stunden und bis zum nächsten Pico-Neustart.
- Die Oberfläche zeigt im Heimnetz die Signalstärke und im Hotspot die Zahl der verbundenen Geräte, sofern der Treiber diese Angaben liefert.
- „Alle aktivieren“ wählt alle neun MCP-Werkzeuge aus. Einzelne Freigaben lassen sich vor dem Speichern wieder entfernen.
- Im Expertenmodus kann der nächste Start für USB-Wartung in Thonny reserviert werden.

**Update von 0.1.1-test.1**

Vorher das Board und den privaten Ordner sichern. „Update vorbereiten“ mit der letzten passenden Einrichtung öffnen. Bei Pixelled 1.1.0 die Bibliothek abgewählt lassen. Aus dem erzeugten Ordner `Pico` die Dateien unter `studio/`, dann `studio.gz` und zuletzt `main.py` übertragen. Die bestehenden Zugangsdaten, das Startbild und die MCP-Freigaben bleiben erhalten.

Das persönliche ZIP enthält Zugangsdaten. Bewahre es privat auf. Das Studio kommuniziert über HTTP im vertrauten lokalen Netz. Die Helligkeitsgrenze ist manuell. Eine automatische Strombegrenzung ist noch nicht enthalten.
