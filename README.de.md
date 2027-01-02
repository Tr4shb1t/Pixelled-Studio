# Pixelled Studio 0.2.1

[English](README.md) · **Deutsch**

[**Einrichtungsassistent herunterladen**](https://github.com/Tr4shb1t/Pixelled-Studio/releases/download/v0.2.1/Pixelled-Studio-Setup-0.2.1.html) · [API und MCP](API.de.md) · [Änderungen](CHANGELOG.de.md) · [MIT-Lizenz](LICENSE) · [Tr4shb1t auf GitHub](https://github.com/Tr4shb1t)

**Zeichne Pixelbilder, sende Laufschrift und programmiere Animationen über WLAN.** Der Raspberry Pi Pico W stellt den Editor bereit und steuert die LEDs. Sobald eine Szene läuft, kannst du den Browser schließen. Speichere sie als Startbild, wenn sie nach dem Einschalten wieder erscheinen soll.

![Offline-Vorschau von Pixelled Studio mit Sonnenuntergang auf einer 32 × 16-Matrix](docs/studio.png)

[Schnellstart](#schnellstart) · [Hotspot](#pico-hotspot) · [Erste Animation](#erste-animation) · [Expertenmodus](#expertenmodus) · [KI-Zugriff](#ki-zugriff) · [Updates](#updates) · [Fehlersuche](#fehlersuche)

## Neu in 0.2.1

- **Diagnose** zeigt die letzten Anfragen, WLAN-Ereignisse und den Anzeigemodus beim niedrigsten freien RAM. Vor einem Neustart **Aktualisieren** und **JSON speichern** wählen. Live-Status ruft keine zusätzlichen Diagnoseberichte ab.
- **Pico neu starten** im Expertenmodus behält den Bibliotheks-Slot bei. Studio verbindet sich bei gleicher IP automatisch wieder.
- **RGB-Farbprofil** mit Pixelled 1.2.0 verwendet Gamma 1,8 und 110 % Sättigung. Vorschau, gespeicherte Motive und Snapshots behalten die Originalwerte. Für lineare Ausgabe in `plsettings.py` auf dem Pico `COLOR_PROFILE = False` ergänzen und neu starten. RGBW und Pixelled 1.1.0 bleiben linear.
- **WLAN** im Clientmodus verwendet `PM_NONE` für kürzere Reaktionszeiten. Das kann den Stromverbrauch erhöhen. Die Hotspot-Einstellungen bleiben unverändert.

[Hinweise zum Dauertest](RELEASE.md) · [Diagnose und Tests auf dem Mac](docs/diagnostics-test.md#deutsch)

## Schnellstart

Für die Einrichtung genügt **Pixelled-Studio-Setup-0.2.1.html** aus dem Release. Die Datei enthält Editor, Pico-Module, [Pixelled 1.2.0](https://github.com/Tr4shb1t/Pixelled/releases/tag/v1.2.0) und lokale Python-Werkzeuge. Sie funktioniert offline. Installiere [MicroPython 1.29.0 für den Pico W](https://micropython.org/download/RPI_PICO_W/) separat.

| Komponente | Unterstützte Konfiguration |
|---|---|
| Controller | Raspberry Pi Pico W mit RP2040 |
| Matrix | Bis zu 512 adressierbare LEDs und 8–64 Pixel je Achse. Bei RGBW nutzt der normale Editor RGB und setzt Weiß auf null. |
| Voreinstellung | GP0, zwei RGB-Panels mit je 32 × 8 LEDs übereinander. Spaltenweiser Zickzack. Die erste LED liegt beim oberen Panel unten rechts und beim unteren oben links. |
| Netzwerk | 2,4-GHz-WLAN oder eigener Pico-Hotspot |
| Computer | Aktueller Desktop-Browser und [Thonny](https://thonny.org/) für die Installation. Python ab 3.10 für Diagnose und Expertenmodus. |

**Stromversorgung und Zugriff.** Versorge die Panels separat und verbinde die Masseleitungen. Trenne vor USB eine direkte externe 5-V-Einspeisung am Pico, sofern die Versorgungen nicht entkoppelt sind. Beachte den Abschnitt zur Stromversorgung im [Pico-W-Datenblatt](https://datasheets.raspberrypi.com/picow/pico-w-datasheet.pdf). Starte mit geringer Helligkeit. Das manuelle Limit misst und regelt den Stromverbrauch nicht. HTTP überträgt auch Zugangstoken unverschlüsselt. Verwende ein vertrauenswürdiges Netz ohne Portfreigabe ins Internet.

1. Sichere das Board und deinen bisherigen privaten Ordner. Öffne die HTML-Datei lokal und wähle für ein leeres MicroPython-Board **Neuinstallation**. Für ein bestehendes Studio siehe [Updates](#updates).
2. Prüfe Abmessungen, Datenpin und Startpunkte. **Verdrahtung** zeigt den Verlauf aus der Vorderansicht. Wähle eine niedrige Helligkeitsgrenze.
3. Wähle **Heimnetz** oder **Pico-Hotspot** und lege unter **Zugriff** ein eigenes Studio-Passwort mit mindestens acht Zeichen fest. MCP kannst du später aktivieren.
4. Klicke auf **ZIP erstellen** und entpacke das Archiv lokal in einen eigenen Geräteordner. Das ZIP enthält WLAN-Passwort und Schlüssel im Klartext. **Bewahre das ZIP und den gesamten Ordner Privat vertraulich auf.**
5. Wähle in Thonny den Pico-Interpreter und halte die Anwendung an. Kopiere nur den **Inhalt** von `Pico/` ins Hauptverzeichnis des Boards. Übertrage zuerst die Unterordner, dann die übrigen Dateien und zuletzt `main.py`. Der Ordner `Privat/` bleibt auf dem Rechner.
6. Starte den Pico neu. Öffne im Heimnetz die HTTP-Adresse vom Display, aus Thonny oder aus der DHCP-Liste deines Routers. Melde dich an und sende unter **Pixelbild** den **Sonnenuntergang** bei niedriger Helligkeit. Prüfe die Ausrichtung beider Panels.

<details>
<summary>Vorschau der Panelkonfiguration</summary>

![Panelgröße und Startpunkte im Assistenten](docs/setup.png)

</details>

## Pico-Hotspot

Verbinde dich mit dem eingerichteten WLAN. Bleibe bei der Meldung „Kein Internet“ verbunden und öffne [http://192.168.4.1/](http://192.168.4.1/). Die private Datei `Privat/Hotspot.html` enthält QR-Codes für beide Schritte. Verwende für WLAN und Studio verschiedene Passwörter. Der Assistent schlägt für den Hotspot 16 Zeichen vor und erlaubt 8–63 druckbare ASCII-Zeichen ohne Leerzeichen am Rand.

Über **Einrichtung bearbeiten** wechselst du zwischen Hotspot und Heimnetz. Sichere vorher die bisherige Konfiguration separat. Beide Betriebsarten schließen sich aus. Wenn das Heimnetz ausfällt, öffnet der Pico keinen Ersatz-Hotspot. Ein Cloud-Modell benötigt einen eigenen Internetzugang.

## Erste Animation

Öffne **Python** auf der Pico-Webseite, füge dieses Beispiel ein und klicke auf **LED-Programm senden**. Ein Punkt wandert alle 80 Millisekunden ein Pixel weiter durch die mittlere Zeile.

```python
def draw(m, frame, state):
    x = frame % m.width
    m.set_pixel(x, m.height // 2, (255, 80, 20))
    return 80
```

Der Browser übersetzt die eingeschränkte LED-Sprache in Zeichenbefehle. Der Pico prüft sie vor der Ausgabe erneut. Verwende ganzzahlige Ausdrücke, `abs`, `frame`, die Abmessungen und die Zeichenbefehle aus der Editorhilfe. Pro Bild sind 32 Anweisungen, davon sechs Formen, und 16–2000 ms Bilddauer möglich. Vollständiges MicroPython läuft im Expertenmodus.

Mit **Aktive Anzeige als Startbild** speicherst du das Motiv. **Panel aus** schaltet die LEDs ab. WLAN bleibt aktiv. Sende ein neues Motiv, um die LEDs wieder einzuschalten.

Für einen schnellen Funktionstest kannst du unter **Animation → Einzelbilder** die Vorlage **Nachtflug** wählen. Klicke auf **60 FPS** und **An Panel senden**. Einzelheiten zur [Bildrate](#bildrate-prüfen).

## Expertenmodus

Öffne ein Terminal im erzeugten Ordner `Privat/`. Ersetze die Hotspot-IP im Heimnetz durch die IP deines Pico. Unter Windows kannst du `py` anstelle von `python3` verwenden.

```sh
python3 test_pico.py 192.168.4.1
python3 studio.py 192.168.4.1
```

Der erste Befehl prüft Versionen, Webdateien und freigegebene MCP-Werkzeuge, ohne die Anzeige zu verändern. Der zweite öffnet den [lokalen Expertenmodus](http://127.0.0.1:8765/). Mit Strg+C beendest du ihn. Python-Code hat hier vollen Gerätezugriff. Verwende nur vertrauenswürdige Programme und gib `admin.key` niemals auf einer Webseite ein.

Der direkte Gerätezugang unterstützt ein gemeinsames Passwort, einen Anzeigeschlüssel oder eine Sperre. Im Passwortmodus bleibt `display.key` für die API gültig. **Angemeldet bleiben** gilt höchstens zwölf Stunden und endet spätestens bei Neustart oder erfolgreicher Abmeldung. Der Pico verwaltet bis zu vier Sitzungen. Auf Smartphones kann die Anmeldung länger dauern. Die Fußzeile zeigt die Zeiten für Passwortberechnung und Statusabfrage getrennt an.

## KI-Zugriff

Aktiviere MCP im Assistenten oder im lokalen Expertenmodus. Beginne mit **Status lesen** im Assistenten oder **Status abfragen** im Expertenmodus. **Alle aktivieren** markiert alle [29 Werkzeuge](MCP.de.md). Speichere nur die gewünschten Freigaben. Der Client verbindet sich direkt mit dem Pico. Der Expertenserver darf beendet sein.

| Client | Einrichtung |
|---|---|
| Bionic | **Webadresse** wählen, im Hotspot `http://192.168.4.1/mcp` eintragen und **Zugriffstoken** wählen. Nur den Inhalt der passenden `Privat/mcp-<ID>.key` ohne Bearer einfügen. Manuelle Authorization-Header entfernen. |
| Strata | Den Eintrag aus `Privat/strata.json` in die vorhandene MCP-Konfiguration übernehmen. Gegebenenfalls `PICO-IP` ersetzen. Einen neuen Chat starten. |

Im Heimnetz die IP-Adresse anpassen. Probiere „Rufe panel_status ohne Argumente auf und nenne mir den freien Arbeitsspeicher.“ Prüfe, ob der Client den Werkzeugaufruf tatsächlich anzeigt. Die [API-Referenz](API.de.md) enthält Beispiele für Texte, Bilder, Helligkeit, Animationen und Effekte.

## Bildrate prüfen

<details>
<summary>Nachtflug mit acht Einzelbildern und 60 FPS als Ziel</summary>

![Nachtflug mit acht Einzelbildern und 60 FPS als Ziel](docs/nightflight.png)

</details>

Öffne **Animation**, wähle **Nachtflug** und **60 FPS** und klicke auf **An Panel senden**. Die Auswahl ist das Ziel. Studio misst auf dem Pico, wie viele Bilder pro Sekunde die Szene an die Ausgabe übergibt. Nach etwa einer Sekunde liegt der erste Messwert vor. **Live** aktualisiert die Werte im sichtbaren Tab alle drei Sekunden. **Status** holt sie einmalig. Prüfe für einen Vergleich dieselbe Szene bei derselben Helligkeit. WLAN-Verkehr, RGBW und aufwendige Effekte können die Bildrate verringern.

**Viper** zeigt die Verfügbarkeit des schnellen Pixelled-Kerns. **Parallel Mix** zeigt, ob Pixelled beim Senden mit DMA das nächste Bild parallel vorbereiten kann. Bei zu wenig Speicher schaltet die Bibliothek diese Option ab. Für 512 RGB-LEDs benötigt der zusätzliche Puffer bei Nutzung 1536 Bytes.

Beim Hardwaretest mit Pixelled 1.2.0 erreichte **Nachtflug** bei 32 × 16 RGB-Pixeln mit aktiver Live-Anzeige rund 59–60 FPS. Dabei waren nach dem Start der Animation 57–61 KiB RAM frei. Die Messwerte gelten für diese Szene mit DMA, Viper und Parallel Mix.

Bleibt die Antwort einer Live-Abfrage aus, zeigt Studio nach 3,5 Sekunden **Keine Daten** und versucht es erneut. Lass beim Eingrenzen von Verbindungsproblemen nur eine Studio-Seite geöffnet. Der lokale Server bearbeitet Befehle für den Pico nacheinander.

## Updates

Verwende für 0.2.1 den neuen [Einrichtungsassistenten](https://github.com/Tr4shb1t/Pixelled-Studio/releases/download/v0.2.1/Pixelled-Studio-Setup-0.2.1.html). Ein älterer Assistent zeigt nur kompatible Pakete an. Optional kannst du die HTML-Datei neben `SHA256SUMS` aus demselben Release ablegen und auf dem Mac mit `shasum -a 256 -c SHA256SUMS` prüfen.

**Von Studio 0.2.0 wechseln.** Sichere das Board und den Ordner `Privat`. Wähle **Update vorbereiten** und importiere die passende `Privat/device.json` oder das persönliche ZIP. Pixelled 1.2.0 kann installiert bleiben. Übertrage in der USB-Wartung zuerst `studio/`, dann `studio.gz` und zuletzt `main.py`. Starte den Pico neu und verwende den neuen Ordner `Privat` für den Expertenmodus. Die bisherigen MCP-Rechte bleiben erhalten. Bei Bedarf unter **MCP** das neue Werkzeug **Diagnose lesen** separat freigeben.

**Von Studio 0.1.2 wechseln.** Sichere zuerst das Board und den privaten Ordner. Lass beim Update die Option für den Basis-Slot aus. Übertrage Studio per USB und prüfe nach dem Neustart, ob 0.2.1 mit der bisherigen Bibliothek startet. Kopiere bei Bedarf die aktuellen `mcp-*.key` aus deiner Sicherung in den neuen Ordner `Privat`. Starte dort den Expertenmodus und teste unter **Bibliothek** das enthaltene `Pixelled-1.2.0-Pico-W.zip`. Bestätige den Test nach erfolgreicher Prüfung innerhalb von 120 Sekunden. Der bisherige Basis-Slot bleibt erhalten.

| Ziel | Vorgehen |
|---|---|
| Studio aktualisieren | **Update vorbereiten** wählen, die aktuelle passende `Privat/device.json` oder das persönliche ZIP importieren und die erzeugten Studio-Dateien über USB übertragen. Standardmäßig ersetzt das Update `studio/`, `studio.gz` und `main.py`. WLAN, Schlüssel, Helligkeit, Autostart und MCP-Freigaben bleiben erhalten. |
| Konfiguration ändern | **Einrichtung bearbeiten** schreibt zusätzlich `plsettings.py`. Vor einer Layoutänderung ein unpassendes Startbild löschen. Die neuen privaten Dateien aufbewahren. |
| Basisbibliothek ersetzen | **Pixelled-Bibliothek im Basis-Slot mitliefern** nur bei Bedarf aktivieren. Damit wird `pixelled/` ersetzt. Ein aktiver Slot A oder B hat weiterhin Vorrang. |
| Bibliothek über WLAN testen | Im Expertenmodus unter **Bibliothek** ein vertrauenswürdiges Pixelled-Release-ZIP hochladen. Testlauf innerhalb von 120 Sekunden bestätigen, sonst wird er verworfen. Der Upload akzeptiert nur Bibliothekspakete. |

**USB-Wartung** pausiert Studio beim nächsten Start einmalig für Thonny. Übertrage die Dateien und starte erneut. Sichere das Board vor jedem Wechsel. Ein Update von einer älteren HTTPS-Testversion stellt auf unverschlüsseltes HTTP um.

**Auf Updates prüfen** lädt auf Wunsch die öffentliche Kompatibilitätsliste. **Auswahl von GitHub laden** prüft beide Downloads anhand der SHA-256-Werte aus dem Katalog. Bei Fehlern bleibt die bisherige Auswahl aktiv. **Offline-Version nutzen** stellt die eingebetteten Dateien wieder her. Der Assistent kontaktiert den Pico nicht und übermittelt keine privaten Einstellungen. Lade die gewünschte Kombination vor dem Wechsel in den Hotspot.

## Fehlersuche

| Symptom | Prüfung |
|---|---|
| Keine IP auf dem Display | In Thonny oder im Router nachsehen. Ein gespeichertes Programm, eine ausgeschaltete Anzeige oder ein Bibliothekstest kann die Laufschrift unterdrücken. |
| Bild verdreht | Unter **Verdrahtung** Reihenfolge, Startpunkte und Zeilen- bzw. Spaltenverlauf prüfen. |
| Anmeldung nach Update fehlgeschlagen | Die importierte Gerätekonfiguration prüfen. Ein früheres ZIP kann einen anderen Wert für den Passwort-Salt enthalten. |
| Keine MCP-Verbindung | WLAN, Adresse und Token prüfen. `test_pico.py` aus dem passenden privaten Ordner starten. GET 405 kann normal sein. POST tools/list muss funktionieren. |
| Veraltete private Dateien | Änderungen im Expertenmodus aktualisieren `device.json` nicht. Aktuelle MCP-Schlüssel separat sichern. Einen fehlenden Schlüssel im Expertenmodus erneuern und die Clients aktualisieren. |

## Projekt und KI-Unterstützung

[Tr4shb1t](https://github.com/Tr4shb1t) entwickelt Pixelled Studio als eigenständiges Projekt zur Pixelled-Grafikbibliothek. ChatGPT von OpenAI unterstützte bei Entwurf, Code, Tests und Dokumentation. Für die Hardwaretests von 0.2.1 RC5 lief ein Pico W mit zwei 32 × 8-Panels im RGB-Modus. Der frühere Bionic-Test umfasste Werkzeugerkennung und Statusabruf. Weitere Hinweise zu [Build und Tests](docs/build.de.md) und [Drittlizenzen](docs/licenses.md).

Melde Fehler [auf GitHub](https://github.com/Tr4shb1t/Pixelled-Studio/issues) mit Board, Versionen und reproduzierbaren Schritten. Entferne Passwörter, Token und private Netzwerkdaten. Hänge niemals ein persönliches Installationspaket an.
