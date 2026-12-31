"""Run from a disposable directory with the Studio modules in studio/.
Use MicroPython 1.29.0 Unix or CPython. Never contacts a physical device.
Pass 'baseline' for the original 0.1.2 build.
"""
import sys
import asyncio
import json
import hashlib
import binascii
sys.path.insert(0, "studio")
from plhttp import Http
from plmcp import TOOLS

TOKEN = 'ab' * 32  # dummy fixture
class App:
    display = None
    def status(self):
        return dict(studio="0.1.2", mode="demo")

def request(op, params=None, auth=TOKEN):
    body = b""
    if op != "GET":
        obj = dict(jsonrpc="2.0", method=op, params=params or {})
        if op != "notifications/initialized":
            obj["id"] = 1
        body = json.dumps(obj).encode()
    return (("%s /mcp HTTP/1.1\r\nAuthorization: Bearer %s\r\nContent-Type: application/json\r\nContent-Length: %d\r\n\r\n" %
                ("POST" if body else "GET", auth, len(body))).encode() + body)

class Link:
    def __init__(self, data, hold=False):
        self.data = data
        self.out = b""
        self.ready = asyncio.Event()
        self.gate = asyncio.Event()
        self.closed = False
        if not hold:
            self.gate.set()
    async def read(self, n):
        block, self.data = self.data[:n], self.data[n:]
        return block
    async def readexactly(self,n):
        return await self.read(n)
    def write(self, data):
        self.out += data
    async def drain(self):
        self.ready.set()
        await self.gate.wait()
    def close(self):
        self.closed = True
    async def wait_closed(self):
        pass
    def status(self):
        return int(self.out.split(b" ")[1])
    def result(self):
        return json.loads(self.out.split(b"\r\n\r\n",1)[1])["result"]

async def pause():
    if hasattr(asyncio,"sleep_ms"):
        await asyncio.sleep_ms(5)
    else:
        await asyncio.sleep(0.005)

async def main():
    old = "baseline" in sys.argv
    server = Http(App(), '01'*32, '02'*32)
    digest = binascii.hexlify(hashlib.sha256(TOKEN.encode()).digest()).decode()
    server.mcp.configure(dict(enabled=True, tools=list(TOOLS), digest=digest), False)
    async def one(data, expected):
        link = Link(data)
        await server.client(link,link)
        assert link.closed and link.status() == expected
        return link
    await one(request("initialize",dict(protocolVersion="2025-11-25")),200)
    await one(request("notifications/initialized"),202)
    for first, second in [("GET","tools/list"),("tools/list","GET")]:
        a=Link(request(first),True)
        b=Link(request(second))
        t=asyncio.create_task(server.client(a,a))
        await a.ready.wait()
        u=asyncio.create_task(server.client(b,b))
        await pause()
        if not old:
            assert not b.out and server.admitted == 2
        a.gate.set()
        await t
        await u
        print(first,a.status(),second,b.status())
        assert a.closed and b.closed
        assert a.status()==(405 if first=="GET" else 200)
        if old:
            assert b.status()==503
        else:
            assert b.status()==(405 if second=="GET" else 200)
            listing = a if first=="tools/list" else b
            assert len(listing.result()["tools"])==len(TOOLS)
    if old:
        return
    # Hold a full response, enqueue two tasks and force the admission limit.
    a=Link(request("GET"),True)
    b=Link(request("tools/list"))
    c=Link(request("ping"))
    t=asyncio.create_task(server.client(a,a))
    await a.ready.wait()
    u=asyncio.create_task(server.serve(b,b))
    v=asyncio.create_task(server.serve(c,c))
    await pause()
    assert server.admitted==3
    await one(request("GET"),503)
    u.cancel()
    try:
        await u
    except asyncio.CancelledError:
        pass
    assert server.admitted==2 and not b.out
    a.gate.set()
    await t
    await v
    assert c.status()==200 and server.admitted==0
    # Timing out the lock holder also must release the gate.
    a=Link(request("ping"),True)
    try:
        await asyncio.wait_for(server.serve(a,a),0.05)
    except asyncio.TimeoutError:
        pass
    assert server.admitted==0
    await one(request("tools/list",auth="03"*32),401)
    await one(request("GET").replace(b"Content-Type:",b"Origin: http://example.test\r\nContent-Type:"),403)
    await one(b"GET /api/status HTTP/1.0\r\n\r\n",401)
    status=await one(request("tools/call",dict(name="panel_status",arguments={})),200)
    assert json.loads(status.result()["content"][0]["text"])["studio"]=="0.1.2"
    assert not server.gate.locked() and server.admitted==0
    print("Queue, overflow, cancellation, timeout, auth, origin and panel_status OK")

asyncio.run(main())
