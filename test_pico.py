"""Read-only hardware check for a configured Pixelled device."""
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
    print("Studio", status["studio"], "· Pixelled", status["version"], "· Slot", status["slot"])
    print("Anzeige", status["mode"], "· RAM", status["free"], "Bytes · WLAN", status.get("wifi"))
    print("Ausgabe",status["backend"],"· Viper",status.get("viper"),"· Parallel Mix",status.get("parallel_mix"),
          "· FPS",status.get("fps") if status.get("fps") is not None else "Messung läuft")
    upgrading = (not expected.get("libraryIncluded",True) and status["version"]=="1.1.0"
                 and expected["pixelled"]=="1.2.0")
    if status["studio"] != expected["studio"] or (status["version"] != expected["pixelled"] and not upgrading):
        raise ValueError("Versionsstand weicht vom Testpaket ab.")
    if status["trial"] or status["error"] or not status.get("animations") or not status.get("wifi"):
        raise ValueError("Testlauf, Fehler oder fehlende Funktionen. Status im Studio prüfen.")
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
            print("panel_status OK")
        print("MCP OK ·", len(names), "Werkzeuge")
    if upgrading:
        print("Studio OK. Noch Pixelled 1.1.0 aktiv. Unter Bibliothek Pixelled-1.2.0-Pico-W.zip testen.")
        return
    print("Gerätetest OK. Bitte die Anzeige und die Browser-Anmeldung noch selbst prüfen.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ip", nargs="?", default="192.168.4.1", help="IPv4-Adresse des Pico")
    args = parser.parse_args()
    try:
        keys = [(ROOT / (name+".key")).read_text().strip() for name in ("display","admin")]
        check(studio.Panel(args.ip,*keys))
    except (OSError,ValueError,KeyError,TypeError,IndexError,EOFError,http.client.HTTPException) as exc:
        sys.exit("Prüfung abgebrochen. "+str(exc))
