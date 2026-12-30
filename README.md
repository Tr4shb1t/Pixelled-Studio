# Pixelled Studio 0.1.2

[Einrichtungsassistent herunterladen](https://github.com/Tr4shb1t/Pixelled-Studio/releases/download/v0.1.2/Pixelled-Studio-Setup-0.1.2.html) · [English](README.en.md) · [API und MCP](API.md) · [Änderungen](RELEASE.md)

Lokaler Einrichtungsassistent für Raspberry Pi Pico W mit MicroPython 1.29.0 und Pixelled 1.1.0. Die einzelne HTML-Datei enthält die Firmware-Module, das Web-Studio, die Pixelled-Module für RP2040 und die lokale Expertenoberfläche. Die MicroPython-Firmware selbst muss auf dem Board installiert sein.

## Erster Test ohne Pico

1. Die Datei Pixelled-Studio-Setup-0.1.2.html herunterladen und lokal in einem aktuellen Desktop-Browser öffnen. Keine Vorschau in einem Mailprogramm oder Cloud-Speicher verwenden.
2. Für einen Probelauf Neuinstallation wählen. Die Vorgabe verwendet GP0, zwei übereinander angeordnete RGB-Panels mit je 32 × 8 LEDs, spaltenweisen Zickzack und Start unten rechts bzw. oben links. In der Vorschau auf Verdrahtung umschalten.
3. Beispieldaten für WLAN und Studio eintragen. Das ZIP lokal erzeugen und prüfen. Ein Testpaket mit fiktiven Daten anschließend löschen.
4. Über „Einrichtung bearbeiten“ das ursprüngliche ZIP oder Privat/device.json öffnen. Geometrie, WLAN und Zugang lassen sich ändern. Die Schlüssel für Anzeige und Verwaltung bleiben erhalten. Bei einem Passwortwechsel bleibt der separate API-Schlüssel gültig.

Die Einrichtungsseite funktioniert ohne Internet oder laufenden Server und kontaktiert den Pico nie. Sie nutzt Web Crypto, CompressionStream und einen eigenen ZIP-Schreiber ohne zusätzliche Laufzeitabhängigkeiten. Die erzeugten Pakete sind privat. Sie enthalten das WLAN-Passwort und die Geräteschlüssel im Klartext. Keine Pakete, privaten Dateien oder Bildschirmfotos von Zugangsdaten veröffentlichen. Die aktuelle Konfiguration lokal sichern, am besten verschlüsselt.

## Versionen auswählen

Bei der Einrichtung genügt **eine HTML-Datei**. Sie enthält die zueinander passenden Versionen zum Zeitpunkt der Veröffentlichung. Den Assistenten lokal öffnen und direkt fortfahren, wenn du offline bist.

1. **Auf Updates prüfen** fragt auf Wunsch die öffentliche Versionsliste auf GitHub ab. Zugangsdaten werden dabei nicht übertragen. Der Assistent zeigt seine eigene Version getrennt von Studio und der Pixelled-Bibliothek an. Eine neue HTML-Version lässt sich über den angezeigten Link beziehen.
2. Die Auswahl enthält ausschließlich freigegebene Kombinationen für Pico W, die unterstützte MicroPython-Version und die Version des Assistenten. Die neueste passende Kombination steht oben. Im ersten Katalog ist nur eine Kombination enthalten.
3. **Auswahl von GitHub laden** holt beide Pakete und prüft sie auf Vollständigkeit und Übereinstimmung mit den SHA-256-Werten aus dem Katalog. Bei Fehlern bleibt die bisherige Auswahl aktiv. Der Katalog und die Pakete stammen aus derselben Quelle. Die Prüfsummen sind keine unabhängige Signatur.
4. Die Auswahl gilt für die aktuelle Seite. **Offline-Version nutzen** oder ein erneutes Öffnen stellt die eingebetteten Versionen wieder her. Bereits erzeugte ZIPs und das Gerät bleiben unverändert.

Der Assistent lädt keine unveröffentlichten Änderungen aus dem Entwicklungszweig der Bibliothek. Für die Kombination zählt der veröffentlichte Katalog im Studio-Repository. Der öffentliche GitHub-Abruf setzt eine Internetverbindung voraus. Bei einem reinen Pico-Hotspot vor dem WLAN-Wechsel laden.

## Pico-Hotspot ohne Router

Wähle bei „Neuinstallation“ oder „Einrichtung bearbeiten“ im Schritt WLAN die Betriebsart „Pico-Hotspot“. Ein reines Software-Update lässt die Betriebsart unverändert. Im Hotspot-Modus baut der Pico ein eigenes, passwortgeschütztes 2,4-GHz-WLAN auf. Die Verbindung zu einem vorhandenen WLAN bleibt aus. Bei einem Ausfall des Heimnetzes öffnet das Gerät auch keinen automatischen Ersatz-Hotspot.

1. Den vorgeschlagenen Namen und das zufällige Passwort übernehmen oder selbst wählen. Der Name darf bis zu 32 UTF-8-Bytes umfassen. Das Passwort hat 8–63 druckbare ASCII-Zeichen, ohne Leerzeichen am Rand. Die Anmeldung am Studio bleibt davon getrennt.
2. Paket erstellen und wie unten beschrieben auf das Board kopieren. Beim Wechsel die frühere Heimnetz-Konfiguration für eine spätere Rückkehr separat aufbewahren. Im neuen Paket stehen nur die Daten des ausgewählten WLANs. Die alte Einrichtung und bereits entpackte private Dateien bleiben auf dem Rechner.
3. Nach dem Neustart auf dem Rechner Privat/Hotspot.html öffnen. Diese Karte gehört nur in vertrauenswürdige Hände. Den ersten QR-Code am Handy scannen oder den Namen und das Passwort manuell als WLAN eingeben. Bei der Meldung „Kein Internet“ verbunden bleiben. Das Panel stellt keinen Internetzugang bereit.
4. Über den zweiten QR-Code oder [http://192.168.4.1/](http://192.168.4.1/) das Studio öffnen. Wenn der direkte Zugang gesperrt wurde, auf einem verbundenen Rechner im Ordner Privat den Befehl `python3 studio.py 192.168.4.1` verwenden. Der Browser öffnet das lokale Studio am Rechner.
5. Für Strata den Gaming-PC mit dem Hotspot verbinden und die MCP-Adresse auf `http://192.168.4.1/mcp` ändern. Freigaben und Schlüssel bleiben bei unveränderter KI-Konfiguration erhalten. Bei der Rückkehr ins Heimnetz die IP in Strata wieder anpassen.
6. Zum Zurückwechseln „Einrichtung bearbeiten“ wählen, die aktuelle Privat/device.json öffnen, Heimnetz auswählen und die WLAN-Daten neu eingeben. Das erzeugte Paket wieder übertragen. Bei jedem Wechsel das neue ZIP in einen eigenen Ordner entpacken.

Der Pico-W-Treiber in MicroPython 1.29.0 stellt im Access-Point-Modus DHCP und die Standardadresse 192.168.4.1 bereit. Studio wartet in diesem Modus auf die aktive Schnittstelle. Bereits verbundene Geräte sind für den Start nicht erforderlich. Der Funktreiber wird mit WLAN.SEC_WPA_WPA2 konfiguriert. Bei ungültiger Konfiguration wird kein offenes Netz als Ersatz gestartet. Die WLAN-Karte entsteht offline im Assistenten. Ihre QR-Software wird nicht auf den Pico geladen.

## Installation und Update

| Modus | Inhalt für den Pico | Einsatz |
|---|---|---|
| Neuinstallation | main.py, studio/, studio.gz, pixelled/, plsettings.py, pl.level, pl.mcp | Leeres MicroPython-Dateisystem. Erstellt neue Schlüssel. |
| Einrichtung bearbeiten | Studio und plsettings.py, bei geändertem Limit oder geänderten MCP-Freigaben auch die jeweilige Einstellungsdatei | Bestehendes Pixelled 1.1.0. Ein neues Limit setzt die Helligkeit auf höchstens 12 zurück. |
| Update vorbereiten | main.py, studio/ und studio.gz | Bestehendes Board. Konfiguration, Bibliothek, Helligkeit, Autostart und MCP bleiben auf dem Gerät. |

Die Tabelle beschreibt die Voreinstellungen. Bei Bearbeitung und Update kann **Pixelled-Bibliothek im Basis-Slot mitliefern** das Verzeichnis `pixelled/` ergänzen. Das ersetzt beim Kopieren den Basisstand. Bei aktivem Slot A oder B bleibt dessen Bibliothek in Verwendung. Im laufenden Studio zeigt die Fußzeile die aktive Version und den Slot. Die HTML-Datei kann den Stand auf dem Pico nicht ermitteln. Die ausgewählte Version steht später in `Privat/versions.json`.

Bei einem früheren Testpaket mit oder ohne HTTPS im Assistenten die passende ursprüngliche private/board/plsettings.py auswählen. Der alte Teststand hat feste 32 × 16 Pixel und Schlüsselanmeldung. Die gespeicherte pl.level auf dem Pico kann ein anderes Limit enthalten als die ursprüngliche Einrichtung. Das Update übernimmt den laufenden Wert. Für ein Benutzerpasswort „Einrichtung bearbeiten“ wählen, „Mit eigenem Passwort“ einstellen und bei vorhandener Strata-Verbindung die KI-Einrichtung unberührt lassen.

Die Einrichtung liest keine Live-Daten aus. Ausschließlich Einrichtungsdateien des richtigen Geräts verwenden. Nach einer Erstinstallation oder Konfigurationsänderung das neue Privat/device.json aufbewahren. Bei einem reinen Update wird die Webseite mit den importierten Parametern erstellt. Eine veraltete Konfiguration kann deshalb zu einem falschen Layout oder einer fehlschlagenden Anmeldung führen.

1. Alle bisherigen Dateien des Pico und den bisherigen privaten Ordner sichern. Vor einem Formatwechsel den gespeicherten Autostart mit dem bisherigen Studio löschen, sofern er zur neuen Größe nicht passt.
2. Bevor du USB anschließt, die Stromversorgung prüfen. Bei direkt am Pico angeschlossenen externen 5 V die Versorgung abschalten und die direkte externe Einspeisung vor USB trennen. Die LED-Panels nie aus dem USB-Anschluss des Pico versorgen. Hinweise zur Entkopplung im [Pico-W-Datenblatt](https://datasheets.raspberrypi.com/picow/pico-w-datasheet.pdf) unter „Powering Pico W“.
3. ZIP entpacken und START.txt lesen. In Thonny das Programm anhalten. Nur den Inhalt von Pico/ ins Hauptverzeichnis des Boards übertragen, einschließlich der Unterordner. Die main.py zuletzt kopieren. Für diesen Wechsel ist eine Dateiübertragung in Thonny vorgesehen. Der Bibliotheks-Updater akzeptiert nur Pixelled-Bibliotheken.
4. Pico neu starten. Im Heimnetz die IP im Router oder in Thonny ablesen. Beim Pico-Hotspot die Zugangskarte verwenden. Die optionale IP-Laufschrift entfällt u. a. bei ausgeschalteter Anzeige, beim Python-Autostart und im Bibliotheks-Testlauf.
5. Die Adresse mit http:// im Browser aufrufen. Das frühere HTTPS-Modul und pl.web werden von der neuen Software ignoriert. Alte Dateien können für die Rückkehr zum vorherigen Stand auf dem Pico bleiben. Für eine Rückkehr die Sicherung einschließlich der alten studio.gz und main.py wiederherstellen.
6. Zuerst Status und ein kleines Motiv bei niedriger Helligkeit testen. Danach im Python-Tab das Beispiel im LED-Modus senden. Freien Speicher, Reaktionszeit und korrekte Panelreihenfolge am Gerät prüfen.

## Kurzer Gerätetest und USB-Wartung

Nach dem Update im **neu erzeugten** Ordner `Privat` bei verbundenem Hotspot `python3 test_pico.py 192.168.4.1` ausführen. Im Heimnetz die Adresse des Geräts einsetzen. Unter Windows funktioniert auch `py test_pico.py PICO-IP`. Das Skript prüft den signierten Expertenstatus, die Versionen und die ausgelieferte Weboberfläche. Bei aktivem MCP prüft es die Werkzeugliste und ruft bei Freigabe `panel_status` auf. Dafür wird die aktuelle lokale `mcp-*.key` benötigt. Das Skript ändert keine Anzeige oder Einstellung.

Anschließend direkt am Handy anmelden und ein kleines Motiv senden. Die Fußzeile zeigt die Zeit für die lokale Passwortberechnung und für die erste Statusantwort. Im Heimnetz erscheint die Signalstärke in dBm, im Hotspot die Anzahl verbundener Geräte. Die Werte werden bei einer Statusabfrage höchstens alle drei Sekunden neu ermittelt.

**USB-Wartung** im lokalen Expertenmodus reserviert den nächsten Start einmalig für Thonny. Bis dahin läuft das Panel weiter. Mit „USB-Wartung absagen“ lässt sich die Vormerkung entfernen. Die Hinweise zur Stromversorgung oben beachten. Beim nächsten Start meldet sich der Pico ohne Studio, auch wenn kein USB-Kabel angeschlossen ist. Ein weiterer Neustart startet das Studio wie gewohnt. Während eines Bibliothekstests steht die Funktion nicht zur Verfügung.

## Zugriffe

- Das Web-Studio bietet einen gemeinsamen Benutzerzugang mit eigenem Passwort oder Anzeigeschlüssel. Die Anmeldung lässt sich auch sperren. Keine persönlichen Konten. Im Passwortmodus bleibt display.key zusätzlich für API-Zugriffe gültig. Ein unabhängiges Passwort mit mindestens acht Zeichen wählen.
- **Angemeldet bleiben** ist im Passwortmodus optional. Der Browser speichert ein zufälliges Sitzungstoken im lokalen Speicher. Der Pico akzeptiert maximal vier Sitzungen im RAM. Nach zwölf Stunden, einem Pico-Neustart oder erfolgreichem Abmelden verfällt das Token. Bei fehlender Verbindung kann das Abmelden lediglich die lokale Kopie löschen. Die Browser können einen abgelaufenen Eintrag bis zum nächsten Seitenaufruf behalten.
- Der Assistent erzeugt getrennte zufällige 32-Byte-Schlüssel für Anzeige, Verwaltung und bei Aktivierung für MCP. Das Passwort für das Web-Studio steht nicht im Paket. Browser und Assistent leiten das Anmeldetoken mit PBKDF2-HMAC-SHA256 und 600.000 Iterationen ab. Der Salt steht in der Oberfläche. Auf dem Pico liegt der SHA-256-Prüfwert des Tokens. Das WLAN-Passwort und die für die Geräteverwaltung erforderlichen Geheimnisse stehen in plsettings.py.
- HTTP ist unverschlüsselt. Wer den Verkehr mitlesen kann, kann übertragene Anmeldetoken wiederverwenden. Aktive Angreifer können die Weboberfläche verändern. Nur im vertrauenswürdigen Heimnetz einsetzen. Keine Portfreigabe. Niemals den Admin-Schlüssel in die Weboberfläche eintragen.
- Im LED-Modus wandelt der Browser eine kleine Python-ähnliche Zeichensprache in Daten um. Der Pico prüft diese Daten vor der Ausführung erneut. Unterstützt sind frame, m.width, m.height, Integer-Variablen, Grundrechenarten mit //, %, abs, set_pixel, set_pixel_line, set_pixel_circle, rect und set_text. Ein Befehl pro Zeile, maximal 32 Befehle, davon 6 Formen, Bilddauer 50–2000 ms. Der Benutzer kann LED-Inhalte als Autostart speichern. Der Modus führt keinen Python-Quelltext aus.
- Im entpackten Ordner Privat mit Python 3.10 oder höher „python3 studio.py PICO-IP“ starten, unter Windows auch „py studio.py PICO-IP“. Die IP-Adresse als Argument einsetzen. Das Studio lauscht auf http://127.0.0.1:8765/ und signiert Verwaltungsbefehle mit dem Admin-Schlüssel. Freier Python-Code hat vollen Zugriff auf das Gerät. Nur vertrauenswürdige Programme und Bibliotheken laden. Server mit Strg+C beenden.
- Die Rechte beruhen auf den Schlüsseln. Auch ein anderer Client mit den benötigten Schlüsseln kann signierte Befehle senden. Der Pico kann den Computer nicht anhand einer bestimmten App erkennen.
- RGBW nutzt im normalen Studio die drei Farbkanäle und setzt Weiß auf null. Die Helligkeitsgrenze ist ein manueller Rohwert von 1–255. Die tatsächliche Helligkeit kann auf 0 stehen. Es gibt keine automatische Strombegrenzung.

## Strata direkt verbinden

Bei einer Neuinstallation MCP optional aktivieren, zunächst nur Status freigeben. „Alle aktivieren“ markiert alle neun Werkzeuge. Vor dem Speichern können einzelne wieder abgewählt werden. Wenn die IP unbekannt ist, nach dem ersten Start PICO-IP in Privat/strata.json ersetzen. Den Eintrag lokal in die vorhandene MCP-Konfiguration von Strata übernehmen und in einem neuen Chat den Status abrufen. Der Zugriff geht direkt zum Pico. Der Expertenserver darf beendet sein.

Bei einem Update aus dem älteren Teststand mit gleicher IP bleibt die bestehende Strata-Konfiguration gültig. Die zugehörigen alten private/mcp-*.key für die lokale Verwaltung in den neuen Ordner Privat kopieren. plsettings.py enthält diese Schlüssel nicht. Ohne vorhandenen lokalen Schlüssel kann im Expertenmodus ein neuer erzeugt werden. Dann auch Strata aktualisieren.

Privat/device.json ist die Momentaufnahme des Assistenten. Spätere Änderungen im Expertenmodus aktualisieren diese Datei nicht. Aktuelle Schlüssel separat aufbewahren. Bei unveränderten MCP-Einstellungen lässt der Assistent die vorhandene pl.mcp auf dem Board liegen. Wenn sich der Schlüssel seit der letzten Einrichtung geändert hat, Freigaben im lokalen Studio pflegen, um keinen alten Schlüssel zu reaktivieren.

## Quellen und Tests

Die Browser-Anmeldung läuft in einem Web Worker. Der Worker nutzt Web Crypto, wenn verfügbar, sonst das eingebettete WebAssembly-Modul mit Mbed TLS 3.6.6 oder als Rückfall die JavaScript-Version von @noble/hashes. Das mitgelieferte Modul lässt sich optional mit Zig 0.13.0 und den Quellen von Mbed TLS 3.6.6 neu bauen. Dazu im Projektverzeichnis `sh vendor/build-wasm.sh /pfad/zu/mbedtls` ausführen. Die Lizenztexte für die eingebetteten Komponenten liegen in `vendor/` und im Installationspaket. Für Pixelled gilt der enthaltene MIT-Lizenztext.

Das Studio ist ein eigenständiges Projekt. Zum Neubauen genügt eine externe Kopie des [Pixelled-Repositorys](https://github.com/Tr4shb1t/Pixelled) in Version 1.1.0 mit pixelled/ und pico_w_mpy/pixelled/, Python 3.10+ und mpy-cross 1.29.0. Die enthaltene vendor/password.js ist der gebündelte Browser-Code von @noble/hashes 1.8.0. Der QR-Code-Generator qrcode-generator 1.4.4 ist in vendor/qr.js gebündelt. Die MIT-Lizenztexte liegen im gleichen Verzeichnis. Bei Bedarf beide Browser-Module im Ordner vendor neu erzeugen.

```sh
npm ci
npx esbuild entry.js --bundle --minify --outfile=password.js
npx esbuild node_modules/qrcode-generator/qrcode.js --bundle --minify --global-name=makeQR --outfile=qr.js
```

```sh
python3 build.py --pixelled ../Pixelled --mpy-cross mpy-cross
PYTHONPATH=../Pixelled:. python3 -m unittest discover -s tests
node tests/theme.cjs
python3 tests/browser_setup.py Pixelled-Studio-Setup-0.1.2.html
python3 tests/browser_versions.py Pixelled-Studio-Setup-0.1.2.html
```

build.py erzeugt außerdem web/studio.html und pico/studio.gz als neutrale Testressourcen. Zum Installieren immer das erzeugte persönliche Paket verwenden. Die Browserprüfung in tests/browser_setup.py braucht Playwright mit Chromium und läuft in einem temporären Verzeichnis. Sie verwendet erfundene Daten.

Die Tests mit der Unix-Version von MicroPython verwenden einen Speicherpuffer als Matrix. WLAN, RP2040-Ausgabetreiber, echte Stromaufnahme und die verfügbare RAM-Reserve lassen sich damit nicht bestätigen.

Für den zusätzlichen Test mit simuliertem WLAN die Umgebungsvariablen `PL_MICROPYTHON` und `PL_PIXELLED` mit absoluten Pfaden zur Unix-Binärdatei und zum Pixelled-Quellordner setzen und `tests/browser_setup.py` erneut ausführen. Die eingebetteten Studio-Module laufen mit einem Heap von 165 KiB, der Speicherbildschirm nutzt die Python-Quellen der Bibliothek. Die Versionsprüfung verwendet lokale GitHub-Testantworten.

Für einen neuen Katalogeintrag zuerst die Versionsangaben in `versions.json` und im jeweiligen Quellcode anpassen, dann `build.py` mit den obigen Parametern und zusätzlich `--catalog` aufrufen. Erst nach Software- und Gerätetest die neue `updates/stable.json` zusammen mit den über ihren Hash benannten Paketen veröffentlichen. Bereits veröffentlichte Pakete bleiben unverändert. Neue Dateiformate oder Modulnamen erfordern auch eine angepasste Mindestversion des Assistenten.

Weitere Einzelheiten in [API.md](API.md). Dieses Projekt wurde mit KI-Unterstützung entwickelt.
