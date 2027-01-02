"""One-shot restart and RAM context tests using disposable storage."""
import asyncio
import json
import os
from pathlib import Path
import runpy
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch, Mock

import pixelled
from studio import ROOT
sys.path.insert(0,str(ROOT/"pico"))
from plapp import App
from plhttp import Http
from plstore import Slots


class Restart(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(os.chdir,os.getcwd())
        os.chdir(tmp.name)
        Path("pl.active").write_text("A")
        self.app = App(pixelled,Slots(),None,64,lambda:None)

    def test_denied(self):
        app = self.app
        http = Http(app,"01"*32,"02"*32)
        headers = {b"authorization": b"Bearer "+b"01"*32}
        self.assertEqual(http.dispatch("POST","/admin/restart",{},b"")[0],401)
        self.assertEqual(http.dispatch("POST","/admin/restart",headers,b"")[0],403)
        self.assertEqual(http.dispatch("GET","/admin/restart",headers,b"")[0],404)
        for obj,key,value in [(app,"maintenance",True), (app.slots,"pending",True),
                              (app.slots,"manifest",{"module":[123]}), (app.slots,"reboot",True)]:
            with patch.object(obj,key,value):
                self.assertFalse(app.status()["can_restart"])
                with self.assertRaises(ValueError):
                    app.admin("/admin/restart",b"")
        with self.assertRaises(ValueError):
            app.admin("/admin/restart",b"cancel")
        self.assertTrue(app.status()["can_restart"])
        self.assertFalse(app.slots.reboot)

    def test_preserve_settings(self):
        app = self.app
        app.display.scene(dict(mode="text",text="OK"))
        app.display.save()
        stored = Path("pl.start").read_bytes()
        app.display.scene(dict(mode="effect",effect="stars"))
        app.display.brightness(dict(brightness=9))
        app.admin("/admin/restart",b"")
        self.assertTrue(app.slots.reboot)
        self.assertFalse(app.status()["can_restart"])
        self.assertEqual(Path("pl.start").read_bytes(),stored)
        self.assertEqual(Path("pl.active").read_text(),"A")
        self.assertFalse(Path("pl.trial").exists())
        self.assertFalse(Path("pl.usb").exists())
        self.assertEqual(json.loads(Path("pl.level").read_text())["brightness"],9)
        with self.assertRaises(ValueError):
            app.admin("/admin/restart",b"")
        restored = App(pixelled,Slots(),None,64,lambda:None)
        self.assertEqual((restored.display.mode,restored.light.level),("text",9))
        self.assertEqual(restored.slots.slot,"A")

    def test_failed_pending_save_cancels(self):
        self.app.display.brightness(dict(brightness=5))
        with patch("pldisplay.atomic",side_effect=OSError("flash")):
            with self.assertRaises(OSError):
                self.app.admin("/admin/restart",b"")
        self.assertFalse(self.app.slots.reboot)

    def test_main_marks_expected_and_preserves_autostart(self):
        # Exercise main.py twice. Simulate an RP2040 reporting a watchdog
        # reset on the second boot, with the original pl.start on disk.
        Path("pl.active").unlink()
        self.app.display.scene(dict(mode="text",text="OK"))
        self.app.display.save()
        sequence = []
        class BootDone(Exception):
            pass
        def reset():
            sequence.append("reset")
            self.assertEqual(Path("pl.expected").read_text(),"1")
            raise BootDone
        def handler(app,t,a):
            if not sequence:
                app.admin("/admin/restart",b"")
                sequence.append("accepted")
            else:
                self.assertFalse(Path("pl.expected").exists())
                self.assertFalse(Path("pl.paused").exists())
                self.assertEqual(app.display.raw["text"],"OK")
                self.assertFalse(app.slots.reboot)
                sequence.append("booted")
                raise BootDone
            return SimpleNamespace(sessions=[])
        async def pause(ms):
            sequence.append(ms)
        modem = Mock()
        modem.start.return_value = (None,False)
        cfg = SimpleNamespace(PIN=None, LIMIT=64, TOKEN="", ADMIN="")
        machine = SimpleNamespace(reset_cause=Mock(side_effect=[1,3]),WDT_RESET=3,reset=reset)
        with patch.dict(sys.modules,dict(machine=machine,plsettings=cfg,plwifi=modem)), \
             patch("plhttp.Http",new=handler), patch.object(sys,"path",sys.path.copy()):
            run = runpy.run_path(str(ROOT/"pico/main.py"))["run"]
            run.__globals__.update(time=SimpleNamespace(ticks_ms=lambda:0),
                                   asyncio=SimpleNamespace(sleep_ms=pause))
            for _ in range(2):
                with self.assertRaises(BootDone):
                    asyncio.run(run())
        self.assertEqual(sequence,["accepted",650,"reset","booted"])

    def test_minimum_tracks_only_the_current_scene_summary(self):
        diag, d = self.app.diag,self.app.display
        d.scene(dict(mode="effect",effect="snow"))
        with patch("gc.mem_free",return_value=23000,create=True):
            diag.memory()
        d.scene(dict(mode="text",text="PRIVATE",font="mini"))
        with patch("gc.mem_free",return_value=27000,create=True):
            r=diag.report()
            self.assertNotIn("PRIVATE",json.dumps(r))
            self.assertEqual((r["min_mode"],r["min_effect"]),("effect","snow"))
        d.scene(dict(mode="animation",palette={"a":"ffaabb"},frames=[["a."],[".a"]]))
        with patch("gc.mem_free",return_value=14000,create=True):
            diag.memory("pre_gc")
            r=diag.report()
        self.assertEqual(r["min_at"][1],"pre_gc")
        self.assertEqual((r["min_mode"],r["min_effect"],r["min_frames"],r["min_cached"]),
                         ("animation",None,2,True))
        self.assertNotIn("ffaabb",json.dumps(r))
        d.scene(dict(mode="off"))
        with patch("gc.mem_free",return_value=12000,create=True):
            r=diag.report()
            self.assertEqual((r["min_mode"],r["min_frames"],r["min_cached"]),("off",None,None))
