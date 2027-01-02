"""Reference row, LED buffers, MCP and raw project data. No hardware needed."""
import json
import os
from itertools import permutations
import sys
import tempfile
import unittest
from unittest.mock import patch

import pixelled
from studio import ROOT
sys.path.insert(0,str(ROOT/"pico"))
import plcolor
import plhw
from plapp import App
from plmcp import MCP, TOOLS
from plstore import Slots


def reference(rgb, level=255):
    # Independent formula from the last row of the calibration program.
    high = max(rgb)
    span = high - min(rgb)
    if span:
        factor = min(110 * span, 100 * high)
        rgb = tuple(high - ((high-v)*factor + 50*span)//(100*span) for v in rgb)
    return bytes((int(255 * (v/255)**1.8 + 0.5) * level + 127)//255 for v in rgb)


def grb(rgb):
    return bytes((rgb[1],rgb[0],rgb[2]))


class OutputColors(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(os.chdir,os.getcwd())
        os.chdir(tmp.name)
        self.app = self.boot()
        self.d = self.app.display
        self.m = self.d.m
        self.mcp = MCP(self.app)
        self.mcp.configure(dict(enabled=True,tools=list(TOOLS),digest="ab"*32),False)

    def boot(self):
        return App(pixelled, Slots(), None, 64, lambda:None)

    def call(self, name, **args):
        data = self.mcp.call("panel_"+name,args)["content"][0]["text"]
        return json.loads(data) if data!="OK" else None

    def test_palette_at_level_nine(self):
        self.d.brightness(dict(brightness=9))
        self.d.program((ROOT/"examples"/"color_check.py").read_text())
        self.assertEqual(self.app.status()["color_profile"],"gamma18-sat110")
        self.assertEqual(self.call("status")["color_profile"],"gamma18-sat110")
        self.assertEqual(sum(v!=0 for v in self.m.buf),8*3*4*3)
        expected = [(9,1,0),(9,6,0),(1,7,3),(0,7,7),(0,2,9),(4,2,9),(9,0,1),(9,9,9)]
        for idx,rgb in enumerate(expected):
            i = self.m.index(idx*4,6)*3
            self.assertEqual(self.m._tx[i:i+3],grb(rgb))

    def test_measurement_script(self):
        self.d.brightness(dict(brightness=5))
        self.d.program((ROOT/"examples"/"color_timing.py").read_text())
        self.assertEqual(self.d.delay,32)
        with patch("builtins.print") as out:
            for i in range(108):
                self.d.draw()
        self.assertEqual(out.call_count,1)
        self.assertEqual(self.d.delay,0)
        self.assertEqual(self.d.state,{})
        self.assertEqual(self.m.master,255)
        self.assertEqual(self.app.light.level,5)
        self.assertEqual(self.app.light.applied,5)
        self.assertEqual(self.app.status()["color_profile"],"gamma18-sat110")
        self.assertTrue(any(self.m._tx))
        self.assertFalse(os.path.exists("pl.start"))

    def test_profile_formula_and_clipped_hues(self):
        colors = [(i,i,i) for i in range(256)]
        for i in range(256):
            for rgb in [(0,i,255),(11,i,140),(20,220,i),(i,8,253),(1,16,i)]:
                colors.extend(permutations(rgb))
        for level in (0,1,9,64,255):
            data = bytearray(c for rgb in colors for c in rgb)
            plcolor.apply(data,level)
            self.assertEqual(data,b"".join(reference(rgb,level) for rgb in colors))

    def test_display_repeated_output_and_reload(self):
        raw = "ff6633"*512
        self.d.scene(dict(mode="pixels",rgb=raw))
        self.d.brightness(dict(brightness=9))
        buf = bytes(self.m.buf)
        tx = grb(reference((255,102,51),9))*512
        for _ in range(3):
            self.assertEqual(self.m.show(),tx)
            self.assertEqual(self.m.buf,buf)
        self.d.brightness(dict(brightness=0))
        self.assertEqual(self.m._tx,bytes(1536))
        self.d.brightness(dict(brightness=9))
        self.assertEqual(self.m._tx,tx)
        self.assertEqual(self.call("snapshot")["rgb"],raw)
        self.d.save()
        reboot = self.boot()
        self.assertEqual(reboot.display.raw["rgb"],raw)
        self.assertEqual(reboot.display.m._tx,tx)

    def test_mcp_animation_full_frames(self):
        self.call("animation", frames=[["a"*32]*16,["b"*32]*16],
                  palette=dict(a="ff6633",b="61df88"),ms=16)
        for rgb in ("ff6633","61df88","ff6633"):
            self.assertEqual(self.call("snapshot")["rgb"],rgb*512)
            self.assertEqual(self.m._tx,grb(reference(bytes.fromhex(rgb),12))*512)
            self.d.draw()

    def test_layers_before_profile_and_limits(self):
        m = self.m
        m.clear()
        m.set_pixel(1,2,(0,60,130))
        layer = m.add_layer(128)
        layer.set_pixel(1,2,(255,120,110))
        pos = m.index(1,2)*3
        m.master = 7
        self.app.light.level = 19
        data = m.show()
        self.assertEqual(m.master,7)
        self.assertEqual(self.app.light.applied,7)
        self.assertEqual(data[pos:pos+3],grb(reference((128,90,120),7)))
        self.assertEqual(m.buf[pos:pos+3],grb((0,60,130)))
        self.assertEqual(layer.buf[pos:pos+3],grb((255,120,110)))
        self.app.light.level = 180
        m.master = 255
        data = m.show()
        self.assertEqual(data[pos:pos+3],grb(reference((128,90,120),64)))
        self.assertEqual(self.app.light.applied,64)

    def test_full_brightness_and_parallel_mix(self):
        class Output:
            pending = None
            def wait(self):
                self.pending = None
            def send(self,data):
                self.pending = data

        m = self.m
        m._tx = None
        self.app.light.level = self.app.light.limit = m.master = 255
        m.set_pixel_in_serial(0,(255,102,51))
        self.assertEqual(m.show()[:3],grb((255,37,6)))
        self.assertIsNot(m._tx,m.buf)
        self.assertEqual(m.buf[:3],grb((255,102,51)))
        m._parallel_mix = True
        m._out = Output()
        self.app.light.level = 9
        m.show()
        first = m._out.pending
        m.set_pixel_in_serial(0,(97,223,136))
        m.show()
        self.assertIsNot(m._out.pending,first)
        self.assertEqual(first[:3],grb((9,1,0)))
        self.assertEqual(m._out.pending[:3],grb((1,7,3)))

    def test_optional_linear_and_rgbw(self):
        for config in [dict(COLOR_PROFILE=False),dict(BPP=4)]:
            with patch.multiple(plhw,**config):
                app = self.boot()
                m = app.display.m
                self.assertEqual(app.status()["color_profile"],"linear")
                m.set_pixel_in_serial(0,(255,102,51,255))
                self.assertEqual(m.show()[:m.bpp],bytes((5,12,2,12))[:m.bpp])

    def test_safe_buffers_and_error_cleanup(self):
        for data,level in ((b"abc",1),(bytearray(2),255),(bytearray(3),-1),
                           (bytearray(3),256),(bytearray(3),True)):
            with self.assertRaises(ValueError):
                plcolor.apply(data,level)
        with self.assertRaises(ValueError):
            self.m._compose(self.m.buf)
        self.m.master = 22
        with patch.object(pixelled.PanelMatrix,"_compose",side_effect=ValueError("test")):
            with self.assertRaises(ValueError):
                self.m.show()
        self.assertEqual(self.m.master,22)
