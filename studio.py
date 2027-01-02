"""Localhost-only admin workstation. Python 3.10+, standard library."""
import argparse

import hashlib
import hmac
import http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Lock
import io
import ipaddress
import json
from pathlib import Path
import time
import webbrowser
import zipfile
import mcp_local

ROOT = Path(__file__).resolve().parent
PRIVATE = ROOT
HOST = "127.0.0.1:8765"
MCP_START_DELAY = 0.040
MODULES = "__init__ _fast _native _ops _output _pio core fonts graphics matrix stripe".split()


def package(data):
    # No extraction of archive paths. Select one complete, unambiguous prefix.
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        names = z.namelist()
        if len(names) > 1024 or len(names) != len(set(names)):
            raise ValueError("Zu viele oder doppelte ZIP-Einträge")
        for ext in (".mpy", ".py"):
            roots = [n[:-len("__init__"+ext)] for n in names
                     if ("/"+n).endswith("/pixelled/__init__"+ext) or n == "__init__"+ext]
            if not roots:
                continue
            if len(roots) != 1:
                raise ValueError("Mehrere Pixelled-Pakete im ZIP")
            root = roots[0]
            expected = {x + ext for x in MODULES}
            actual = {n[len(root):] for n in names if n.startswith(root) and n.endswith((".mpy",".py"))}
            legacy = actual == expected - {"_native" + ext}
            if legacy and z.getinfo(root+"__init__"+ext).file_size <= 4096 and b"1.1.0" in z.read(root+"__init__"+ext):
                expected = actual
            if actual != expected:
                raise ValueError("Pixelled 1.2.0 inklusive _native oder vollständiges 1.1.0-Paket erforderlich")
            files = {}
            total = 0
            for name in sorted(expected):
                meta = z.getinfo(root+name)
                total += meta.file_size
                if not 0 < meta.file_size <= 49152 or total > 160000:
                    raise ValueError("Paket zu groß")
                value = z.read(meta)
                if ext == ".mpy" and (value[:2] != b"M\x06" or (name in ("_fast.mpy", "_native.mpy") and value[2] != 19)):
                    raise ValueError("Erwarte RP2040-MPY für MicroPython 1.29.0")
                files[name] = value
            return files
    raise ValueError("Kein Pixelled-Paket gefunden")


class PicoConnection(http.client.HTTPConnection):
    """Send the small, in-memory HTTP request to the Pico in a single write."""
    def request(self, method, url, body=None, headers=None):
        if body is not None and not isinstance(body, (bytes, bytearray)):
            raise TypeError("Expected a byte buffer")
        # Keep http.client's validation and wire format. It would otherwise
        # send the headers and body separately even for a short MCP call.
        self._parts = []
        try:
            super().request(method, url, body, headers or {})
            message = b"".join(self._parts)
        finally:
            self._parts = None
        if url == "/mcp" and self.sock is None:
            # Give the Pico a chance to accept before the first write.
            # With a 40 ms pause all 20 status calls on the tested Pico W
            # hotspot took under 150 ms including the pause.
            self.connect()
            time.sleep(MCP_START_DELAY)
        super().send(message)

    def send(self, data):
        if getattr(self, "_parts", None) is None:
            return super().send(data)
        self._parts.append(data)


class Panel:
    def __init__(self, address, token, admin=None, port=80):
        self.address = str(ipaddress.IPv4Address(address))
        self.port = port
        self.token, self.admin = token, admin

    def request(self, path, data=None, signature=None, *, timeout=12):
        if signature is None and self.admin and path in ("/api/status","/api/scene","/api/brightness","/api/diagnostics"):
            return self.sign("/admin/"+path.rsplit("/",1)[1],data or b"",timeout=timeout)
        headers = {"Authorization":"Bearer " + self.token}
        if signature:
            headers["X-Signature"] = signature
        conn = PicoConnection(self.address, self.port, timeout=timeout)
        try:
            conn.request("GET" if data is None else "POST", path, data, headers)
            r = conn.getresponse()
            raw = r.read(4097)
            if r.status != 200:
                raise ValueError(json.loads(raw).get("error") if raw else f"HTTP {r.status}")
            return json.loads(raw)
        finally:
            conn.close()

    def rpc(self, key, rid, method, params, version=None):
        headers = {"Authorization":"Bearer "+key, "Content-Type":"application/json",
                   "Accept":"application/json, text/event-stream"}
        if version:
            headers["MCP-Protocol-Version"] = version
        body = {"jsonrpc":"2.0", "method":method, "params":params}
        if rid is not None:
            body["id"] = rid
        conn = PicoConnection(self.address,self.port,timeout=10)
        try:
            conn.request("POST","/mcp",json.dumps(body,separators=(",",":")).encode(),headers)
            res = conn.getresponse()
            limit = 32768 if method=="tools/list" else 8192
            raw = res.read(limit+1)
            if rid is None and res.status == 202:
                return None
            if res.status != 200 or len(raw)>limit:
                raise ValueError(f"MCP-Antwort HTTP {res.status}")
            reply = json.loads(raw)
            if reply.get("id") != rid or "result" not in reply:
                raise ValueError("Ungültige MCP-Antwort")
            return reply["result"]
        finally:
            conn.close()

    def sign(self, path, data=b"", *, timeout=12):
        if not self.admin:
            raise PermissionError("Kein Admin-Schlüssel")
        nonce = self.request("/api/challenge", timeout=timeout)["nonce"]
        msg = (nonce+"\n"+path+"\n").encode() + data
        sig = hmac.new(bytes.fromhex(self.admin), msg, hashlib.sha256).hexdigest()
        return self.request(path, data, sig, timeout=timeout)

    def upload(self, data):
        files = package(data)
        manifest = {n:[len(b),hashlib.sha256(b).hexdigest()] for n,b in files.items()}
        status = self.sign("/admin/begin", json.dumps(manifest).encode())
        # On constrained boards the HTTP parser may need several copies of a block.
        chunk = 1024 if (status.get("free") or 0) < 32768 else 3072
        for name, value in files.items():
            for i in range(0,len(value),chunk):
                self.sign(f"/admin/chunk/{name}/{i}", value[i:i+chunk])
        self.sign("/admin/launch")
        return {"restarting":True}


class HTTPServer(ThreadingHTTPServer):
    # Browsers may open an idle socket before sending a request on another.
    # Accept both, but serialize complete Pico operations (one active nonce).
    def __init__(self, *args, **kwargs):
        self.panel_lock = Lock()
        super().__init__(*args, **kwargs)


class Handler(BaseHTTPRequestHandler):
    timeout = 10

    def reply(self, body, status=200, typ="application/json"):
        self.send_response(status)
        self.send_header("Content-Type", typ)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.headers.get("Host") != HOST:
            return self.send_error(403)
        if self.path == "/":
            html = (ROOT / "web/studio.html").read_bytes()
            return self.reply(html.replace(b'data-admin="0"', b'data-admin="1"', 1), typ="text/html; charset=utf-8")
        if self.path in ("/api/status","/api/diagnostics") and self.headers.get("X-Studio") == "1":
            return self.proxy(None)
        self.send_error(404)

    def do_POST(self):
        if (self.headers.get("Host") != HOST or self.headers.get("Origin") != "http://"+HOST
                or self.headers.get("X-Studio") != "1"):
            return self.send_error(403)
        n = self.headers.get("Content-Length","")
        if not n.isdecimal() or len(n)>8 or int(n) > (4000000 if self.path=="/admin/zip" else 4096):
            return self.send_error(413)
        self.proxy(self.rfile.read(int(n)))

    def proxy(self, body):
        live = body is None and self.headers.get("X-Studio-Live") == "1"
        # Skip a background sample during a long operation (e.g. OTA).
        if not self.server.panel_lock.acquire(timeout=0 if live else 5):
            return self.reply(b'{"error":"Pico beschaeftigt"}', 503)
        try:
            result = self.forward(body, live)
        except Exception as e:
            result, status = {"error":str(e)[:200]}, 400
        else:
            status = 200
        finally:
            self.server.panel_lock.release()
        if result is None:
            return self.send_error(404)
        try:
            self.reply(json.dumps(result).encode(), status)
        except (BrokenPipeError, ConnectionResetError):
            pass  # The tab was closed or the read was cancelled.

    def forward(self, body, live):
        panel = self.server.panel
        if live and self.path=="/api/status":
            # One deadline per leg of the signed status request.
            result = panel.request("/api/status", timeout=1.5)
        elif self.path in ("/api/status","/api/scene","/api/brightness","/api/diagnostics"):
            result = panel.request(self.path,body)
        elif self.path == "/admin/mcp" and body is not None:
            result = mcp_local.apply(panel,PRIVATE,body)
        elif self.path == "/local/mcp-key" and body is not None:
            result = {"token":mcp_local.access(panel,PRIVATE)}
        elif self.path == "/local/mcp-test" and body is not None:
            result = mcp_local.test(panel,PRIVATE)
        elif self.path == "/admin/zip":
            result = panel.upload(body)
        elif self.path in ("/admin/run","/admin/limit","/admin/save","/admin/clear","/admin/confirm","/admin/fallback","/admin/maintenance","/admin/restart"):
            result = panel.sign(self.path,body)
            if self.path == "/admin/fallback":
                result = {"restarting":True}
        else:
            return None
        if "studio" in result:
            result["mcp_url"] = "http://" + panel.address + "/mcp"
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", help="IPv4-Adresse des Pico W")
    args = parser.parse_args()
    panel = Panel(args.command, (PRIVATE/"display.key").read_text().strip(),
                  (PRIVATE/"admin.key").read_text().strip())
    with HTTPServer(("127.0.0.1",8765), Handler) as server:
        server.panel = panel
        print("Studio für",panel.address,"unter http://"+HOST, "• Ende mit Strg+C")
        webbrowser.open("http://"+HOST)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
