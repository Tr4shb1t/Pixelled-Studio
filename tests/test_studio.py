"""Run with the Pixelled source directory on PYTHONPATH."""
import gzip
import hashlib
import hmac
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile

import pixelled
from studio import ROOT, package, MODULES
sys.path.insert(0,str(ROOT / "pico"))
from plstore import Slots, atomic, read
from plapp import App
from plhttp import Http, mac

TOKEN = "10"*32
KEY = "21"*32
HEADERS = {b"authorization":b"Bearer "+TOKEN.encode()}


class Tests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(tmp.name)
        self.slots = Slots()
        self.app = App(pixelled, self.slots, None, 12, lambda:None)
        self.d = self.app.display
        self.http = Http(self.app,TOKEN,KEY)

    def test_assets(self):
        self.assertEqual(gzip.decompress((ROOT/"pico/studio.gz").read_bytes()),
                         (ROOT/"web/studio.html").read_bytes())

    def test_fonts(self):
        self.d.scene({"mode":"text","text":"Hällö","font":"mini"})
        self.assertEqual(self.d.spec[2], "HÄLLÖ")
        self.assertEqual(self.d.spec[6],19)
        self.d.scene({"mode":"text","text":"PIXEL"})
        self.assertEqual(self.d.spec[6],27)

    def test_bounds(self):
        for bad in ({"mode":"text","text":"X"*7},{"mode":"off","brightness":13},
                    {"mode":"pixels","rgb":"ff"},{"mode":"scroll","text":"x","ms":0},
                    {"mode":"text","text":"🪐"},{"mode":"text","text":"A","color":"eeeeeo"}):
            with self.assertRaises(ValueError):
                self.d.scene(bad)
        self.assertEqual(self.d.mode, "text")

    def test_rows(self):
        self.d.scene({"mode":"pixels","rgb":"ff0000"+"000000"*510+"00ff00"})
        self.assertEqual(tuple(self.d.m.get_pixel(0,0)[0])[:3], (255,0,0))
        self.assertEqual(tuple(self.d.m.get_pixel(31,15)[0])[:3], (0,255,0))
        self.assertEqual(self.d.m.index(31,7),0)
        self.assertEqual(self.d.m.index(0,8),256)

    def test_program(self):
        for p in (ROOT/"examples").glob("*.py"):
            self.app.admin("/admin/run",p.read_bytes())
            self.d.draw()
            self.d.save()
            self.d.scene({"mode":"off"})
            self.d.resume()
            self.assertEqual(self.d.mode,"python")
        with self.assertRaises(SyntaxError):
            self.app.admin("/admin/run",b"def x(")
        self.assertEqual(self.d.mode,"off")
        self.assertTrue(self.d.error)
        atomic("pl.paused","1")
        self.d.resume()
        self.assertEqual(self.d.mode,"off")

    def test_auth(self):
        call = self.http.dispatch
        self.assertEqual(call("GET","/api/status",{},b"")[0],401)
        self.assertEqual(call("POST","/admin/save",HEADERS,b"")[0],403)
        nonce = call("GET","/api/challenge",HEADERS,b"")[1]["nonce"]
        path = "/admin/save"
        digest = hmac.new(bytes.fromhex(KEY),(nonce+"\n"+path+"\n").encode(),hashlib.sha256)
        signed = HEADERS.copy()
        signed[b"x-signature"] = digest.hexdigest().encode()
        self.assertEqual(call("POST",path,signed,b"")[0],200)
        self.assertEqual(call("POST",path,signed,b"")[0],403)

    def stage(self):
        data = b"test"
        manifest = {n+".py":[4,hashlib.sha256(data).hexdigest()] for n in MODULES}
        self.slots.begin(manifest)
        for n in manifest:
            self.slots.chunk(n,0,data[:1])
            self.slots.chunk(n,1,data[1:])

    def test_bad_update(self):
        self.stage()
        self.slots.chunk("fonts.py",0,b"fail")
        with self.assertRaises(ValueError):
            self.slots.launch()
        self.assertEqual(Slots().slot,"base")
        with self.assertRaises(ValueError):
            self.slots.chunk("../main.py",0,b"test")

    def test_trial(self):
        self.stage()
        self.slots.launch()
        self.assertTrue(Slots().pending)
        self.assertEqual(Slots().slot,"base")
        self.slots = Slots()
        self.stage()
        self.slots.launch()
        self.slots = Slots()
        self.slots.confirm()
        self.assertEqual(Slots().slot,"A")
        self.stage()
        self.slots.launch()
        self.assertEqual(Slots().slot,"B")
        self.assertEqual(Slots().slot,"A")

    def test_limit_and_auth(self):
        dispatch = self.http.dispatch
        path = "/admin/limit"
        body = b'{"limit":255}'
        self.assertEqual(dispatch("POST", path, HEADERS, body)[0],403)
        nonce = dispatch("GET","/api/challenge",HEADERS,b"")[1]["nonce"]
        signed = dict(HEADERS)
        signed[b"x-signature"] = hmac.new(bytes.fromhex(KEY),
            (nonce+"\n"+path+"\n").encode()+body,hashlib.sha256).hexdigest().encode()
        self.assertEqual(dispatch("POST",path,signed,body)[0],200)
        self.assertEqual(self.app.status()["brightness"],12)
        self.assertEqual(self.app.status()["limit"],255)
        self.assertEqual(dispatch("POST",path,signed,body)[0],403)
        for obj in ({}, {"limit":False}, {"limit":0}, {"limit":256}, {"limit":1,"extra":1}):
            with self.assertRaises(ValueError):
                self.app.admin(path,json.dumps(obj).encode())
        self.assertEqual(self.app.light.limit,255)

    def test_live_program(self):
        self.app.admin("/admin/limit",b'{"limit":255}')
        self.d.program("def draw(m,f,s):\n s['n']=f; m.set_pixel(0,0,(255,0,0)); return 40")
        self.d.draw()
        frame=self.d.frame
        state=self.d.state
        for v in (0,25,255,1,92):
            body=json.dumps({"brightness":v}).encode()
            code, result=self.http.dispatch("POST","/api/brightness",HEADERS,body)
            self.assertEqual((code,result["applied"]),(200,v))
            self.assertIs(self.d.state,state)
            self.assertEqual((self.d.frame,self.d.state["n"]),(frame,1))
            self.assertEqual(max(self.d.m._tx),v)
        self.app.admin("/admin/limit",b'{"limit":32}')
        self.assertEqual(self.app.status()["brightness"],32)
        self.assertEqual(self.app.status()["applied"],32)
        self.d.draw()
        self.assertEqual(self.d.state["n"],2)
        self.d.program("def draw(m,f,s):\n m.master=5; m.fill((255,255,255))")
        self.assertEqual(self.app.status()["applied"],5)
        self.assertEqual(max(self.d.m._tx),5)

    def test_saved_brightness(self):
        self.d.scene({"mode":"text","text":"TEST","brightness":5})
        self.d.save()
        self.d.brightness({"brightness":9})
        t=self.app.light.dirty
        self.app.light.flush(t+2999)
        self.assertEqual(json.loads(read("pl.level"))["brightness"],5)
        self.app.light.flush(t+3000)
        restored=App(pixelled,Slots(),None,12,lambda:None)
        self.assertEqual(restored.status()["applied"],9)
        self.assertFalse(restored.status()["pending_save"])
        restored.display.scene({"mode":"off"})
        self.assertEqual(restored.status()["applied"],0)
        self.assertEqual(restored.status()["brightness"],9)
        restored.display.scene({"mode":"text","text":"ON"})
        self.assertEqual(restored.status()["applied"],9)

    def test_manual_only(self):
        # Memory backend only. Never send these test frames to real LEDs.
        self.app.admin("/admin/limit",b'{"limit":255}')
        self.d.scene({"mode":"pixels","rgb":"ffffff"*512,"brightness":255})
        self.assertEqual(bytes(self.d.m.show()),bytes([255])*1536)
        for v in (64,5,0,255):
            self.d.brightness({"brightness":v})
            self.assertEqual(bytes(self.d.m.show()),bytes([v])*1536)
        self.assertEqual(self.app.status()["applied"],255)
        self.assertNotIn("panel_ma",self.app.status())

    def test_invalid_level(self):
        for v in (-1,13,None,False,23.5,"10"):
            with self.assertRaises(ValueError):
                self.d.brightness({"brightness":v})
        self.assertEqual(self.app.light.level,12)
        atomic("pl.level","bad")
        restored=App(pixelled,Slots(),None,255,lambda:None)
        self.assertEqual(restored.status()["limit"],12)
        self.assertTrue(restored.status()["error"])

    def test_archive(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf,"w") as z:
            for n in MODULES:
                z.writestr("src/pixelled/"+n+".py","ok")
            z.writestr("../main.py","ignored")
        self.assertEqual(len(package(buf.getvalue())),11)
        with zipfile.ZipFile(buf,"a") as z:
            z.writestr("src/pixelled/unlisted.py","fail")
        with self.assertRaises(ValueError):
            package(buf.getvalue())
