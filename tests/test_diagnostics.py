"""Loopback HTTP, permissions, privacy, trace accounting and macOS ping fixtures."""
import asyncio
import hashlib
import http.client
import json
import os
import sys
import tempfile
import unittest
from unittest.mock import patch
import pixelled
from studio import Panel, ROOT
sys.path.insert(0,str(ROOT / "pico"))
from plapp import App
from pldiag import Diagnostics
from plhttp import Http
from plmcp import TOOLS
from plstore import Slots
from tools import test_mcp_3h_diagnose as mac


class Metrics(unittest.TestCase):
    def test_time_and_capacity(self):
        with patch("pldiag.ticks_ms",return_value=0) as clock:
            d=Diagnostics()
            for i in range(25):
                trace=d.begin()
                for j,dt in enumerate((5,6,40,25)):
                    clock.return_value+=dt
                    trace.mark(j+1)
                clock.return_value+=1200 if i==0 else 4
                trace.kind="panel_animation"
                trace.code=413 if i else 200
                d.finish(trace)
            self.assertEqual(d.worst[4:10],(1276,5,6,40,25,1200))
            self.assertEqual(d.history[-1][4],80)
            self.assertEqual((d.fail,d.slow,d.count),(24,1,25))
            self.assertEqual((len(d.history),len(d.events)),(10,10))
            self.assertLess(len(json.dumps(d.report())),4096)

    def test_wifi_wrap(self):
        with patch("pldiag.ticks_ms",return_value=65000), \
             patch("pldiag.ticks_diff",lambda a,b:(a-b+32768)%65536-32768), \
             patch("pldiag.ticks_add",lambda a,b:(a+b)%65536):
            d=Diagnostics()
            radio=lambda:dict(mode="ap",clients=2,ssid="hidden")
            d.tick(65001,True,radio)
            d.tick(5600,False,radio)
            d.tick(5601,False,radio)
            d.tick(5602,True,radio)
            self.assertEqual((d.down,d.seconds,d.clients),(1,6,2))
            self.assertNotIn("hidden",json.dumps(d.report()))

    def test_duplicates(self):
        raw=b"".join(("64 bytes from test: icmp_seq=%d ttl=255 time=%.3f ms%s\n"%
                   (n,35+offset," (DUP!)" if offset else "")).encode()
                   for n in range(12) for offset in range(4 if n<11 else 2))
        first,extra=mac.parse_ping(raw+b"13 packets transmitted, 12 packets received, +34 duplicates")
        self.assertEqual((first,extra),([35.0]*12,34))

    def test_ping_only(self):
        with patch.object(mac.sys,"platform","darwin"),patch.object(mac.sys,"argv",["test","--ping","192.168.88.44"]), \
             patch.object(mac,"route",return_value=("en0","active","192.168.88.14")), \
             patch.object(mac,"wifi_device",return_value="en0"),patch.object(mac,"arp_sample",return_value="sample"), \
             patch.object(mac,"gateway_for",return_value="192.168.88.1"),patch.object(mac,"HOST",None), \
             patch.object(mac,"ping",side_effect=[("12/12",35.0,34),("12/12",4.0,0)]) as ping, \
             patch.object(mac,"read_key",side_effect=AssertionError):
            self.assertEqual(mac.main(),0)
            self.assertEqual(ping.call_count,2)


class Server(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(os.chdir,os.getcwd())
        os.chdir(tmp.name)
        self.app=App(pixelled,Slots(),None,64,lambda:None)
        self.app.radio=lambda:dict(mode="station",rssi=-56,pm_none=True)
        self.diag=self.app.diag
        self.diag.tick(self.diag.start,True,self.app.radio)
        self.display,self.admin,self.key="01"*32,"02"*32,"03"*32
        self.http=Http(self.app,self.display,self.admin)
        self.server=await asyncio.start_server(self.http.client,"127.0.0.1",0)
        self.port=self.server.sockets[0].getsockname()[1]
        self.panel=Panel("127.0.0.1",self.display,self.admin,self.port)
        self.grant(TOOLS[:-1])

    async def asyncTearDown(self):
        self.server.close()
        await self.server.wait_closed()

    def grant(self,names):
        self.http.mcp.configure(dict(enabled=True,tools=list(names),
                  digest=hashlib.sha256(self.key.encode()).hexdigest()),False)

    async def open_link(self):
        reader, writer = await asyncio.open_connection("127.0.0.1", self.port)
        self.addAsyncCleanup(writer.wait_closed)
        self.addCleanup(writer.close)
        return reader, writer

    async def test_signed_restart(self):
        self.assertTrue((await asyncio.to_thread(self.panel.sign,"/admin/status"))["can_restart"])
        result = await asyncio.to_thread(self.panel.sign,"/admin/restart")
        self.assertEqual(result,{"restarting":True})
        self.assertTrue(self.app.slots.reboot)
        self.assertEqual(await asyncio.to_thread(self.panel.sign,"/admin/status"),result)
        with self.assertRaisesRegex(ValueError,"Neustart laeuft"):
            await asyncio.to_thread(self.panel.sign,"/admin/restart")

    async def test_wait_for_headers_without_blocking_status(self):
        idle, a = await self.open_link()
        partial, b = await self.open_link()
        status = ("GET /api/status HTTP/1.1\r\nAuthorization: Bearer " +
                  self.display + "\r\n\r\n").encode()
        b.write(status[:-1])
        await b.drain()
        await asyncio.sleep(.05)
        self.assertEqual(self.http.admitted, 2)
        self.assertFalse(self.http.gate.locked())
        ready, c = await self.open_link()
        c.write(status)
        await c.drain()
        response = await asyncio.wait_for(ready.read(), 2)
        self.assertTrue(response.startswith(b"HTTP/1.0 200 "))
        self.assertEqual(self.diag.history[-1][-1], 3)
        self.assertFalse(idle.at_eof() or partial.at_eof())
        b.write(status[-1:])
        await b.drain()
        self.assertTrue((await asyncio.wait_for(partial.read(), 2)).startswith(b"HTTP/1.0 200 "))
        a.write_eof()
        await asyncio.wait_for(idle.read(), 2)
        self.assertEqual(self.diag.history[-1][1], "idle")
        self.assertEqual((self.http.admitted, self.diag.fail), (0, 0))

    async def test_header_and_body_boundaries(self):
        prefix = ("POST /api/scene HTTP/1.0\r\nAuthorization: Bearer " +
                  self.display + "\r\nContent-Length: 4096\r\nX-Test: ").encode()
        body = b'{"ok":1}'.ljust(4096)
        for size, code in ((2048, 200), (2049, 400)):
            r, w = await self.open_link()
            w.write(prefix.ljust(size,b"x") + b"\r\n\r")
            await w.drain()
            await asyncio.sleep(.02)
            with patch.object(self.app.display, "scene") as scene:
                w.write(b"\n" + (body if code == 200 else b""))
                await w.drain()
                reply = await asyncio.wait_for(r.read(), 2)
                self.assertEqual(int(reply.split()[1]), code)
                if code == 200:
                    scene.assert_called_once_with({"ok":1})
                else:
                    scene.assert_not_called()

    async def test_real_transport(self):
        def read(token,path):
            conn=http.client.HTTPConnection("127.0.0.1",self.port,timeout=2)
            try:
                conn.request("GET",path,headers={"Authorization":"Bearer "+token})
                r=conn.getresponse()
                return r.status,r.getheader("X-Pixelled-Trace"),json.loads(r.read())
            finally:
                conn.close()
        route="/api/diagnostics"
        for token in ("bad",self.key):
            self.assertEqual((await asyncio.to_thread(read,token,route))[0],401)
        await asyncio.to_thread(read,self.display,"/private-input")
        _,trace,_=await asyncio.to_thread(read,self.display,"/api/status")
        status,_,data=await asyncio.to_thread(read,self.display,route)
        self.assertEqual(status,200)
        self.assertEqual(data["recent"][-1][-1],int(trace))
        self.assertEqual(data["recent"][-1][1],"status")
        self.assertEqual(data["errors"],3)
        signed=await asyncio.to_thread(self.panel.request,route)
        self.assertEqual(signed["recent"],data["recent"])
        for secret in (self.key,self.admin,self.display,"private-input"):
            self.assertNotIn(secret,json.dumps(signed))

    async def test_grant(self):
        def tool(args):
            return self.panel.rpc(self.key,7,"tools/call",dict(name="panel_diagnostics",arguments=args),"2025-11-25")
        with self.assertRaises(ValueError):
            await asyncio.to_thread(tool,{})
        self.assertEqual(self.diag.history[-1][10],"rpc")
        self.grant(TOOLS)
        self.assertTrue((await asyncio.to_thread(tool,{"private-input":1}))["isError"])
        result=await asyncio.to_thread(tool,{})
        report=json.loads(result["content"][0]["text"])
        self.assertNotIn("private-input",str(report))
        self.assertEqual(report["errors"],2)
        self.assertEqual(report["requests"],self.diag.count)
        self.assertEqual(report["wifi"]["rssi"],-56)
        self.assertIs(report["wifi"]["pm_none"],True)

    async def test_timeout_and_write_error(self):
        class Writer:
            def close(self): pass
            async def wait_closed(self): pass
        for error,kind in [(asyncio.TimeoutError,"timeout"),(OSError,"transport"),(MemoryError,"memory")]:
            with patch.object(self.http,"serve",side_effect=error):
                await self.http.client(None,Writer())
            self.assertEqual(self.diag.history[-1][10],kind)

    async def post(self, path, body, declared=None, eof=False, key=None, piece=137):
        r,w = await self.open_link()
        size = len(body) if declared is None else declared
        prefix = ("POST %s HTTP/1.1\r\nContent-Type: application/json\r\n"
                  "Authorization: Bearer %s\r\nContent-Length: %d\r\n\r\n" %
                  (path,key or self.key,size)).encode()
        raw = prefix + body
        for offset in range(0,len(raw),piece):
            w.write(raw[offset:offset+piece])
            await w.drain()
            await asyncio.sleep(0)
        if eof:
            w.write_eof()
        response = await asyncio.wait_for(r.read(),4)
        head,data = response.split(b"\r\n\r\n",1)
        headers = dict(line.split(b": ",1) for line in head.split(b"\r\n")[1:])
        self.assertEqual(len(data),int(headers[b"Content-Length"]))
        if b"X-Pixelled-Trace" in headers:
            self.assertEqual(int(headers[b"X-Pixelled-Trace"]),self.diag.history[-1][-1])
        return int(head.split()[1]),json.loads(data)

    async def test_mcp_limits_stable(self):
        from tools.test_mcp_gross import packet
        n=len(packet(1000,"panel_status",{}))
        with patch("gc.mem_free",return_value=21000,create=True):
            for size in (4096,4097,4160,4266,6143,6144,6145,7168,12288,6144):
                body=packet(1000,"panel_status",{},size-n)
                code,result=await self.post("/mcp",body)
                if size<=6144:
                    self.assertEqual((code,result["id"]),(200,1000))
                    self.assertIn("content",result["result"])
                else:
                    self.assertEqual((code,result["limit_B"]),(413,6144))
                    d=self.diag.last_413
                    self.assertEqual((d["received_B"],d["body_B"],d["drain"]),(size,size,"ok"))
            self.assertEqual(self.diag.rejected,3)
            report=self.diag.report()
            self.assertEqual(report["mcp_limit_B"],6144)
            self.assertEqual(report["ram_min_B"]["body_gc"],21000)
            self.assertEqual(report["ram_min_B"]["tool"],21000)
            self.assertEqual(report["min_at"][1],"pre_gc")
            self.assertLess(len(json.dumps(report)),4096)
            self.assertNotIn("padding",str(report))
            self.assertEqual((await self.post("/mcp",body,key=self.display))[0],401)

    async def test_oversize_never_dispatches(self):
        with patch.object(self.http,"dispatch") as dispatch:
            for path,limit in (("/api/scene",4096),("/admin/run",4096),("/mcp",6144)):
                status,result=await self.post(path,b"x"*(limit+1),piece=9000)
                self.assertEqual((status,result["limit_B"]),(413,limit))
                self.assertEqual(self.diag.last_413["drain"],"ok")
            dispatch.assert_not_called()

    async def test_discard_bounded_and_recovers(self):
        for size,eof,outcome in ((12289,False,"limit"),(6300,True,"closed"),(6300,False,"timeout")):
            code,result=await self.post("/mcp",b"abc",size,eof)
            self.assertEqual(code,413)
            d=self.diag.last_413
            self.assertEqual((d["drain"],d["received_B"]),(outcome,3))
            self.assertFalse(self.http.gate.locked())
        self.assertEqual((await self.post("/mcp",b'{"jsonrpc":"2.0","id":1,"method":"ping"}'))[0],200)

    async def test_short_body(self):
        status,_=await self.post("/mcp",b'{"body":"private"}',6100,True)
        self.assertEqual(status,400)
        fault=self.diag.last_fault
        self.assertEqual((fault["phase"],fault["error"],fault["received_B"]),("read","short_body",18))
        self.assertNotIn("private",str(self.diag.report()))

    def test_early_gc_is_bounded(self):
        d=self.diag
        d.heap_check=0
        with patch("gc.mem_free",return_value=1024,create=True) as free, patch("gc.collect") as collect:
            for ms in (499,500,1000,1500,2000,2500):
                d.guard_heap(ms)
            free.return_value=12288
            d.guard_heap(4500)
            self.assertEqual((collect.call_count,d.early_gc),(2,2))
            self.assertEqual(d.ram["early_gc"],1024)

    async def test_snapshot_length_and_id(self):
        rid='München~"\\'
        body=json.dumps(dict(jsonrpc="2.0",method="tools/call",id=rid,
                             params=dict(name="panel_snapshot",arguments={}))).encode()
        code,result=await self.post("/mcp",body)
        self.assertEqual((code,result["id"]),(200,rid))
        rgb=json.loads(result["result"]["content"][0]["text"])["rgb"]
        self.assertEqual(len(rgb),3072)
        tx=self.diag.report()["snapshot_tx"]
        self.assertEqual((tx["seq"],tx["state"],tx["writes"]),(1,"closed",1))
        self.assertEqual(tx["body_B"],tx["drained_B"])
        self.assertGreater(tx["body_B"],len(rgb))

    async def test_snapshot_low_heap_matches_normal(self):
        import binascii
        original=binascii.hexlify
        def small(data):
            if len(data)>256:
                raise MemoryError
            return original(data)
        class Writer:
            def __init__(self): self.data=bytearray()
            def write(self,b): self.data.extend(b)
            async def drain(self): pass
        rgb=bytes(range(256))*6
        responses=[]
        for fn,expected in ((original,1),(small,6)):
            trace=self.diag.begin()
            result={"id":"~","result":{"_rgb":rgb,"resultType":"complete","_meta":{"version":"0.2.1"}}}
            writer=Writer()
            with patch("plhttp.binascii.hexlify",side_effect=fn):
                await self.http.snapshot_reply(writer,"HTTP/1.0 200 OK\r\n",result,trace)
            head,body=writer.data.split(b"\r\n\r\n")
            self.assertIn(b"Content-Length: %d"%len(body),head)
            self.assertEqual(trace.tx["writes"],expected)
            self.assertEqual(trace.tx["drained_B"],len(body))
            msg=json.loads(body)["result"]
            self.assertEqual(msg["_meta"],{"version":"0.2.1"})
            self.assertEqual(json.loads(msg["content"][0]["text"])["rgb"],rgb.hex())
            responses.append(writer.data)
        self.assertEqual(*responses)

    async def test_failed_snapshot_drain(self):
        class Writer:
            def write(self,b): pass
            async def drain(self): raise OSError()
            def close(self): pass
            async def wait_closed(self): pass
        body=b'{"jsonrpc":"2.0","id":9,"method":"tools/call","params":{"name":"panel_snapshot"}}'
        reader=asyncio.StreamReader()
        reader.feed_data(("POST /mcp HTTP/1.1\r\nContent-Type: application/json\r\n"
                          "Authorization: Bearer %s\r\nContent-Length: %d\r\n\r\n" %
                          (self.key,len(body))).encode()+body)
        reader.feed_eof()
        await self.http.client(reader,Writer())
        self.assertEqual(self.diag.snapshot_tx["state"],"failed")
        self.assertEqual(self.diag.snapshot_tx["drained_B"],0)
        self.assertEqual(self.diag.last_fault["phase"],"write")
        self.assertEqual(self.diag.last_fault["error"],"transport")
        self.assertFalse(self.http.gate.locked())

    async def test_client_detects_two_incomplete_snapshots(self):
        import csv
        import io
        original=self.http.respond
        log=io.StringIO()
        with patch.object(mac,"wifi_device",return_value="lo0"), \
             patch.object(mac,"HOST","127.0.0.1"), patch.object(mac,"PORT",self.port):
            client=mac.Test(log)
            client.network=lambda:"127.0.0.1"
            client.key,client.display,client.verified=self.key,self.display,True
            for cut in (2983,1095):
                async def truncated(reader,writer,trace,data):
                    class Writer:
                        def write(self,b):
                            writer.write(b[:b.index(b"\r\n\r\n")+4+cut])
                        async def drain(self):
                            await writer.drain()
                    await original(reader,Writer(),trace,data)
                with patch.object(self.http,"respond",new=truncated):
                    with self.assertRaisesRegex(mac.Fault,"Antwort unvollständig"):
                        await asyncio.to_thread(client.tool,"panel_snapshot")
                await asyncio.to_thread(client.capture)
                self.assertEqual(client.tx["seq"],client.snapshot_trace)
                self.assertEqual(client.tx["drained_B"],client.snapshot_length)
                self.assertGreater(client.snapshot_length,cut)
                snap=await asyncio.to_thread(client.tool,"panel_snapshot")
                self.assertEqual(len(snap["rgb"]),3072)
        rows=list(csv.DictReader(io.StringIO(log.getvalue())))
        self.assertEqual([int(r["received_B"]) for r in rows if r["phase"]=="body"],[2983,1095])
        self.assertNotIn(self.key,log.getvalue())
