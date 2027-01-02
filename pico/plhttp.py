"""Small HTTP/1.x subset. Single request, bounded headers/body, no CORS."""
import asyncio
import gc
from pldiag import Diagnostics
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
        self.diag = getattr(app,"diag",None) or Diagnostics()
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
            if path == "/api/diagnostics" and hw.ACCESS!="locked":
                return 200,self.diag.report()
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
                if path == "/admin/diagnostics":
                    return 200,self.diag.report()
                if path == "/admin/status":
                    if self.app.slots.reboot:
                        return 200,{"restarting":True}
                    return 200,self.status()
                if path == "/admin/restart":
                    self.app.admin(path, body)
                    return 200,{"restarting":True}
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

    async def read_header(self, r, trace):
        # A browser can open a speculative connection without sending a
        # request. Only queue connections that have a complete header.
        trace.kind = "idle"
        data = bytearray()
        while True:
            block = await r.read(256)
            if not block:
                return data
            trace.kind = "header"
            data.extend(block)
            # Allow the delimiter to straddle the last legal header byte.
            if data.find(b"\r\n\r\n") >= 0 or len(data) >= 2052:
                return data

    async def discard(self, r, trace):
        # Never allocate the declared size of a rejected request.
        while trace.received < trace.size:
            chunk = await r.read(min(512, trace.size - trace.received))
            if not chunk:
                return "closed"
            trace.received += len(chunk)
        return "ok"

    async def request(self, r, trace, data):
        trace.kind = "header"
        pos = data.find(b"\r\n\r\n")
        if pos > 2048 or (pos < 0 and len(data) >= 2052):
            raise ValueError("Header zu gross")
        if pos < 0:
            raise ValueError("HTTP")
        lines = bytes(data[:pos]).split(b"\r\n")
        method, path, version = lines[0].decode().split(" ")
        if path == "/mcp":
            trace.kind = "mcp"
        elif path == "/":
            trace.kind = "web"
        elif path in ("/api/status","/admin/status"):
            trace.kind = "status"
        elif path in ("/api/diagnostics","/admin/diagnostics"):
            trace.kind = "diagnostics"
        elif path == "/api/challenge":
            trace.kind = "challenge"
        elif path.startswith("/admin/"):
            trace.kind = "admin"
        else:
            trace.kind = "api"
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
        trace.size = size if 0 <= size <= 99999999 else -1
        limit = hw.MCP_BODY if path == "/mcp" and method == "POST" else 4096
        trace.received = len(data) - pos - 4
        del lines
        self.diag.memory("header", trace)
        if size < 0 or size > limit:
            # Reduce resets on close. The outer eight-second deadline still applies.
            trace.drain = "limit"
            if 0 < size <= 12288:
                try:
                    trace.drain = await asyncio.wait_for(self.discard(r, trace), 2)
                except asyncio.TimeoutError:
                    trace.drain = "timeout"
                except OSError:
                    trace.drain = "closed"
            return 413, {"error":"Maximal %d Bytes" % limit, "limit_B":limit}
        if trace.received > size:
            raise ValueError("HTTP-Laenge")
        if trace.received == size:
            body = bytes(data[pos+4:])
        else:
            buf = bytearray(size)
            buf[:trace.received] = data[pos+4:]
            while trace.received < size:
                chunk = await r.read(min(512, size - trace.received))
                if not chunk:
                    trace.fault_phase = "read"
                    trace.error = "short_body"
                    raise ValueError("HTTP-Laenge")
                end = trace.received + len(chunk)
                buf[trace.received:end] = chunk
                trace.received = end
            body = bytes(buf)
            del buf, chunk
        self.diag.memory("body", trace)
        if size >= 2048:
            trace.mark(1)
            gc.collect()
            trace.mark(2)
            self.diag.memory("body_gc", trace)
        trace.mark(3)
        self.diag.current = trace
        try:
            return self.dispatch(method, path, headers, body, True)
        finally:
            self.diag.current = None

    async def serve(self, r, w, trace=None):
        trace = trace or self.diag.begin()
        # Count idle sockets too. Only the bounded header buffers can
        # overlap. Body reads, dispatch and response streams stay serial.
        if self.admitted >= 3:
            trace.code = 503
            trace.error = "busy"
            trace.mark(4)
            w.write(b"HTTP/1.0 503 Busy\r\nRetry-After: 1\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
            await w.drain()
            return
        self.admitted += 1
        self.diag.peak = max(self.diag.peak, self.admitted)
        try:
            trace.mark(1)
            self.diag.memory("pre_gc", trace)
            gc.collect()
            self.diag.memory("post_gc", trace)
            trace.mark(2)
            data = await self.read_header(r, trace)
            if not data:
                return
            trace.kind = "queued"
            trace.mark(0)
            async with self.gate:
                trace.mark(2)
                await self.respond(r, w, trace, data)
        finally:
            self.admitted -= 1

    async def snapshot_reply(self, w, header, result, trace):
        from plmcp import content
        # Freeze the envelope once. Split only server-generated text, never
        # the caller's JSON-RPC id. Count encoded bytes, including modern metadata.
        info = result["result"]
        rgb = info.pop("_rgb")
        msg = content(json.dumps(dict(width=hw.W, height=hw.H, rgb="~")))
        msg.update(info)
        head, tail = json.dumps(msg).split("~")
        start = (b'{"jsonrpc":"2.0","id":' + json.dumps(result["id"]).encode()
                 + b',"result":' + head.encode())
        end = tail.encode() + b"}"
        size = len(start) + 2 * len(rgb) + len(end)
        http = (header + "Content-Type: application/json\r\nContent-Length: %d\r\n\r\n" % size).encode()
        tx = dict(seq=trace.seq, body_B=size, drained_B=0, writes=0, state="writing")
        trace.tx = self.diag.snapshot_tx = tx
        # Use a single application write where possible. Fall back only if
        # allocation fails BEFORE writing any bytes to this connection.
        if hasattr(gc, "mem_free") and gc.mem_free() < 16384:
            gc.collect()
        try:
            packet = b"".join((http, start, binascii.hexlify(rgb), end))
        except MemoryError:
            gc.collect()
            packet = None
        if packet is not None:
            tx["writes"] = 1
            w.write(packet)
            await w.drain()
            tx["drained_B"] = size
        else:
            for i in range(0, len(rgb), 256):
                part = binascii.hexlify(rgb[i:i+256])
                if i == 0:
                    part = http + start + part
                if i + 256 >= len(rgb):
                    part += end
                tx["writes"] += 1
                w.write(part)
                await w.drain()
                tx["drained_B"] += len(part) - (len(http) if i == 0 else 0)
        tx["state"] = "drained"
        self.diag.memory("snapshot", trace)

    async def respond(self, r, w, trace, data):
        try:
            status, result = await self.request(r, trace, data)
        except (ValueError, KeyError, TypeError, SyntaxError, UnicodeError) as e:
            status, result = 400, {"error":str(e)[:150] or "Ungueltige Eingabe"}
        except OSError:
            if trace.phase != 3:
                raise
            status, result = 500, {"error":"Dateizugriff fehlgeschlagen"}
        except MemoryError:
            trace.error = "memory"
            trace.fault_phase = "work" if trace.phase == 3 else "read"
            gc.collect()
            status, result = 503, {"error":"RAM knapp. Erst Panel aus, dann erneut versuchen."}
        except Exception as e:
            status, result = 500, {"error":repr(e)[:150]}
        if status == 200 and trace.kind == "mcp" and result and "error" in result:
            trace.error = "rpc"
        self.diag.memory("work", trace)
        trace.code = status
        trace.mark(4)
        header = "HTTP/1.0 %d %s\r\nConnection: close\r\nCache-Control: no-store\r\nX-Frame-Options: DENY\r\n" % (status, "OK" if status == 200 else "Content Too Large" if status == 413 else "Error")
        if status == 413 or status == 200 and trace.kind not in ("web","challenge"):
            header += "X-Pixelled-Trace: %d\r\n" % trace.seq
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
        elif type(result.get("result")) is dict and "_rgb" in result["result"]:
            await self.snapshot_reply(w, header, result, trace)
            return
        elif type(result.get("result")) is dict and type(result["result"].get("tools")) is tuple:
            # Tool schemas can be much larger than an image. Stream one at a time.
            from plmcp import schema
            info=result["result"]
            w.write((header+"Content-Type: application/json\r\n\r\n").encode())
            w.write(b'{"jsonrpc":"2.0","id":'+json.dumps(result["id"]).encode()+b',"result":{')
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
            head = (header + "Content-Type: application/json\r\nContent-Length: %d\r\n\r\n" % len(payload)).encode()
            if status == 413:
                w.write(head + payload)
            else:
                w.write(head)
                w.write(payload)
        await w.drain()
        self.diag.memory("send", trace)

    async def client(self, r, w):
        try:
            trace = self.diag.begin()
        except MemoryError:
            w.close()
            return
        try:
            await asyncio.wait_for(self.serve(r, w, trace), 8)
        except asyncio.TimeoutError:
            trace.fault_phase = None
            trace.error = "timeout"
        except MemoryError:
            trace.error = "memory"
        except Exception:
            trace.fault_phase = None
            trace.error = "transport"
        finally:
            try:
                self.diag.finish(trace)
            except MemoryError:
                pass
            tx = trace.tx
            if tx is not None and tx["state"] != "drained":
                tx["state"] = "failed"
            try:
                w.close()
                await w.wait_closed()
                if tx is not None and tx["state"] == "drained":
                    tx["state"] = "closed"
            except Exception:
                if tx is not None:
                    tx["state"] = "close_error"
