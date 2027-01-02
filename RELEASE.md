## Pixelled Studio 0.2.1

[**Download setup · Einrichtungsassistent**](https://github.com/Tr4shb1t/Pixelled-Studio/releases/download/v0.2.1/Pixelled-Studio-Setup-0.2.1.html) · [English guide](https://github.com/Tr4shb1t/Pixelled-Studio/blob/v0.2.1/README.md) · [Deutsche Anleitung](https://github.com/Tr4shb1t/Pixelled-Studio/blob/v0.2.1/README.de.md)

### English

Download **Pixelled-Studio-Setup-0.2.1.html** and open it locally. The offline wizard includes Pixelled 1.2.0 for the Raspberry Pi Pico W. Install MicroPython 1.29.0 separately. The wizard and Studio interface are in German.

- Inspect recent requests, Wi-Fi events, transfer times and free memory in **Diagnose**. Export JSON before restarting. Expert mode can restart the Pico and reconnect automatically.
- The new `panel_diagnostics` tool has its own permission, bringing the total to 29. MCP accepts up to 6,144 bytes of JSON including metadata. The Studio API limit remains 4,096 bytes.
- RGB output with Pixelled 1.2.0 uses gamma 1.8 and 110% saturation by default. Snapshots and stored images retain their original colors.
- In station mode the Pico requests `PM_NONE` to reduce Wi-Fi latency. This may increase power use. Hotspot settings stay unchanged.

**Updating from 0.2.0 or RC5.** Back up the board and private files. Choose **Update vorbereiten** and import your current `Privat/device.json` or personal ZIP. Keep the existing library. Follow `START.txt` and copy the contents of `Pico/` over USB, with `main.py` last. Restart and use the new `Privat` folder on your computer. Keep the generated ZIP private. Use Studio only on a trusted network because HTTP is unencrypted.

**Hardware test and known limitation.** On a Pico W with a 32 × 16 RGB display, RC5 passed a separate 120-snapshot check. In a three-hour Wi-Fi test, 175 of 180 rounds completed without a timeout. All 72 animation commands succeeded. Two snapshot requests, one weather request and two status reads timed out at the client. Both follow-up snapshots matched pixel for pixel. Each next scheduled round succeeded. The Pico reported no link loss and the test detected no restart. The cause remains open. A completed local write cannot confirm delivery to the client. [Reproduce the checks](https://github.com/Tr4shb1t/Pixelled-Studio/blob/v0.2.1/docs/diagnostics-test.md#english).

### Deutsch

Lade **Pixelled-Studio-Setup-0.2.1.html** herunter und öffne die Datei lokal. Der Offline-Assistent enthält Pixelled 1.2.0 für den Raspberry Pi Pico W. Installiere MicroPython 1.29.0 separat.

- Unter **Diagnose** findest du die letzten Anfragen, WLAN-Ereignisse, Übertragungszeiten und den freien Speicher. Speichere die Daten vor einem Neustart als JSON. Im Expertenmodus kannst du den Pico neu starten. Studio stellt die Verbindung automatisch wieder her.
- Für `panel_diagnostics` gibt es eine eigene Freigabe. Damit stehen 29 MCP-Werkzeuge zur Verfügung. MCP akzeptiert bis zu 6.144 Byte JSON einschließlich Metadaten. Für die Studio-API gelten weiterhin 4.096 Byte.
- Die RGB-Ausgabe mit Pixelled 1.2.0 verwendet standardmäßig Gamma 1,8 und 110 % Sättigung. Snapshots und gespeicherte Bilder behalten ihre Originalfarben.
- Als WLAN-Client fordert der Pico für kürzere Antwortzeiten `PM_NONE` an. Das kann den Stromverbrauch erhöhen. Die Hotspot-Einstellungen bleiben unverändert.

**Update von 0.2.0 oder RC5.** Sichere Board und private Dateien. Wähle **Update vorbereiten** und importiere deine aktuelle `Privat/device.json` oder dein persönliches ZIP. Lass die vorhandene Bibliothek installiert. Übertrage nach `START.txt` den Inhalt von `Pico/` über USB, zuletzt `main.py`. Starte den Pico neu und verwende am Rechner den neuen Ordner `Privat`. Bewahre das erzeugte ZIP privat auf. Nutze Studio nur im vertrauten Netzwerk, da HTTP unverschlüsselt ist.

**Hardwaretest und bekannte Einschränkung.** Auf einem Pico W mit 32 × 16 Pixeln im RGB-Modus bestand RC5 einen separaten Test mit 120 Bildabfragen. Im dreistündigen WLAN-Test liefen 175 von 180 Runden ohne Zeitüberschreitung durch. Alle 72 Animationsbefehle waren erfolgreich. Bei zwei Bildabfragen, einem Wetterbefehl und zwei Statusabfragen lief das Zeitlimit am Rechner ab. Beide Kontrollbilder stimmten pixelgenau. Die jeweils nächste geplante Runde gelang. Der Pico meldete keinen WLAN-Abbruch und der Test erkannte keinen Neustart. Die Ursache bleibt offen. Der Abschluss eines lokalen Schreibvorgangs bestätigt den Empfang beim Client nicht. [Tests wiederholen](https://github.com/Tr4shb1t/Pixelled-Studio/blob/v0.2.1/docs/diagnostics-test.md#deutsch).
