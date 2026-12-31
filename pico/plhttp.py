"""Small HTTP/1.x subset. Single request, bounded headers/body, no CORS."""
import asyncio
import gc
import plhw as hw
from pldisplay import ticks_ms,ticks_diff
import os
import binascii
import hashlib
import json

def hx(b):
    return binascii.hexlify(b).decode()


def same(a, b):
    if len(a) != len(b):
        return False
    diff = 0
    for i in range(len(a)):
        diff |= a[i] ^ b[i]
    return not diff


def mac(secret, nonce, path, body):
    # RFC 2104 HMAC-SHA256 with a fixed 32-byte random key.
    key = binascii.unhexlify(secret) + bytes(32)
    inner = hashlib.sha256(bytes(x ^ 54 for x in key))
    inner.update((nonce + "\n" + path + "\n").encode())
    inner.update(body)
    outer = hashlib.sha256(bytes(x ^ 92 for x in key))
    outer.update(inner.digest())
    return binascii.hexlify(outer.digest())


class Http:
    def __init__(self, app, token, admin):
        if len(token) != 64 or len(admin) != 64 or token == admin:
            raise ValueError("Einrichtung und Schluessel pruefen")
        self.token = b"Bearer " + token.encode()
        self.sessions = []
        self.admin = admin
        self.nonce = None
        self.app = app
        self.mcp = None
        gc.collect()
        try:
            from plmcp import MCP
            self.mcp = MCP(app)
        except (ImportError, MemoryError, ValueError):
            print("plmcp unavailable. Check module, MPY version and RAM. MCP disabled.")
        self.gate = asyncio.Lock()
        self.admitted = 0

    def status(self):
        result = self.app.status()
        if self.mcp:
            result["mcp"] = self.mcp.status()
        return result

    def expire(self, now):
        while self.sessions and not 0 <= ticks_diff(now,self.sessions[0][1]) < 43200000:
            self.sessions.pop(0)

    def dispatch(self, method, path, headers, body, stream=False):
        if path == "/mcp":
            if self.mcp is None:
                return 404, {"error":"MCP unavailable"}
            return self.mcp.http(method, headers, body, same, stream)
        auth=headers.get(b"authorization", b"")
        master=same(auth,self.token)
        now=ticks_ms()
        self.expire(now)
        session=auth.startswith(b"Bearer ") and any(same(auth[7:],s[0]) for s in self.sessions)
        user=(hw.ACCESS=="pass" and len(auth)==71 and auth[:7]==b"Bearer " and
              same(binascii.hexlify(hashlib.sha256(auth[7:]).digest()),hw.USERHASH.encode()))
        if path=="/api/session" and method=="POST":
            if not user or hw.ACCESS!="pass":
                return 401, {"error":"Passwort erforderlich"}
            # Ephemeral, per-device random token. At most four remembered browsers.
            token=hx(os.urandom(32))
            self.sessions=self.sessions[-3:]+[(token.encode(),now)]
            return 200, {"session":token}
        if path=="/api/logout" and method=="POST" and session:
            self.sessions=[s for s in self.sessions if not same(auth[7:],s[0])]
            return 200, {"ok":True}
        if session and hw.ACCESS=="pass":
            user=True
        if path.startswith("/admin/") or path=="/api/challenge":
            user=False
        if not master and not user:
            return 401, {"error":"Anzeigeschluessel pruefen"}
        if method == "GET":
            if path == "/api/status" and hw.ACCESS!="locked":
                return 200, self.status()
            if path == "/api/challenge":
                self.created=ticks_ms()
                self.nonce = hx(os.urandom(24))
                return 200, {"nonce":self.nonce}
        if method == "POST":
            if hw.ACCESS=="locked" and path.startswith("/api/"):
                return 403, {"error":"Nur Expertenmodus"}
            if path == "/api/start":
                d=self.app.display
                if self.app.slots.pending or self.app.slots.reboot or d.code or d.callback or not d.raw:
                    return 403, {"error":"Nur normale LED-Inhalte"}
                d.save()
                return 200,self.status()
            if path == "/api/brightness":
                self.app.display.brightness(json.loads(body))
                return 200, self.status()
            if path == "/api/scene":
                self.app.display.scene(json.loads(body))
                return 200, self.status()
            if path.startswith("/admin/"):
                nonce = self.nonce
                self.nonce = None
                if not nonce or not 0<=ticks_diff(ticks_ms(),self.created)<=30000 or not same(headers.get(b"x-signature", b""),
                                          mac(self.admin, nonce, path, body)):
                    return 403, {"error":"Signatur ungueltig"}
                if path == "/admin/status":
                    return 200,self.status()
                if path == "/admin/scene":
                    self.app.display.scene(json.loads(body))
                elif path == "/admin/brightness":
                    self.app.display.brightness(json.loads(body))
                elif path == "/admin/mcp":
                    if not self.mcp or self.app.slots.pending or self.app.slots.reboot:
                        raise ValueError("MCP nicht verfuegbar oder Update aktiv")
                    self.mcp.configure(json.loads(body))
                else:
                    self.app.admin(path, body)
                return 200, self.status()
        return 404, {"error":"Route unbekannt"}

    async def request(self, r):
        data = bytearray()
        while True:
            block = await r.read(256)
            if not block:
                raise ValueError("HTTP")
            data.extend(block)
            pos = data.find(b"\r\n\r\n")
            if pos > 2048 or (pos < 0 and len(data) > 2048):
                raise ValueError("Header zu gross")
            if pos >= 0:
                break
        lines = bytes(data[:pos]).split(b"\r\n")
        method, path, version = lines[0].decode().split(" ")
        headers = {}
        for line in lines[1:]:
            name, value = line.split(b":", 1)
            key = name.lower()
            if key in headers or key == b"transfer-encoding":
                raise ValueError("HTTP-Header")
            if key in (b"authorization", b"content-length", b"x-signature",
                       b"content-type", b"origin", b"mcp-protocol-version", b"mcp-method", b"mcp-name"):
                headers[key] = value.strip()
        if path == "/" and method == "GET":
            return 200, None
        size = int(headers.get(b"content-length", b"0"))
        if size < 0 or size > 4096:
            return 413, {"error":"Maximal 4096 Bytes"}
        body = bytes(data[pos+4:])
        del data, lines
        if len(body) > size:
            raise ValueError("HTTP-Laenge")
        if size > len(body):
            body += await r.readexactly(size-len(body))
        return self.dispatch(method, path, headers, body, True)

    async def serve(self, r, w):
        # MCP clients can issue GET and tools/list together. Keep only one
        # active parser/response in RAM, with space for two waiting sockets.
        if self.admitted >= 3:
            w.write(b"HTTP/1.0 503 Busy\r\nRetry-After: 1\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
            await w.drain()
            return
        self.admitted += 1
        try:
            async with self.gate:
                await self.respond(r, w)
        finally:
            self.admitted -= 1

    async def respond(self, r, w):
        gc.collect()
        try:
            status, result = await self.request(r)
        except (ValueError, KeyError, TypeError, SyntaxError, UnicodeError) as e:
            status, result = 400, {"error":str(e)[:150] or "Ungueltige Eingabe"}
        except MemoryError:
            gc.collect()
            status, result = 503, {"error":"RAM knapp. Erst Panel aus, dann erneut versuchen."}
        except Exception as e:
            status, result = 500, {"error":repr(e)[:150]}
        header = "HTTP/1.0 %d %s\r\nConnection: close\r\nCache-Control: no-store\r\nX-Frame-Options: DENY\r\n" % (status, "OK" if status == 200 else "Error")
        if status == 405:
            header += "Allow: POST\r\n"
        if status == 401:
            header += 'WWW-Authenticate: Bearer realm="Pixelled"\r\n'
        if status == 202:
            w.write(b"HTTP/1.0 202 Accepted\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
        elif result is None:
            w.write((header + "Content-Type: text/html; charset=utf-8\r\nContent-Encoding: gzip\r\nContent-Length: %d\r\n\r\n" % os.stat("studio.gz")[6]).encode())
            with open("studio.gz", "rb") as f:
                while True:
                    block = f.read(1024)
                    if not block:
                        break
                    w.write(block)
                    await w.drain()
        elif (type(result.get("result")) is dict and
              (type(result["result"].get("tools")) is tuple or "_rgb" in result["result"])):
            # Close-delimited HTTP/1.0. Stream large results, keeping any
            # protocol-specific metadata in the same JSON-RPC response.
            from plmcp import schema,content
            info=result["result"]
            w.write((header+"Content-Type: application/json\r\n\r\n").encode())
            w.write(b'{"jsonrpc":"2.0","id":'+json.dumps(result["id"]).encode()+b',"result":{')
            if "_rgb" in info:
                rgb=info.pop("_rgb")
                # Only digits and hex go inside the escaped text. The template
                # is independent of the client-controlled RPC id.
                msg=content(json.dumps(dict(width=hw.W,height=hw.H,rgb="~")))
                head,tail=json.dumps(msg)[1:-1].split("~")
                w.write(head.encode())
                for i in range(0,len(rgb),256):
                    w.write(binascii.hexlify(rgb[i:i+256]))
                    await w.drain()
                w.write(tail.encode())
            else:
                w.write(b'"tools":[')
                for i,name in enumerate(info.pop("tools")):
                    if i:
                        w.write(b",")
                    w.write(json.dumps(schema(name)).encode())
                    await w.drain()
                w.write(b"]")
            if info:
                w.write(b","+json.dumps(info).encode()[1:-1])
            w.write(b"}}")
        else:
            payload = json.dumps(result).encode()
            w.write((header + "Content-Type: application/json\r\nContent-Length: %d\r\n\r\n" % len(payload)).encode())
            w.write(payload)
        await w.drain()

    async def client(self, r, w):
        try:
            await asyncio.wait_for(self.serve(r, w), 8)
        except Exception:
            pass
        finally:
            w.close()
            try:
                await w.wait_closed()
            except Exception:
                pass
