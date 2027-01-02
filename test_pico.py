"""Read-only hardware check. The optional --ebenen demo replaces the current display."""
import sys
import argparse
import time
import gzip
import json
import http.client
from pathlib import Path
import studio
import mcp_local

ROOT = Path(__file__).resolve().parent


def check(panel, private=ROOT):
    expected = json.loads((private/"versions.json").read_bytes())
    start = time.monotonic()
    status = panel.request("/api/status")
    print("Expertenzugang OK ·", round((time.monotonic()-start)*1000), "ms")
    print("Studio", status["studio"], status.get("build") or "", "· Pixelled", status["version"], "· Slot", status["slot"])
    print("Anzeige", status["mode"], "· RAM", status["free"], "Bytes · WLAN", status.get("wifi"))
    print("Ausgabe",status["backend"],"· Viper",status.get("viper"),"· Parallel Mix",status.get("parallel_mix"),
          "· FPS",status.get("fps") if status.get("fps") is not None else "Messung läuft")
    if status.get("color_profile"):
        print("Farbprofil", "Gamma 1,8 · Sättigung 110 %" if status["color_profile"]=="gamma18-sat110"
              else status["color_profile"])
    upgrading = (not expected.get("libraryIncluded",True) and status["version"]=="1.1.0"
                 and expected["pixelled"]=="1.2.0")
    if status["studio"] != expected["studio"] or (status["version"] != expected["pixelled"] and not upgrading):
        raise ValueError("Versionsstand weicht vom Testpaket ab.")
    if status["trial"] or status["error"] or not status.get("animations") or not status.get("wifi"):
        raise ValueError("Testlauf, Fehler oder fehlende Funktionen. Status im Studio prüfen.")
    if expected["studio"] == "0.2.1":
        if status.get("build") != expected.get("build") or status.get("color_profile") not in ("gamma18-sat110","linear"):
            raise ValueError("Studio 0.2.1 fehlt. main.py und studio/ auf dem Pico prüfen und neu starten.")
        if type(status.get("can_restart")) is not bool:
            raise ValueError("Neustartfunktion fehlt. studio/ prüfen.")
        print("Neustart im Expertenmodus", "verfügbar" if status["can_restart"] else "gesperrt")
        if status["wifi"].get("mode") == "station" and status["wifi"].get("pm_none") is not True:
            raise ValueError("PM_NONE im WLAN nicht bestätigt. plwifi.mpy und Startausgabe prüfen.")
        diag = panel.request("/api/diagnostics")
        if diag.get("schema") != 1 or "uptime_s" not in status or not diag.get("ready"):
            raise ValueError("Pico-Diagnose unvollständig.")
        if ("min_mode" not in diag or "snapshot_tx" not in diag or "early_gc" not in diag or diag.get("mcp_limit_B")!=6144 or "post_gc" not in diag.get("ram_min_B",{})):
            raise ValueError("Diagnose fehlt. studio/ vollständig übertragen.")
        print("Diagnose OK · Laufzeit", diag["uptime_s"], "s · RAM-Minimum",
              diag["min_free_B"], "Bytes · Fehler", diag["errors"], "· ab 1 s", diag["slow_1s"])
        if diag.get("min_mode"):
            print("Anzeige beim RAM-Minimum", diag["min_mode"], diag.get("min_effect") or "",
                  ("· %d Bilder · Cache %s" % (diag["min_frames"],diag["min_cached"])) if diag.get("min_frames") else "")
    conn = http.client.HTTPConnection(panel.address,panel.port,timeout=12)
    try:
        conn.request("GET","/",headers={"Accept-Encoding":"gzip"})
        response = conn.getresponse()
        if response.status != 200 or response.getheader("Content-Encoding") != "gzip":
            raise ValueError("Studio-Webseite nicht verfügbar.")
        if gzip.decompress(response.read(256000)) != (private/"web"/"studio.html").read_bytes():
            raise ValueError("studio.gz stimmt nicht mit der erzeugten Oberfläche überein.")
        print("Weboberfläche OK · Inhalt stimmt mit dem Update überein")
    finally:
        conn.close()
    mcp = status.get("mcp")
    if not mcp or mcp.get("invalid"):
        raise ValueError("MCP-Modul fehlt oder Konfiguration ist ungültig.")
    if not mcp.get("extended"):
        raise ValueError("MCP-Erweiterung fehlt. Den kompletten Ordner studio auf dem Pico prüfen.")
    print("MCP-Erweiterung erkannt")
    if not mcp.get("enabled"):
        print("MCP ist deaktiviert. Kein Werkzeugtest.")
    else:
        kid = mcp.get("key_id","")
        if len(kid) != 16 or not (private / ("mcp-"+kid+".key")).is_file():
            raise ValueError("Aktuellen mcp-*.key aus deiner Sicherung nach Privat kopieren.")
        result = mcp_local.test(panel,private)
        names = result["names"]
        if not names or sorted(names) != sorted(mcp["tools"]):
            raise ValueError("MCP-Werkzeuge stimmen nicht mit der Freigabe überein.")
        if "panel_status" in names:
            rpc = panel.rpc(mcp_local.access(panel,private),3,"tools/call",
                            {"name":"panel_status","arguments":{}},result["protocol"])
            data = {} if rpc.get("isError") else json.loads(rpc["content"][0]["text"])
            if data.get("studio")!=expected["studio"] or not all(k in data for k in ("viper","parallel_mix","fps","frame_ms")):
                raise ValueError("MCP-Status stimmt nicht überein.")
            if expected.get("build") and data.get("build") != expected["build"]:
                raise ValueError("MCP-Build abweichend. plmcp.mpy prüfen.")
            print("panel_status OK")
        if "panel_diagnostics" in names:
            rpc = panel.rpc(mcp_local.access(panel,private),4,"tools/call",
                            {"name":"panel_diagnostics","arguments":{}},result["protocol"])
            if rpc.get("isError") or json.loads(rpc["content"][0]["text"]).get("schema") != 1:
                raise ValueError("MCP-Diagnose unvollständig.")
            print("panel_diagnostics OK")
        print("MCP OK ·", len(names), "Werkzeuge")
    if upgrading:
        print("Studio OK. Noch Pixelled 1.1.0 aktiv. Unter Bibliothek Pixelled-1.2.0-Pico-W.zip testen.")
        return
    print("Gerätetest OK. Bitte die Anzeige und die Browser-Anmeldung noch selbst prüfen.")


def layers_demo(panel, private=ROOT):
    """Opt-in visual check. No flash writes, no need to run an LLM."""
    result = mcp_local.test(panel,private)
    needed = ["panel_info","panel_clock","panel_ticker","panel_sprite"]
    missing = [n for n in needed if n not in result["names"]]
    if missing:
        raise ValueError("Im Expertenmodus freigeben und speichern – "+", ".join(missing))
    key = mcp_local.access(panel,private)

    def invoke(index, **args):
        tool = needed[index]
        resp = panel.rpc(key,10+index,"tools/call",{"name":tool,"arguments":args},result["protocol"])
        text = resp["content"][0]["text"]
        if resp.get("isError"):
            raise ValueError(tool+" – "+text)
        return text

    size = json.loads(invoke(0))
    if size["width"] < 19 or size["height"] < 15:
        raise ValueError("Die Demo braucht mindestens 19 × 15 Pixel.")
    invoke(1,time=time.strftime("%H:%M:%S"),x=(size["width"]-19)//2,color="6DE7DA")
    invoke(2,layer=2,text="PIXELLED STUDIO 0.2.1",y=size["height"]-5,color="FF7543",ms=95)
    invoke(3,layer=3,rows=[".Y.","YYY",".Y."],palette={"Y":"FFDB68"},y=6,ms=90)
    print("Demo läuft · Uhr, gelber Stern und Lauftext. Zum Beenden eine andere Anzeige senden.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ip", nargs="?", default="192.168.4.1", help="IPv4-Adresse des Pico")
    parser.add_argument("--ebenen",action="store_true",help="Nach dem Test die Anzeige durch Uhr, Stern und Lauftext ersetzen.")
    args = parser.parse_args()
    try:
        keys = [(ROOT / (name+".key")).read_text().strip() for name in ("display","admin")]
        panel = studio.Panel(args.ip,*keys)
        check(panel)
        if args.ebenen:
            layers_demo(panel)
    except (OSError,ValueError,KeyError,TypeError,IndexError,EOFError,http.client.HTTPException) as exc:
        sys.exit("Prüfung abgebrochen. "+str(exc))
