# Pixelled Studio 0.2.1 · MCP auf dem Pico W

[English](MCP.md) · **Deutsch**

Der Pico bietet bis zu 29 Werkzeuge unter `http://PICO-IP/mcp` an. Beim Hotspot ist die Adresse `http://192.168.4.1/mcp`. Der Client verwendet den separaten MCP-Schlüssel. HTTP überträgt ihn im Klartext. Nur im vertrauten Netz nutzen. Den privaten Ordner und die persönlichen ZIPs niemals weitergeben.

## Erster Test

1. Im Ordner `Privat` mit `python3 test_pico.py 192.168.4.1` die Installation prüfen. Der Standardtest ändert die Anzeige nicht. Für ein Heimnetz die IP anpassen.
2. Mit `python3 studio.py 192.168.4.1` den Expertenmodus starten. Unter `http://127.0.0.1:8765/` den Reiter **MCP** öffnen. Das Update erhält die bisherigen Rechte. Neue Funktionen einzeln auswählen und speichern. Danach im KI-Client die Werkzeugliste neu laden.
3. Für die optionale Demo **Panel-Infos**, **Uhr anzeigen**, **Lauftext im Bereich** und **Figur bewegen** freigeben. Im zweiten Terminal in `Privat` den Befehl `python3 test_pico.py 192.168.4.1 --ebenen` starten. Die Demo ersetzt die aktuelle Anzeige und läuft anschließend ohne Rechner weiter. Sie zeigt die Uhrzeit des Rechners, einen bewegten Stern und Laufschrift. Mindestens 19 × 15 Pixel erforderlich. Zurück zur gewohnten Anzeige gelangst du durch Senden eines anderen Motivs.

## Werkzeuge und Argumente

Alle Beispiele verwenden JSON-Argumente für eine 32 × 16-Matrix. Links oben ist (0,0). X wächst nach rechts, Y nach unten. Farben stehen als RRGGBB ohne Raute. Ein Punkt ist bei `panel_canvas` und `panel_sprite` transparent.

Beginne mit `panel_status`. Gib `panel_snapshot` nur frei, wenn der Client den Bildinhalt lesen darf. `panel_store` erlaubt auch das Löschen von Motiven. `panel_upload` schreibt in den Flash-Speicher.

| Werkzeug | Beispiel | Wirkung |
|---|---|---|
| `panel_diagnostics` | `{}` | Laufzeit, WLAN, RAM, Fehler und HTTP-Zeiten lesen. Eigene Freigabe ab 0.2.1. |
| `panel_status` | `{}` | Modus, gemessene FPS, freien RAM in Bytes und Helligkeitsgrenze lesen. |
| `panel_text` | `{"text":"HI","scroll":false,"font":"mini","color":"40E9BB"}` | Gruß als Standbild anzeigen. Mit `scroll` auf true läuft der Text. |
| `panel_art` | `{"rows":[".R.R.","RRRRR",".RRR.","..R.."],"palette":{"R":"FF5420"}}` | Kleines Herz zentrieren. Punkte sind schwarz. |
| `panel_brightness` | `{"brightness":5}` | Rohwert innerhalb der aktuellen Grenze setzen. Der Pico speichert Änderungen nach drei Sekunden. |
| `panel_off` | `{}` | Szene beenden und LEDs ausschalten. WLAN bleibt aktiv. |
| `panel_animation` | `{"frames":[["R.."],[".R."],["..R"]],"palette":{"R":"FF3045"},"ms":120,"loop":true}` | Punkt in Schleife bewegen. 2–24 Bilder teilen sich eine Palette. |
| `panel_effect` | `{"effect":"stars","density":32,"ms":16}` | Sternschnuppe mit Ziel 60 FPS starten. Weitere Effekte sind `pulse`, `snow`, `bounce` und `fly`. |
| `panel_stop` | `{}` | Aktuelles Bild anhalten. Mit `{"resume":true}` fortsetzen. |
| `panel_speed` | `{"ms":50}` | 50 ms pro Bild (20 FPS) einstellen. Eine Pause bleibt erhalten. |
| `panel_info` | `{}` | Maße, Kanäle und Grenzen lesen |
| `panel_snapshot` | `{}` | Aktuelles RGB-Bild einschließlich Ebenen vor globaler Helligkeit auslesen. Die Antwort enthält die Bilddaten. |
| `panel_canvas` | `{"x":4,"y":2,"rows":[".R.","RRR"],"palette":{"R":"FF6633"}}` | Ausschnitt im Grundbild ersetzen |
| `panel_draw` | `{"shape":"rect","x":2,"y":2,"width":8,"height":6,"color":"FF4477","fill":true}` | Auch dot, line mit x2/y2 und circle mit radius |
| `panel_gradient` | `{"start":"161340","end":"F88358","axis":"y"}` | Farbverlauf, optional mit x, y, width, height |
| `panel_shift` | `{"dx":1,"dy":0,"wrap":true}` | Grundbild umlaufend verschieben |
| `panel_program` | `{"ms":90,"ops":[["dot",null,["frame",32,"%"],[8],[255],[100],[0]]]}` | Punkt wandert über Zeile 8 |
| `panel_layers` | `{"action":"list"}` | Ebenen anzeigen, mit remove und layer eine entfernen oder mit clear alle ausblenden |
| `panel_clock` | `{"time":"16:42:00","x":6,"layer":1}` | Uhr mit 19 × 5 Pixeln |
| `panel_ticker` | `{"layer":2,"y":11,"width":32,"text":"HALLO","ms":90}` | Lauftext im fünf Pixel hohen Bereich |
| `panel_sprite` | `{"layer":3,"y":7,"rows":[".A.","AAA"],"palette":{"A":"FFD455"},"dx":1,"dy":0,"ms":80}` | Bis 64 farbige Pixel, Richtungswechsel am Rand |
| `panel_weather` | `{"celsius":-2,"condition":"snow"}` | Temperatur und Symbol für sun, cloud, rain oder snow |
| `panel_progress` | `{"percent":65,"y":14,"height":2,"layer":3}` | Fortschritt 0 bis 100 Prozent |
| `panel_store` | `{"action":"save","slot":1}` | Aktuelles Bild speichern. list zeigt die Plätze, delete mit slot löscht einen. |
| `panel_upload` | Ablauf unten | Animation blockweise in den Flash schreiben |
| `panel_play` | `{"slot":1}` | Standbild oder Animation in Schleife starten |
| `panel_playlist` | `{"slots":[1,2],"seconds":10}` | Alle zehn Sekunden wechseln |
| `panel_transition` | `{"slot":2,"duration_ms":800}` | Überblenden und Ziel abspielen |
| `panel_schedule` | `{"time":"17:45:00","entries":[{"at":"07:00","slot":1},{"at":"18:00","slot":2}]}` | Tägliche Wechsel nach lokaler Zeit |

Die Beispiele sind einzelne Aufrufe. Für `panel_stop` und `panel_speed` muss eine Bildfolge oder ein Effekt aktiv sein. Die Medienbeispiele setzen belegte Plätze 1 und 2 voraus. Prüfe mit `panel_store` und `{"action":"list"}` zuerst die Belegung. Ein neues Vollbild oder `panel_off` beendet Ebenen und Wiedergabe.

## Was selbstständig läuft

Uhr, Wetter, Lauftext, Figur und Fortschritt ersetzen ohne `layer` die Anzeige. Mit `layer` von 1 bis 3 belegen sie jeweils eine Ebene, 3 liegt vorn. Der erste Aufruf mit Ebene friert die bisherige Anzeige als Grundbild ein. Zeichnen, Verschieben und Verläufe ändern das Grundbild und erhalten aktive Ebenen. Das erste Zeichnen auf einer anderen laufenden Animation hält deren aktuelles Bild fest.

Uhr und Zeitplan zählen ab der übergebenen Ortszeit weiter. Nach Neustart, Zeitumstellung oder bei Abweichung die Zeit neu senden. Es gibt keinen Internetabruf. Der Client liefert Temperatur und Wetterlage und aktualisiert sie bei Bedarf. Der Zeitplan wählt den zuletzt fälligen Eintrag, gegebenenfalls vom Vortag. Zeitplan und Playlist unterstützen jeweils bis zu zwölf Einträge und laufen bis zum Szenenwechsel oder Neustart. Im Flash bleiben die Motive. Der Autostart bleibt unverändert.

`panel_program` akzeptiert ausschließlich die begrenzten LED-Befehle dot, line, rect, circle und text, maximal 32 Befehle und sechs davon mit Formen oder Text. Argumente sind Listen in Postfix-Schreibweise. `["frame",32,"%"]` ergibt den Bildzähler modulo 32. Freies Python und administrative Änderungen sind über MCP ausgeschlossen.

## Große Animationen übertragen

Es gibt acht Plätze von 1 bis 8. Ein Standbild benötigt auf 32 × 16 genau 1.544 Byte, eine Animation mit 64 Bildern 98.312 Byte zuzüglich Dateisystemaufwand. Für die RGB-Daten entfällt ein möglicher separater Weißkanal. Häufig wechselnde Inhalte im RAM zeichnen. Flash nur für Motive verwenden, die erhalten bleiben sollen.

Ein Upload enthält 2 bis 64 Bilder mit jeweils 40 bis 2.000 ms Dauer. Pro Aufruf `slot`, `index`, `count`, `ms`, `rgb` und bei Teilblöcken `block` senden. Die Daten laufen zeilenweise von links oben. Auf 32 × 16 hat jeder Block 128 Pixel, also 768 Hexzeichen. Der letzte Block kleinerer Matrizen kann kürzer sein. Für KI-Clients die Blockübertragung bevorzugen. Sende ein ganzes Bild ohne `block` nur, wenn der gesamte JSON-RPC-Body einschließlich Metadaten in 6.144 Byte passt. Das aktuelle Limit steht in `panel_info.body_bytes`. Bei HTTP 413 die Anfrage verkleinern. Bei einem Verbindungsabbruch zuerst den Speicherstand prüfen.

Beispiel für einen Python-Client mit einer eigenen Funktion `call(name, arguments)`. Die Funktion muss bei MCP-Fehlern abbrechen. Platz 2 muss frei sein.

```python
for index, color in enumerate(("401000", "002040")):
    for block in range(4):
        call("panel_upload", dict(slot=2, index=index, block=block,
                                  count=2, ms=400, rgb=color * 128))
call("panel_play", {"slot": 2})
```

Immer nur einen Upload starten. Bild 0, Block 0 beginnt neu. Der letzte geprüfte Block schließt den Upload mit `stored=true` ab. Beim Überschreiben in jedem Aufruf ausdrücklich `replace=true` setzen. Ein abgebrochener Upload lässt das bisherige Motiv bestehen. Plätze einer laufenden Wiedergabe sind gesperrt. Zum Freigeben eine andere Szene senden.
