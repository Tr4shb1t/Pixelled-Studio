"""Local-only management for the Pico MCP endpoint, without an MCP dependency."""
import hashlib
import json
import secrets


def apply(panel, private, body):
    opts = json.loads(body)
    if type(opts) is not dict or set(opts) != {"enabled","tools","rotate"} or type(opts["rotate"]) is not bool:
        raise ValueError("Ungültige Einstellungen")
    status = panel.request("/api/status")
    old = status.get("mcp")
    if old is None:
        raise ValueError("Auf dem Pico fehlen die neuen Studio-Dateien.")
    payload = {"enabled":opts["enabled"], "tools":opts["tools"]}
    if opts["rotate"] or (opts["enabled"] and not old.get("key_id")):
        # Keep the new key locally before submitting its digest. An interrupted
        # update never destroys a working key. Old keys stop working on rotation.
        key = secrets.token_hex(32)
        digest = hashlib.sha256(key.encode("ascii")).hexdigest()
        path = private / ("mcp-" + digest[:16] + ".key")
        with path.open("x", encoding="ascii") as f:
            f.write(key)
        payload["digest"] = digest
    return panel.sign("/admin/mcp",json.dumps(payload).encode())


def access(panel, private):
    settings = panel.request("/api/status").get("mcp",{})
    kid = settings.get("key_id","")
    if not settings.get("enabled") or len(kid)!=16 or any(c not in "0123456789abcdef" for c in kid):
        raise ValueError("Zuerst MCP aktivieren und speichern.")
    path = private / ("mcp-" + kid + ".key")
    if not path.is_file():
        raise ValueError("Schlüssel auf diesem PC nicht vorhanden. Neuen Schlüssel erzeugen.")
    key = path.read_text(encoding="ascii").strip()
    if len(key)!=64 or hashlib.sha256(key.encode("ascii")).hexdigest()[:16] != kid:
        raise ValueError("Lokaler Schlüssel passt nicht zum Panel.")
    return key


def test(panel, private):
    """Read-only connectivity check. Never draws or changes a setting."""
    key = access(panel, private)
    init = panel.rpc(key,1,"initialize",{"protocolVersion":"2025-11-25","capabilities":{},
                     "clientInfo":{"name":"Pixelled-Studio","version":"0.2.0"}})
    version = init["protocolVersion"]
    panel.rpc(key,None,"notifications/initialized",{},version)
    tools = panel.rpc(key,2,"tools/list",{},version)["tools"]
    return {"protocol":version,"names":[t["name"] for t in tools]}
