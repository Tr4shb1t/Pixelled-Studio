"""Protocol and permission checks with a real Pixelled software matrix."""
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

import pixelled
from studio import ROOT
sys.path.insert(0,str(ROOT/"pico"))
from plstore import Slots
from plapp import App
from plhttp import Http
from plmcp import META, VERSIONS, TOOLS

TOKEN, ADMIN, SECRET = "12"*32, "23"*32, "34"*32


class MCPTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(os.chdir,os.getcwd())
        os.chdir(tmp.name)
        self.app = App(pixelled, Slots(), None, 12, lambda:None)
        self.http = Http(self.app,TOKEN,ADMIN)
        self.headers = {b"authorization":b"Bearer "+SECRET.encode(),b"content-type":b"application/json"}

    def activate(self,names=TOOLS):
        self.http.mcp.configure(dict(enabled=True,tools=list(names),
                                digest=hashlib.sha256(SECRET.encode()).hexdigest()))

    def send(self,op="tools/list",params=None,headers=None):
        msg = dict(jsonrpc="2.0",method=op,id=1,params=params or {})
        return self.http.dispatch("POST","/mcp", headers or self.headers,json.dumps(msg).encode())

    def call(self,name,**kwargs):
        return self.send("tools/call",dict(name=name,arguments=kwargs))[1]

    def test_isolation(self):
        self.assertEqual(self.send()[0],404)
        self.activate()
        for key in (TOKEN,ADMIN):
            self.assertEqual(self.send(headers={b"authorization":b"Bearer "+key.encode()})[0],401)
        self.assertEqual(self.http.dispatch("POST","/admin/mcp",self.headers,b"{}")[0],401)
        self.assertEqual(self.http.dispatch("POST","/api/scene",self.headers,b"{}")[0],401)
        for name in ("panel_python","panel_run","panel_update","panel_limit","panel_save"):
            self.assertEqual(self.call(name)["error"]["code"],-32602)
        self.assertNotIn(SECRET,Path("pl.mcp").read_text())
        self.assertNotIn("digest",self.http.status()["mcp"])

    def test_persistence(self):
        self.activate(["panel_status"])
        self.assertEqual(Http(self.app,TOKEN,ADMIN).mcp.status(),self.http.mcp.status())
        with self.assertRaises(ValueError):
            self.activate(["panel_status","panel_status"])
        self.assertEqual(self.http.mcp.allowed,["panel_status"])
        Path("pl.mcp").write_text('{"enabled":true}')
        m = Http(self.app,TOKEN,ADMIN).mcp
        self.assertTrue(m.invalid)
        self.assertFalse(m.enabled)

    def test_permissions(self):
        self.activate()
        self.assertFalse(self.call("panel_art",rows=["R"],palette={"R":"ff0000"})["result"]["isError"])
        self.assertEqual(tuple(self.app.display.m.get_pixel(15,7)[0])[:3],(255,0,0))
        self.assertTrue(self.call("panel_art",rows=["a","ab"],palette={})["result"]["isError"])
        self.activate(["panel_text","panel_status"])
        self.assertIn("error",self.call("panel_off"))
        self.assertIn("error",self.call("panel_brightness",brightness=0))
        self.assertTrue(self.call("panel_text",text="OK",brightness=0)["result"]["isError"])
        self.assertEqual(self.app.light.level,12)
        self.assertEqual(self.app.display.mode,"pixels")
        self.app.slots.pending=True
        self.assertTrue(self.call("panel_text",text="OK")["result"]["isError"])
        self.assertFalse(self.call("panel_status")["result"]["isError"])
        self.assertEqual(self.app.display.mode,"pixels")

    def test_tool_list_cache(self):
        # The JS client rejects a modern ListToolsResult without both cache fields.
        headers = self.headers.copy()
        headers.update({b"mcp-protocol-version":VERSIONS[0].encode(), b"mcp-method":b"tools/list"})
        params = {"_meta":{META+"protocolVersion":VERSIONS[0]}}
        for tools in (list(TOOLS), ["panel_status"]):
            self.activate(tools)
            status, response = self.send("tools/list",params,headers)
            self.assertEqual(status,200)
            result=response["result"]
            self.assertEqual(result["cacheScope"], "private")
            self.assertIs(type(result["ttlMs"]),int)
            self.assertEqual(result["ttlMs"],0)
            self.assertEqual([x["name"] for x in result["tools"]],tools)
        legacy = self.send()[1]["result"]
        self.assertEqual(set(legacy),{"tools"})

    def test_protocol(self):
        self.activate(["panel_status"])
        modern = self.headers.copy()
        modern.update({b"mcp-protocol-version":VERSIONS[0].encode(), b"mcp-method":b"server/discover"})
        params = {"_meta":{META+"protocolVersion":VERSIONS[0]}}
        discover=self.send("server/discover",params,modern)[1]["result"]
        self.assertIn(VERSIONS[0],discover["supportedVersions"])
        self.assertEqual(self.send("tools/list",params,modern)[0],400)
        modern[b"mcp-method"]=b"tools/list"
        self.assertEqual(self.send("tools/list",params,modern)[1]["result"]["tools"][0]["name"],"panel_status")
        msg = b'{"jsonrpc":"2.0","method":"notifications/initialized"}'
        self.assertEqual(self.http.dispatch("POST","/mcp", self.headers,msg),(202,None))
        self.assertEqual(self.http.dispatch("POST","/mcp", self.headers,b"[")[0],400)
        self.assertEqual(self.send("noSuchMethod")[1]["error"]["code"],-32601)
