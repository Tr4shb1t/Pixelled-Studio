# Pixelled Studio 0.2.1

## Deutsch

Bei jeder Verbindung als WLAN-Client setzt der Pico den Energiesparmodus auf `PM_NONE`. Das kann den Stromverbrauch erhöhen. Der Hotspot behält seine Einstellungen. Nach einem normalen Neustart müssen `WLAN PM_NONE OK` und `Pixelled Studio 0.2.1` in Thonny erscheinen.

Bei auffälligen Pings vor dem Neustart zuerst `python3 test_mcp_3h.py --ping PICO-IP` ausführen. Das funktioniert ohne Zugangsdaten und auch bei 0.2.0. Der Test zählt erste Antworten und Duplikate getrennt. Der ARP-Vergleich am Mac erfasst nur zwei Zeitpunkte. Eine gleichbleibende Zuordnung schließt einen IP-Konflikt nicht aus.

Sichere vor dem Update den Pico und den privaten Ordner. Öffne den mitgelieferten Assistenten und wähle **Update vorbereiten** mit der bestehenden Einrichtung. Verwende die enthaltene Version 0.2.1 und lass die Basisbibliothek unverändert. Beachte START.txt. Übertrage aus Pico zuerst studio/ einschließlich pldiag.mpy und plcolor.mpy, dann studio.gz und zuletzt main.py. Starte den Pico neu. Das erzeugte ZIP bleibt privat.

Im neuen Ordner Privat auf dem Mac mit der aktuellen IP ausführen. Bei Bedarf die aktuelle mcp-*.key aus der Sicherung in den neuen Ordner Privat kopieren.

```sh
python3 test_pico.py PICO-IP
python3 studio.py PICO-IP
```

Öffne **Diagnose** unter den Leistungswerten und speichere JSON zur Kontrolle. Im Expertenmodus unter **MCP** bei Bedarf **Diagnose lesen** auswählen und speichern. Der Gerätetest prüft danach auch panel_diagnostics. Ein 401 durch den absichtlich unangemeldeten Verbindungstest erscheint in der Fehlerstatistik.

### Neustart im Expertenmodus prüfen

Im Expertenmodus startet **Pico neu starten** den Pico nach Bestätigung mit dem bisherigen Bibliotheks-Slot neu. Speichere die Diagnose vorher als JSON. Die neue Messung beginnt bei null. Das RAM-Minimum zeigt jetzt auch den Anzeigemodus, bei Effekten den Effektnamen und bei Animationen die Bildanzahl und den Zustand des RGB-Caches.

Starte `studio.py` aus dem **neuen** Ordner `Privat`. Speichere unter **Diagnose** den Bericht und notiere den aktiven Slot. Klicke neben **USB-Wartung** auf **Pico neu starten**. Teste zuerst **Abbrechen**. Nach deiner Bestätigung endet die aktuelle Anzeige. Studio fragt den Status automatisch ab, bis der Pico wieder erreichbar ist. Prüfe Startbild, Helligkeit, Slot und die neue Laufzeit. Bei geänderter IP den Expertenmodus mit der neuen IP öffnen. Während der USB-Wartung und beim Bibliotheksupdate ist ein normaler Neustart gesperrt. Die Schaltfläche **USB-Grundversion starten** wechselt den Bibliotheks-Slot.

Der WLAN-Test protokolliert `pico_min_mode`, `pico_min_effect`, `pico_min_frames` und `pico_min_cached`. Sie beschreiben den Zeitpunkt des Tiefstwerts. Bei einem Wechsel kann noch das vorige Motiv aktiv sein.

### Farben und Zusatzaufwand prüfen

Bei RGB-Panels mit Pixelled 1.2.0 gilt standardmäßig **Gamma 1,8 und Sättigung 110 %**. Studio korrigiert die Farben nach dem Mischen der Ebenen und vor der globalen Helligkeit. Vorschau, gespeicherte Motive und MCP-Snapshots behalten ihre ursprünglichen RGB-Werte. Bei RGBW und Pixelled 1.1.0 bleibt die Ausgabe linear.

1. Prüfe in der Helligkeitsanzeige oder mit `test_pico.py`, ob das Profil aktiv ist. Öffne im Expertenmodus den Reiter **Python**. Die beiden optionalen Tests ersetzen die aktuelle Anzeige. Sie lassen den Helligkeitsregler, die gespeicherten Motive und den Autostart unverändert.
2. Lade `Privat/Farbkontrolle.py` und klicke auf **Programm testen**. Prüfe die acht Farbfelder bei unveränderter Helligkeit.
3. Lade bei ausgeschaltetem Live-Status `Privat/Farbtempo.py` und klicke auf **Programm testen**. Nach etwa vier Sekunden siehst du die Zeiten für 512 Pixel in Mikrosekunden. A misst die bisherige lineare Aufbereitung, B die neue Aufbereitung mit Profil. Beide rechnen mit denselben acht Farben bei Stufe 9 in einen Testpuffer. Nach acht Aufwärmrunden zählt der Median aus 101 Messungen mit wechselnder Reihenfolge. `(B − A) / 1000` ergibt den Mehraufwand in Millisekunden. Die Messung umfasst weder die LED-Übertragung noch die Berechnung einer Animation.
4. Sende **Nachtflug** mit **60 FPS** und prüfe nach einigen Sekunden die tatsächliche Bildrate mit **Status**. Wiederhole die Messung mit **Sternschnuppe** und **Live**. Bei 60 FPS stehen im Mittel 16,67 ms pro Bild zur Verfügung. Die DMA-Ausgabe kann sich mit der Aufbereitung des nächsten Bildes überschneiden.

Für eine lineare Ausgabe bei Bedarf `COLOR_PROFILE = False` in `plsettings.py` auf dem Pico ergänzen und neu starten. Entferne die Zeile und starte neu, um das Standardprofil wieder zu aktivieren.

### Studio mit 120 Bildabfragen prüfen

Nach dem Gerätetest den Expertenserver stoppen, Automationen pausieren und Live ausschalten. Der Test benötigt ein 32 × 16 RGB-Panel im vertrauenswürdigen WLAN und die Werkzeuge `panel_info`, `panel_status`, `panel_effect`, `panel_animation` und `panel_snapshot`. Er ersetzt die aktuelle Anzeige und lässt gespeicherte Motive und Helligkeit unverändert.

```sh
caffeinate -di python3 test_mcp_3h.py --snapshots PICO-IP
```

Der Test wechselt zwölfmal vom Bergschnee auf sechs Wellenbilder mit 180 ms Bilddauer. Die Wellen sind abwechselnd 30 und 32 Pixel breit. Pro Gruppe liest der Mac zehn Bilder aus, vergleicht alle RGB-Werte mit den sechs möglichen Bildern und prüft die Länge der Antwort. Plane etwa zwei bis vier Minuten ein. Ziel sind 120/120 erfolgreiche Prüfungen ohne Neustart. Die letzte Animation läuft weiter.

In `Pixelled-0.2.1-Snapshots-*.csv` ist `minute` die laufende Bildnummer. Vergleiche `trace`, `expected_B` und `received_B` der Bildabfrage mit `snap_trace`, `snap_body_B`, `snap_drained_B` und `snap_state` der folgenden Pico-Messung. Bei Fehlern bleibt die erste Messung erhalten. Eine Kontrollabfrage zählt separat. Nach drei Fehlern in Folge stoppt der Test. Vor einem Neustart auch das Diagnose-JSON sichern.

### Große MCP-Anfragen auf dem Mac

Vorher Live, Automationen und den Expertenserver anhalten. Die folgenden Tests einzeln ausführen. Beide brauchen ein vertrauenswürdiges WLAN, 32 × 16 RGB, `panel_info` und `panel_status`. Der erste Befehl liest nur. Der zweite enthält bereits alle Leseprüfungen.

```sh
python3 test_mcp_gross.py PICO-IP
python3 test_mcp_gross.py PICO-IP --animation --upload
```

Der zweite Befehl ersetzt die Anzeige durch Wellen, prüft drei Bilder und speichert zwei weitere Bilder auf Platz 7. Benötigt werden zusätzlich `panel_animation`, `panel_snapshot`, `panel_store` und `panel_upload`. Einen laufenden Teil-Upload zuvor abschließen. Ein belegter Platz 7 stoppt den Upload. Platz 8 bleibt unberührt. Bei erneuter Prüfung `--upload` weglassen.

Bis einschließlich 6144 Byte erwarten wir Erfolg. Bei 6145 und 7168 Byte erwarten wir jeweils eine vollständige HTTP-413-Antwort und anschließend einen erfolgreichen Statusabruf. Bei unvollständigen Fehlerantworten entfällt der Schreibtest. Die Metadaten sind künstliche Testdaten. Teile nur das Protokoll `Pixelled-Groesse-0.2.1-*.json`.

### WLAN-Dauertest

Nur für das bekannte 32 × 16 RGB-Panel im vertrauenswürdigen Heimnetz mit den erforderlichen Werkzeugen im neuen Ordner Privat ausführen.

```sh
python3 test_mcp_3h.py --check PICO-IP
caffeinate -di python3 test_mcp_3h.py PICO-IP
```

Die Vorprüfung liest nur. Der dreistündige Test ersetzt die Anzeige jede Minute. Die CSV liegt neben dem Skript. Gleiche trace-Werte verbinden Geräte- und Clientzeiten innerhalb eines Starts. Fehlende Zuordnungen können durch Verbindungsfehler oder verdrängte Einträge entstehen. Die Startpause des Mac kann sich mit der Lesezeit des Pico überschneiden.

Schließe vor dem Langzeittest den Expertenmodus, pausiere Automationen und lass Live ausgeschaltet. Der Mac bleibt am Strom und im selben WLAN. Im Ergebnis sind 180 vollständige Runden ohne Fehler, verpasste Runden, erkannte Neustarts und WLAN-Abbrüche das Ziel. Das letzte Motiv bleibt sichtbar. Teile nur die CSV. Das ZIP enthält Zugangsdaten.

## English

On each station connection the Pico requests `PM_NONE` and reads the mode back. This can increase power consumption. Access point settings stay unchanged. After a normal reboot look for `WLAN PM_NONE OK` and `Pixelled Studio 0.2.1`. Stop other automation and live polling for the run. Keep the Mac powered and on the same WLAN. Expect 180 complete rounds with no errors, missed rounds, detected restarts or link losses. The last scene remains visible. Share only the CSV. The ZIP contains credentials.

Run the keyless macOS ping check before restarting, including on 0.2.0. It reports first replies separately from duplicates. Two ARP samples cannot rule out an address conflict. Back up the device and private folder. Use the bundled 0.2.1 wizard in update mode with the existing configuration and keep the base library. Follow START.txt. Copy studio/ including pldiag.mpy and plcolor.mpy, then studio.gz and main.py last. Keep the generated ZIP private.

Use the commands above from the new Privat folder. Replace PICO-IP with the device address. Copy the current mcp-*.key from backup if needed. Open Diagnose to export JSON before rebooting. Grant Diagnose lesen under MCP in expert mode only if needed. The test deliberately probes without credentials, which adds a 401 to the counters.

Use --check before the full run on a trusted WLAN with a 32 × 16 RGB panel. The full run replaces the display every minute and writes CSV next to the script. Match trace numbers within one boot only. Missing headers or evicted rows can prevent a match. Client send delay may overlap device read time.

### Check the expert restart

In expert mode, **Pico neu starten** restarts the Pico after confirmation and preserves the active library slot. Export diagnostics first. Counters start over on reboot. Minimum free RAM now includes the display mode, effect ID or animation frame count and RGB cache state.

Start `studio.py` from the new `Privat` folder. Export diagnostics, note the active slot and click **Pico neu starten** next to **USB-Wartung**. First try cancel. Confirming ends the current display. Studio polls status until the Pico returns. Check the startup scene, brightness, slot and new uptime. If the IP changes, reopen expert mode at the new address. Restart is disabled during USB maintenance, library uploads and trials. **USB-Grundversion starten** changes the library slot.

The WLAN test logs `pico_min_mode`, `pico_min_effect`, `pico_min_frames` and `pico_min_cached` for the lowest sample. During a transition the previous scene may still be active.

### Color and timing checks

Studio defaults to **gamma 1.8 and 110% saturation** on RGB panels running Pixelled 1.2.0. Studio corrects the output after layer blending and before global brightness. The preview, saved scenes and MCP snapshots retain their original RGB values. RGBW panels and Pixelled 1.1.0 keep linear output.

1. Check the brightness readout or `test_pico.py` for the active profile. Open **Python** in expert mode. Both optional checks replace the current display and leave the brightness setting, stored scenes and startup selection intact.
2. Load `Privat/Farbkontrolle.py` and select **Programm testen**. Check the eight swatches at a fixed brightness.
3. Turn off live polling, load `Privat/Farbtempo.py` and run it. After about four seconds the panel shows microseconds per 512 pixels. A measures linear composition and B includes the output profile. Both use a scratch buffer at level 9 with the same eight colors. The test alternates the order, warms up for eight rounds and reports medians of 101 samples. Divide B minus A by 1000 for additional milliseconds. This excludes LED transmission and animation rendering.
4. Send **Nachtflug** at **60 FPS**. Check **Status** after a few seconds. Repeat with **Sternschnuppe** and live polling. A 60 FPS frame averages 16.67 ms and DMA can overlap preparation of the next frame.

To opt out, add `COLOR_PROFILE = False` to `plsettings.py` on the Pico and reboot. Remove the line and reboot to restore the default.

### Start with 120 snapshot checks

After the device check, stop the expert server, live polling and automations. Use a 32 × 16 RGB panel on a trusted WLAN with `panel_info`, `panel_status`, `panel_effect`, `panel_animation` and `panel_snapshot` enabled.

```sh
caffeinate -di python3 test_mcp_3h.py --snapshots PICO-IP
```

Allow about two to four minutes. The test switches from snow to six frames at 180 ms each, alternating between 30 and 32 columns across twelve groups. It replaces the current display and leaves the last animation running. Stored motifs and brightness stay unchanged. Each group checks ten replies against all six possible frames and verifies response lengths. Aim for 120/120 without restarts.

In `Pixelled-0.2.1-Snapshots-*.csv`, `minute` is the sample number. Match `trace`, `expected_B` and `received_B` on the Mac with `snap_trace`, `snap_body_B`, `snap_drained_B` and `snap_state` in the subsequent Pico sample. Recovery probes are logged separately. Three consecutive failures stop the test. Export diagnostics JSON before rebooting.

### Large MCP requests on macOS

Pause automation, live polling and the expert server. From Privat, run `python3 test_mcp_gross.py PICO-IP` for read-only checks with `panel_info` and `panel_status`. A full run with `--animation --upload` includes these checks, replaces the display with waves, compares three snapshots and stores two frames in free slot 7. It also requires `panel_animation`, `panel_snapshot`, `panel_store` and `panel_upload`. Finish any partial upload before the test. An occupied slot 7 stops the upload. Slot 8 stays untouched. Omit `--upload` on repeat runs.

Expect acceptance through 6144 bytes including synthetic metadata and two complete HTTP 413 responses at 6145 and 7168 bytes, each followed by a successful status call. Incomplete error responses stop the test before writes. Share only the generated `Pixelled-Groesse-0.2.1-*.json`. Run the long test separately.
