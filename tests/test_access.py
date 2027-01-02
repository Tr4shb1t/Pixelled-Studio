"""Additional LED interpreter and authorization checks, no real device required."""
import os
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
import sys
from unittest.mock import patch
from studio import ROOT
sys.path.insert(0,str(ROOT/"pico"))
import plhw
import plled
import pixelled
from plapp import App
from plhttp import Http
from plstore import Slots

class Access(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(os.chdir,os.getcwd())
        os.chdir(tmp.name)
        self.app=App(pixelled,Slots(),None,64,lambda:None)
        self.http=Http(self.app,"ab"*32,"cd"*32)
        self.user={b"authorization": b"Bearer "+b"ef"*32}
        self.key={b"authorization": b"Bearer "+b"ab"*32}
        self.led={"mode":"led","ms":80,"ops":[["dot",None,["frame",32,"%"],[1],[255],[0],[15]]]}
    def test_password(self):
        digest=hashlib.sha256(b"ef"*32).hexdigest()
        with patch.object(plhw,"ACCESS","pass"), patch.object(plhw,"USERHASH",digest):
            for path in ("/admin/restart","/admin/run","/admin/clear","/admin/limit","/admin/mcp","/api/challenge"):
                self.assertEqual(self.http.dispatch("POST",path,self.user,b"")[0],401)
            self.assertEqual(self.http.dispatch("GET","/api/challenge",self.user,b"")[0],401)
            self.assertEqual(self.http.dispatch("GET","/api/status",self.user,b"")[0],200)
            self.assertEqual(self.http.dispatch("POST","/api/scene",self.user,json.dumps(self.led).encode())[0],200)
            self.assertEqual(self.http.dispatch("POST","/api/start",self.user,b"")[0],200)
            self.app.display.resume()
            self.assertEqual(self.app.display.mode,"led")
            self.app.display.draw()
            self.assertEqual(tuple(self.app.display.m.get_pixel(1,1)[0])[:3],(255,0,15))
            self.app.display.program("def draw(m,frame,state): return 100")
            self.assertEqual(self.http.dispatch("POST","/api/start",self.user,b"")[0],403)
            self.assertTrue(Path("pl.start").read_text().startswith("J"))
    def test_sessions(self):
        digest=hashlib.sha256(b"ef"*32).hexdigest()
        call=self.http.dispatch
        with patch.object(plhw,"ACCESS","pass"), patch.object(plhw,"USERHASH",digest), patch("plhttp.ticks_ms",return_value=0) as clock:
            self.assertEqual(call("POST","/api/session",self.key,b"")[0],401)
            issued=[call("POST","/api/session",self.user,b"")[1]["session"] for i in range(5)]
            headers=[{b"authorization":b"Bearer "+s.encode()} for s in issued]
            self.assertEqual(call("GET","/api/status",headers[0],b"")[0],401)
            self.assertEqual(call("GET","/api/status",headers[1],b"")[0],200)
            for path in ("/admin/restart","/admin/maintenance","/api/session","/admin/run","/api/challenge"):
                self.assertEqual(call("POST",path,headers[1],b"")[0],401)
            self.assertEqual(call("POST","/api/logout",headers[1],b"")[0],200)
            self.assertEqual(call("GET","/api/status",headers[1],b"")[0],401)
            clock.return_value=43199999
            self.assertEqual(call("GET","/api/status",headers[2],b"")[0],200)
            clock.return_value+=1
            self.assertEqual(call("GET","/api/status",headers[2],b"")[0],401)
            self.assertFalse(self.http.sessions)

    def test_maintenance(self):
        from types import SimpleNamespace
        import runpy
        self.assertEqual(self.http.dispatch("POST","/admin/maintenance",self.key,b"")[0],403)
        self.app.admin("/admin/maintenance",b"")
        self.assertTrue(self.app.status()["maintenance"])
        self.assertFalse(self.app.slots.reboot)
        with self.assertRaises(ValueError):
            self.app.admin("/admin/fallback",b"")
        self.app.admin("/admin/maintenance",b"cancel")
        self.assertFalse(Path("pl.usb").exists())
        self.app.admin("/admin/maintenance",b"")
        with patch.dict(sys.modules,{"machine":SimpleNamespace(),"plsettings":SimpleNamespace()}), patch.object(sys,"path",sys.path.copy()):
            once=runpy.run_path(str(ROOT/"pico/main.py"))["usb_once"]
            self.assertTrue(once())
            self.assertFalse(once())

    def test_locked(self):
        with patch.object(plhw,"ACCESS","locked"):
            self.assertNotEqual(self.http.dispatch("GET","/api/status",self.key,b"")[0],200)
            self.assertEqual(self.http.dispatch("POST","/api/scene",self.key,b'{"mode":"off"}')[0],403)
            self.assertEqual(self.http.dispatch("GET","/api/challenge",self.key,b"")[0],200)
            self.assertEqual(self.http.dispatch("POST","/admin/status",self.key,b"")[0],403)
    def test_bounds(self):
        for op in (["import","os"],["eval","x"],["dot",None,["foo"],[1],[2],[3],[4]],
                   ["dot",None,[1,"+"],[0],[0],[0],[0]],["dot",None,[1]*33,[0],[0],[0],[0]]):
            with self.assertRaises(ValueError):
                plled.prepare(dict(self.led,ops=[op]))
        with self.assertRaises(ValueError):
            plled.prepare(dict(self.led,ops=self.led["ops"]*33))
    def test_layout(self):
        with patch.multiple(plhw,LAYOUT=[[0,1]],PW=8,PH=8,W=16,H=8,ROWS=True,BPP=4):
            app=App(pixelled,Slots(),None,64,lambda:None)
            self.assertEqual(app.display.m.index(7,7),0)
            self.assertEqual(app.display.m.index(8,0),64)
            app.display.scene({"mode":"pixels","rgb":"ff0088"*128})
            app.display.scene(self.led)
            app.display.draw()

