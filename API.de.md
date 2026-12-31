# HTTP-API und lokale KI-Steuerung

[English](API.md) · **Deutsch** · [Einrichtung](README.de.md)

## Adresse

Im Heimnetz gilt die per DHCP vergebene IP-Adresse. Im Pico-Hotspot zuerst das Gerät mit dem Hotspot verbinden. In den Beispielen dann `http://192.168.4.1` als Basisadresse verwenden. Der MCP-Endpunkt ist `http://192.168.4.1/mcp`. Der WLAN-Schlüssel dient ausschließlich der Verbindung mit dem Hotspot. Die Zugänge zum Studio und zu MCP werden separat geprüft.

## Anzeigen per HTTP

Der Pico lauscht auf Port 80. Nur im vertrauten Heimnetz verwenden. HTTP ist unverschlüsselt. Bei gesperrtem Benutzerzugang sind die direkten Anzeigefunktionen deaktiviert. Im Passwortmodus verwendet das Web-UI ein vom Passwort abgeleitetes Token. Der Anzeigeschlüssel gilt weiter für die API. Die Anzeige-API akzeptiert `Authorization: Bearer <Anzeigeschlüssel>` oder im Passwortmodus ein gültiges Benutzer- bzw. Sitzungstoken. Für die Challenge ist der Anzeigeschlüssel erforderlich. Die HTML-Oberfläche unter `/` ist frei abrufbar. Eine Anfrage läuft, zwei weitere dürfen warten. Bei voller Warteschlange meldet der Pico HTTP 503 mit Retry-After. Das Zeitlimit von acht Sekunden umfasst die Wartezeit. Bei HTTP 400 die Eingaben, bei 401 den Schlüssel prüfen.

Beispiel für macOS und Linux im Projektverzeichnis nach dem Setup. Ersetze die IP durch die deines Pico.

```sh
PICO=http://192.168.4.1
DISPLAY_KEY="$(cat Privat/display.key)"
curl -H "Authorization: Bearer $DISPLAY_KEY" "$PICO/api/status"
curl -H "Authorization: Bearer $DISPLAY_KEY" -H "Content-Type: application/json" \
  --data '{"mode":"scroll","text":"HALLO PIXELLED!","color":"FF7025","font":"mini","ms":65}' \
  "$PICO/api/scene"
unset DISPLAY_KEY
```

| Methode | Pfad | Wirkung |
|---|---|---|
| GET | `/api/status` | Studio- und Pixelled-Version, Slot, Testlauf, Restzeit, Modus, Helligkeit, Limit, Backend, freier Heap in Bytes und letzter Fehler. `wifi` enthält `mode` und je nach Modus `rssi` oder `clients`. Bei fehlenden Messwerten ist der Wert `null`. `maintenance` zeigt die vorgemerkte Pause an. |
| POST | `/api/scene` | Anzeige ersetzen. Antwort enthält den aktuellen Status. |
| POST | `/api/brightness` | `{"brightness":10}` ändert die globale Helligkeit ohne die aktuelle Anzeige neu zu starten. |
| POST | `/api/session` | Im Passwortmodus mit dem aus dem Passwort abgeleiteten Bearer-Token aufrufen. Gibt ein zufälliges Sitzungstoken als `session` zurück. Höchstens vier Sitzungen pro Pico für maximal zwölf Stunden oder bis zum Neustart. |
| POST | `/api/logout` | Widerruft das übermittelte Sitzungstoken. Sitzungen berechtigen weder zum Expertenzugriff noch zur Erzeugung weiterer Sitzungen. |
| POST | `/api/start` | Aktuelle LED-Anzeige als Autostart speichern. Signierter Expertenzugriff für freies Python erforderlich. |
| GET | `/api/challenge` | Einmalwert für Admin-Anfragen. Der nächste Abruf ersetzt den vorigen Wert. |

Der Body von `/api/scene` ist JSON mit höchstens 4096 Bytes. Motive sind zunächst flüchtig. Ohne `brightness` bleibt die globale Helligkeit erhalten. Eine explizite Helligkeit ändert den globalen Wert und wird nach drei Sekunden ohne weitere Änderung gespeichert. Erlaubt sind ganze Zahlen von 0 bis `limit`. Der Modus `off` bewahrt den Reglerwert. Im Status steht `brightness` für den globalen Wert, `applied` für den ausgegebenen Masterwert einschließlich einer optionalen Begrenzung aus Python. `pending_save` zeigt eine noch ausstehende Speicherung an. Der Regler ist manuell. Es gibt keine automatische Strombegrenzung.

| Modus | Felder |
|---|---|
| `text` | `text` zentriert, muss auf die Matrix passen. `font` ist `classic` oder `mini`, `color` hat sechs Hex-Zeichen RRGGBB ohne #. |
| `scroll` | Wie Text, bis 80 Zeichen nach Normalisierung. `ms` von 16 bis 500 pro Pixel, Standard 70. |
| `pixels` | `rgb` enthält sechs Hex-Zeichen pro LED (3072 für 512 RGB-Pixel). Erste Zeile von links nach rechts, dann die nächste Zeile. Pixelled übernimmt die physische Verkabelung. |
| `led` | Der [LED-Editor](README.de.md#erste-animation) erzeugt geprüfte Zeichenbefehle. |
| `off` | Keine weiteren Felder nötig. |

Für Text sind A–Z, 0–9, Leerzeichen und `:!?<>-+./%=°ÄÖÜ` verfügbar. Kleinbuchstaben werden großgeschrieben, ß wird SS. Die Breite wird über `text_width(text, font=font)` berechnet.

## Bewegung über HTTP

Alle Beispiele sind JSON für `POST /api/scene`. Wie bei Pixelbildern reicht der Anzeigeschlüssel. `GET /api/status` liefert `animations: true` für die neue Version und in `motion` entweder `null` oder die Felder `ms`, `paused`, `frames`, `effect` und `cached`. Bei Bildfolgen gibt `cached` an, ob alle Bilder als RGB-Daten im RAM vorliegen. Bei `false` zeichnet der Pico sie während der Wiedergabe aus den Quelldaten. Bei Bildfolgen ist `effect` null, bei Effekten sind `frames` und `cached` null. Die normale Helligkeit und das manuelle Limit bleiben unverändert.

### Bildfolge

```json
{"mode":"animation","palette":{"R":"ff3045","W":"fff1cb"},"frames":[[".R.","WWW"],["R..","WWW"],[".R.","WWW"],["..R","WWW"]],"ms":160,"loop":true}
```

Jedes Bild wird zentriert. Die Zeilen innerhalb eines Bildes müssen gleich breit sein. Ein Punkt ist schwarz. Die Palette ordnet bis zu 32 einzelnen druckbaren ASCII-Zeichen außer Leerzeichen und Punkt je eine Farbe als RRGGBB zu. 2 bis 24 Bilder mit höchstens der konfigurierten Matrixgröße. `ms` ist die Dauer pro Bild von 16 bis 2000, Standard 120. `loop` ist standardmäßig aktiv.

Das Web-Studio nutzt alternativ `packed` anstelle von `frames`. Hier steht in jedem String eine volle Matrix in Zeilenreihenfolge. Eine positive Dezimalzahl direkt vor einem Zeichen wiederholt es so oft, ohne Zahl genau einmal. Ziffern sind in dieser Variante als Palettensymbole gesperrt. Beispiel für zwei Bilder mit einem Pixel links oben und dann rechts unten.

```json
{"mode":"animation","packed":["R511.","511.R"],"palette":{"R":"FF6633"},"ms":300}
```

### Effekte

```json
{"mode":"effect","effect":"snow","color":"C0E8FF","ms":100,"density":28}
```

```json
{"mode":"effect","effect":"bounce","rows":[".G.","GGG","G.G"],"palette":{"G":"30EE84"},"dx":1,"dy":1,"x":2,"y":3,"ms":120}
```

- `snow` und `stars` unterstützen `density` von 1 bis 64, Standard 24. `color` bezeichnet Flocken oder Sterne.
- `pulse`, `fly` und `bounce` verwenden eine Vorgabe mit `color` oder ein eigenes Motiv aus `rows` und `palette`. `x` und `y` geben die Startposition der linken oberen Ecke an. Das Motiv muss dort vollständig auf die Matrix passen. Standard ist die Mitte.
- `dx` und `dy` sind ganze Zahlen von −3 bis 3 Pixeln je Schritt bei `fly` und `bounce`. Mindestens eine Achse muss Bewegung ermöglichen. Positive Werte gehen nach rechts und unten.
- `{"mode":"stop"}` pausiert, `{"mode":"resume"}` setzt fort und `{"mode":"speed","ms":80}` ändert die Schrittzeit, auch im pausierten Zustand. `off` beendet die Anzeige.
- Für HTTP und MCP sind höchstens 4096 Bytes im gesamten JSON-Body erlaubt. Bei MCP zählt der Protokollrahmen mit. Die Vorschau im Studio zeigt das kompakte HTTP-Format. Animationen laufen lokal weiter. Ein Start nach Stromausfall erfordert das Speichern als Startbild über „Aktive Anzeige als Startbild“.


## MCP auf dem Pico W

[Einrichtung und erster Aufruf mit Bionic oder Strata](README.de.md#ki-zugriff). Der Pico bietet unter `http://PICO-IP/mcp` einen kleinen zustandslosen MCP-Server für lokale Clients. Er startet deaktiviert. Ein separates Token aus 32 zufälligen Bytes wird im Einrichtungsassistenten oder beim ersten Aktivieren im lokalen Studio erzeugt. Unter `Privat/mcp-<ID>.key` liegt die Hexdarstellung. Dem Pico übermittelt der Admin-Client zur Einrichtung nur deren SHA-256-Prüfwert. Der Pico speichert ihn zusammen mit Freigaben und Aktivierungszustand in `pl.mcp`. Eine Änderung der Freigaben wirkt bei jedem Aufruf, auch mit einer zwischengespeicherten Werkzeugliste. Deaktivieren erhält den Schlüssel. Erneuern macht den alten Schlüssel ungültig.

- Transport über Streamable HTTP mit einer JSON-Antwort pro Anfrage. Die unterstützten Versionen stehen im [Servermodul](pico/plmcp.py). Nur POST mit Content-Length, höchstens 4096 Bytes im Body, 2048 Bytes für den Kopf. Kein dauerhafter Event-Stream. GET und DELETE liefern bei gültiger Anmeldung 405. Anfragen mit Origin werden abgewiesen. Nur für lokale native Clients.
- Header `Authorization: Bearer <MCP-Schlüssel>` und `Content-Type: application/json`. Der Schlüssel wird bei Aufrufen im Klartext per HTTP übertragen. Nur in einem vertrauenswürdigen, isolierten Netz einsetzen. Ohne Freigabe HTTP 404, bei falschem Schlüssel 401. Während eines Bibliothekstests bleiben schreibende MCP-Werkzeuge gesperrt.
- Der lokale Admin-Client akzeptiert unter `POST /admin/mcp` beispielsweise `{"enabled":true,"tools":["panel_status"],"rotate":false}`. Er signiert die Einstellungen für den Pico. Die lokalen Endpunkte `POST /local/mcp-test` und `POST /local/mcp-key` prüfen die Verbindung oder lesen den passenden geheimen Schlüssel. Die normale Statusantwort enthält unter `mcp` nur Aktivierung, Werkzeugnamen, Schlüssel-ID und Fehlerflag.

| Werkzeug | Argumente |
|---|---|
| `panel_status` | `{}` gibt Slot, Modus, Versionen, RAM in Bytes, Helligkeit und manuelles Limit zurück. |
| `panel_text` | `{"text":"HALLO","scroll":true,"color":"40E9BB","font":"mini","ms":70}` erfordert nur text. |
| `panel_art` | `{"rows":[".R.R.","RRRRR",".RRR.","..R.."],"palette":{"R":"FF5420"}}` zentriert ein Bild bis zur eingerichteten Matrixgröße. Ein Punkt bleibt schwarz. Maximal 32 Paletteneinträge. |
| `panel_brightness` | `{"brightness":7}` speichert den globalen Wert wie der Helligkeitsregler. Das manuelle Maximum gilt. |
| `panel_off` | `{}` stoppt die Szene. Die WLAN-Verbindung bleibt aktiv. |
| `panel_animation` | Wie Bildfolge über HTTP ohne `mode`, mit `frames` und `palette`. Das kompakte Format `packed` ist nur über HTTP verfügbar. |
| `panel_effect` | Wie Effekte über HTTP ohne `mode`, etwa `{"effect":"pulse","color":"FF2550","ms":90}`. |
| `panel_stop` | `{}` pausiert. `{"resume":true}` setzt fort. |
| `panel_speed` | `{"ms":140}` ändert die Schrittzeit. |

Die [MCP-Anleitung](MCP.de.md) enthält Aufrufbeispiele für alle 28 Werkzeuge und erklärt Ebenen, Speicherplätze und Zeitpläne. Pause und Tempo gelten für die bisherigen Bildfolgen und Effekte.

Text, Bilder und Animationen nehmen keine zusätzliche Helligkeitsangabe an. Python, Autostart, Helligkeitslimit, Bibliothekswechsel und Schlüsselverwaltung sind über MCP ausgeschlossen.

## Optionale ältere Desktop-Brücke für stdio

Diese Alternative nutzt den Anzeigeschlüssel und die normale HTTP-API. Die MCP-Freigaben des Pico gelten für diesen Weg nicht. Für die direkte Strata-Anbindung diesen Abschnitt überspringen.

Der Server läuft über Standard-Ein- und -Ausgabe auf einem Computer mit Netzwerkzugang zum Pico. Der Client startet ihn bei Bedarf. Der lokale Studio-Webserver muss dafür nicht laufen. Eine Cloud-Unterhaltung erhält dadurch allein keinen Zugriff auf dein Heimnetz.

Unter macOS oder Linux in einem Terminal im Projektordner eine eigene Python-Umgebung einrichten. Getestet mit Python 3.12 und dem MCP-Paket 1.29.0.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install 'mcp==1.29.0'
export PIXELLED_IP=192.168.1.42
export PIXELLED_TOKEN="$(cat Privat/display.key)"
pwd
```

Bei einem lokalen Client mit [Codex-MCP-Konfiguration](https://developers.openai.com/codex/mcp/) kannst du folgenden Abschnitt in der persönlichen `~/.codex/config.toml` ergänzen. Passe beide absoluten Pfade an die Ausgabe von `pwd` an. Starte den Client aus der Shell, in der die Variablen gesetzt sind. Unter Windows liegt der Interpreter normalerweise unter `.venv/Scripts/python.exe`.

```toml
[mcp_servers.pixelled]
command = "/absoluter/Pfad/Pixelled-Studio/.venv/bin/python"
args = ["/absoluter/Pfad/Pixelled-Studio/pixelled_mcp.py"]
env_vars = ["PIXELLED_IP", "PIXELLED_TOKEN"]
```

In anderen MCP-Clients einen lokalen stdio-Server mit demselben Befehl, Argument und den beiden Umgebungsvariablen einrichten. Dem Server genügen die IP und der **Anzeigeschlüssel**. Für eine stärkere Trennung kannst du auf einem anderen Rechner nur `pixelled_mcp.py`, `studio.py`, `mcp_local.py` und die MCP-Abhängigkeit installieren. Dort werden weder der Admin-Schlüssel noch die WLAN-Zugangsdaten benötigt.

| Werkzeug | Beispielauftrag |
|---|---|
| `panel_status` | „Prüfe, welche Pixelled-Version und welcher Modus auf dem Panel laufen.“ |
| `panel_text` | „Lass WERKSTATT OFFEN in Mintgrün mit Mini-Schrift durchlaufen.“ |
| `panel_art` | „Zeichne ein orangefarbenes Herz auf schwarzem Grund.“ |
| `panel_brightness` | „Stelle die Helligkeit auf 10 und lasse die Animation weiterlaufen.“ |
| `panel_off` | „Schalte die LEDs aus.“ |

`panel_art` erwartet gleich lange Zeichenzeilen und eine Farbtabelle. Kleinere Motive werden zentriert, ein Punkt bleibt schwarz. Beispiel für die Argumente des Werkzeugs.

```json
{"rows":[".R.R.","RRRRR",".RRR.","..R.."],"palette":{"R":"FF5420"},"brightness":10}
```

## Admin-Zugriff über den lokalen Client

Der Rechner unter `http://127.0.0.1:8765/` sendet Admin-Aufrufe nur über den lokalen Python-Client. Der Client prüft Host, Origin und einen benutzerdefinierten Header bei Änderungen. Lass den lokalen Server nur laufen, solange du ihn brauchst. Andere lokale Prozesse mit Zugriff auf das Benutzerkonto sind keine getrennte Sicherheitszone.

Die Referenzimplementierung steht in `studio.py` in `Panel.sign` und `Panel.upload`. Pro POST wird mit dem Anzeigeschlüssel eine neue Challenge geholt. Der Header `X-Signature` enthält den hexadezimalen HMAC-SHA256 über die UTF-8-Bytes von Nonce, LF, Pfad, LF und die unveränderten Body-Bytes. Der Admin-Schlüssel wird vor Verwendung aus Hex dekodiert. Nach 30 Sekunden verfallen die Einmalwerte. Abgelaufene oder falsche Signaturen ergeben HTTP 403. Bei einer unterbrochenen Übertragung das ZIP erneut auswählen.

| POST auf dem Pico | Inhalt |
|---|---|
| `/admin/maintenance` | Leerer Body pausiert Studio beim nächsten Start einmalig. `cancel` hebt die Vormerkung auf. Kein sofortiger Neustart. |
| `/admin/mcp` | Aktivierung, Werkzeugliste und optional neuer SHA-256-Prüfwert als `digest` |
| `/admin/limit` | `{"limit":32}` setzt und speichert das manuelle Maximum von 1 bis 255. Die bisherige Helligkeit wird nur abgesenkt, falls nötig. |
| `/admin/status`, `/admin/scene`, `/admin/brightness` | Signierte Aufrufe des lokalen Expertenmodus, unabhängig von der Benutzeranmeldung |
| `/admin/run` | UTF-8-Quelltext mit `draw(m, frame, state)`, maximal 4096 Bytes |
| `/admin/save`, `/admin/clear` | Aktive Anzeige als Autostart speichern oder gespeicherten Start entfernen |
| `/admin/begin` | JSON-Manifest mit Dateinamen und je einem Paar aus Länge und SHA-256 |
| `/admin/chunk/<name>/<offset>` | Bis 3072 Bytes eines erlaubten Moduls |
| `/admin/launch` | Dateien prüfen und einmaligen Teststart vormerken |
| `/admin/confirm` | Laufenden Test bestätigen |
| `/admin/fallback` | Laufenden Test verwerfen, sonst auf die USB-Grundversion wechseln |

Die Route `/admin/zip` existiert nur im lokalen Studio. Es akzeptiert maximal 4 MB große ZIPs. Auf dem Pico wird kein ZIP entpackt.

## Bildrate und Leistung ab Studio 0.2.0

`GET /api/status` und `panel_status` liefern dieselben Messfelder. Beispiel für einen Test mit `panel_effect` oder dem entsprechenden HTTP-Aufruf auf `/api/scene` (bei MCP entfällt `mode`).

```json
{"mode":"effect","effect":"stars","ms":16}
```

| Feld | Bedeutung |
|---|---|
| `fps` | Gemessene Bildübergaben pro Sekunde. Während der ersten Messung `null`, im Stand oder bei Pause 0. Helligkeitsänderungen zählen nicht mit. |
| `frame_ms` | Angeforderte Dauer in ms. 0 bedeutet Standbild oder Pause. 16 steht für das Ziel 60 FPS mit abwechselnden 16- und 17-ms-Intervallen. |
| `viper` | Der schnelle Pixelled-Kern steht zur Verfügung. Einzelne Operationen können weiterhin Python nutzen. |
| `parallel_mix` | Parallele Bildaufbereitung mit DMA ist aktiviert. |
| `free` | Momentan freier Heap in Bytes. |

Die Untergrenze von 16 ms gilt auch für Laufschrift, LED-Programme, Expertenprogramme und `panel_speed`. Nach einem Tempowechsel erneut messen. Eine Sekunde oder mindestens zwei Bildintervalle abwarten.
