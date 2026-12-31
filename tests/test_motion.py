"""Panel playback, validation and authorisation regression tests."""
import json
import os
from pathlib import Path
import tempfile
import sys
import unittest

import pixelled
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"pico"))
from plapp import App
from plstore import Slots
from plmcp import MCP
import planim


def frames():
    return dict(mode="animation",palette={"X":"ff4030"},frames=[["X.."],["..X"]],ms=70)


class MotionTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(os.chdir,os.getcwd())
        os.chdir(tmp.name)
        self.app=App(pixelled,Slots(),None,12,lambda:None)
        self.d=self.app.display

    def pixel(self,x,y):
        return tuple(self.d.m.get_pixel(x,y)[0])[:3]

    def test_animation(self):
        d=self.d
        d.scene(frames())
        self.assertEqual(self.pixel(14,7),(255,64,48))
        d.draw()
        self.assertEqual(self.pixel(14,7),(0,0,0))
        self.assertEqual(self.pixel(16,7),(255,64,48))
        d.draw()
        self.assertEqual(self.pixel(14,7),(255,64,48))
        d.scene(dict(mode="stop"))
        d.scene(dict(mode="speed",ms=500))
        self.assertEqual(d.delay,0)
        self.assertTrue(d.motion()["paused"])
        d.scene(dict(mode="resume"))
        self.assertEqual(d.delay,500)
        self.assertEqual(d.frame,3)
        d.brightness({"brightness":5})
        self.assertEqual(d.frame,3)
        self.assertEqual(self.app.light.level,5)

    def test_once_and_replay(self):
        self.d.scene(dict(frames(),loop=False))
        self.d.draw()
        self.assertEqual(self.d.delay,0)
        self.d.scene(dict(mode="resume"))
        self.assertEqual(self.d.frame,0)
        self.d.draw()
        self.assertEqual(self.d.delay,70)

    def test_packed(self):
        d=self.d
        d.scene(dict(mode="animation",packed=["X511.","511.X"]*12,palette={"X":"FF4030"}))
        self.assertEqual(self.pixel(0,0),(255,64,48))
        d.draw()
        self.assertEqual(self.pixel(31,15),(255,64,48))
        d.scene(dict(mode="speed",ms=90))
        d.save()
        restored=App(pixelled,Slots(),None,12,lambda:None)
        self.assertEqual(restored.display.motion(),dict(ms=90,paused=False,effect=None,frames=24,cached=False))

    def test_rejects_bad_data_without_losing_scene(self):
        self.d.scene(frames())
        bad=[dict(frames(),**o) for o in [
            dict(loop=1),dict(ms=True),dict(ms=15),dict(ms=2001),
            dict(brightness=10),dict(code="test"),dict(frames=[["X"]]),
            dict(frames=[["XX","X"],["X"]]),dict(palette={"X":"G00000"}),
            dict(palette={"X":"FFFFFF","a":"fffff "}),dict(frames=[["A"]]*2),
            dict(frames=[["X"]]*25),dict(frames=[["X"*33]]*2),dict(frames=[["X"]*17]*2)]]
        for s in ("","999.","512","511.","513.","01.511.","511.Y","0.512."):
            bad.append(dict(mode="animation",packed=[s,s],palette={}))
        for o in bad+[dict(mode="effect",effect="foo"),dict(mode="effect",effect="snow",density=65),
                      dict(mode="effect",effect="fly",rows=["."],palette={},x=-1),
                      dict(mode="effect",effect="bounce",dx=0,dy=0)]:
            with self.assertRaises(ValueError,msg=str(o)):
                self.d.scene(o)
            self.assertEqual(self.d.raw,frames())

    def test_all_effects(self):
        for kind in planim.EFFECTS:
            self.d.scene(dict(mode="effect",effect=kind))
            start=bytes(self.d.m.show())
            for _ in range(3):
                self.d.draw()
            self.assertNotEqual(start,bytes(self.d.m.show()),kind)
            self.assertEqual(self.d.motion()["effect"],kind)
        for k in ("bounce","fly","pulse"):
            self.d.scene(dict(mode="effect",effect=k,rows=["YY","Y."],palette={"Y":"ffcb55"},dx=-3,dy=-2))
            for _ in range(70):
                self.d.draw()

    def test_permissions(self):
        m=MCP(self.app)
        m.configure({"enabled":True,"tools":["panel_status"],"digest":"a"*64})
        for name in ("panel_stop","panel_speed","panel_effect","panel_animation"):
            with self.assertRaises(ValueError):
                m.call(name,{})
        m.configure({"enabled":True,"tools":["panel_effect","panel_status"]})
        for bad in [{"mode":"off"},{"brightness":0},{"code":"pass"},{"ms":1}]:
            with self.assertRaises(ValueError):
                m.call("panel_effect",dict(bad,effect="stars"))
        m.call("panel_effect",{"effect":"stars"})
        data=json.loads(m.call("panel_status",{})["content"][0]["text"])
        self.assertEqual(data["motion"]["effect"],"stars")
        with self.assertRaises(ValueError):
            m.call("panel_stop",{})
        self.app.slots.pending=True
        with self.assertRaises(ValueError):
            m.call("panel_effect",{"effect":"snow"})
