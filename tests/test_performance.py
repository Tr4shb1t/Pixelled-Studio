"""Frame clock, bounded memory, MCP and upgrade compatibility."""
import io
import json
import os
import tempfile
import unittest
from unittest.mock import patch
import zipfile
import sys
import pixelled
from studio import MODULES, ROOT, package

sys.path.insert(0,str(ROOT / "pico"))
import planim
from plapp import App
from plmcp import MCP, TOOLS, schema
from plstore import Slots


class StudioPerformance(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(os.chdir,os.getcwd())
        os.chdir(tmp.name)
        self.app=App(pixelled,Slots(),None,64,lambda:None)
        self.d=self.app.display

    def test_deadlines(self):
        d=self.d
        with patch("pldisplay.ticks_ms",return_value=0) as clock:
            d.scene(dict(mode="effect",effect="fly",ms=16))
            self.assertIsNone(self.app.status()["fps"])
            for i in range(60):
                clock.return_value=d.due
                self.assertGreaterEqual(d.tick(),1)
            self.assertEqual(clock.return_value,1000)
            self.assertEqual(d.fps,60)
            clock.return_value=1500
            d.tick()
            self.assertEqual(d.frame,62)
            self.assertGreater(d.due,1500)
            d.scene(dict(mode="stop"))
            self.assertEqual(d.fps,0)
            d.scene(dict(mode="resume"))
            self.assertIsNone(d.fps)
            d.scene(dict(mode="off"))
            self.assertEqual(d.fps,0)

    def test_rollover(self):
        def diff(a,b):
            return ((a-b+2048)%4096)-2048
        with patch("pldisplay.ticks_ms",return_value=4050) as clock, \
             patch("pldisplay.ticks_add",side_effect=lambda a,b:(a+b)%4096), \
             patch("pldisplay.ticks_diff",side_effect=diff):
            self.d.scene(dict(mode="scroll",text="W",ms=50))
            for n in range(1,21):
                clock.return_value=(4050+50*n)%4096
                self.d.tick()
            self.assertEqual(self.d.fps,20)

    def test_actual_rate(self):
        with patch("pldisplay.ticks_ms",return_value=0) as clock:
            self.d.program("def draw(m,frame,state): return 16")
            for n in range(1,26):
                clock.return_value=40*n
                self.d.tick()
            self.assertEqual(self.d.fps,25)
            self.d.brightness(dict(brightness=9))
            self.assertEqual(self.d.frame,26)

    def test_mcp(self):
        m=MCP(self.app)
        m.configure(dict(enabled=True,tools=list(TOOLS),digest="a"*64))
        for tool in ("panel_text","panel_animation","panel_effect","panel_speed"):
            self.assertEqual(schema(tool)["inputSchema"]["properties"]["ms"]["minimum"],16)
        m.call("panel_effect",dict(effect="stars",ms=16))
        status=json.loads(m.call("panel_status",{})["content"][0]["text"])
        for k in ("viper","parallel_mix","fps","frame_ms","free"):
            self.assertIn(k,status)
        self.assertEqual(status["frame_ms"],16)
        with self.assertRaises(ValueError):
            m.call("panel_speed",dict(ms=15))
        m.call("panel_speed",dict(ms=17))
        self.assertEqual(self.d.delay,17)

    def test_cache(self):
        for data in (dict(packed=["3.507X2.","2X510."]),dict(frames=[["X.X"],[".X","X."]])):
            obj=dict(mode="animation",palette={"X":"532abc"},ms=16,**data)
            self.d.scene(obj)
            cached=self.d.spec[2]
            self.assertIsNotNone(cached[4])
            with patch.object(planim.gc,"mem_free",return_value=1000,create=True):
                fallback=planim.prepare(obj)
            self.assertIsNone(fallback[4])
            for t in (0,1):
                m=self.d.m
                m.clear()
                planim.render(m,cached,t)
                expected=bytes(m.buf)
                m.clear()
                planim.render(m,fallback,t)
                self.assertEqual(expected,bytes(m.buf))

    def test_first_packed_scene_cache(self):
        # A cold import and run validation can leave reclaimable objects on
        # the heap. Eight 32x16 frames need 12 KiB plus 32 KiB headroom.
        obj = dict(mode="animation", ms=16, palette={"X":"ff4030"},
                   packed=["X511.", "511.X"]*4)
        self.d.scene(dict(mode="pixels", rgb="ff6633"*512))
        for available, expected in ((45056, True), (45055, False)):
            free = [31000]
            def collect():
                # The last scene must no longer hold its buffers at retry time.
                if self.d.raw is obj and self.d.spec[2][4] is None:
                    free[0] = available
            with patch.object(planim.gc, "mem_free", lambda: free[0], create=True), \
                 patch.object(planim.gc, "collect", collect):
                self.d.scene(obj)
                self.assertEqual(self.d.spec[2][4] is not None, expected)
                self.assertIs(self.d.motion()["cached"], expected)
                self.assertEqual(self.d.delay, 16)
                if expected:
                    with patch.object(planim, "runs", side_effect=AssertionError):
                        for _ in range(8):
                            self.d.draw()

    def test_cache_retry_bounded(self):
        obj = dict(mode="animation", ms=16, palette={"X":"ff4030"},
                   packed=["X511.", "511.X"]*4)
        with patch.object(planim, "rasters", side_effect=[None, MemoryError()]) as build:
            self.d.scene(obj)
            for _ in range(10):
                self.d.draw()
            self.assertEqual(build.call_count, 2)
            self.assertFalse(self.d.motion()["cached"])
            self.assertEqual(self.d.frame, 11)
        with patch.object(planim, "rasters", wraps=planim.rasters) as build:
            self.d.scene(obj)
            self.assertTrue(self.d.motion()["cached"])
            self.assertEqual(build.call_count, 1)

    def test_boundary(self):
        for scene in [dict(mode="led",ops=[["dot",None,[0],[0],[1],[2],[3]]]),
                      dict(mode="effect",effect="pulse"),dict(mode="scroll",text="A")]:
            self.d.scene(dict(scene,ms=16))
            self.assertEqual(self.d.delay,16)
            for ms in (True,15,-1,16.0):
                with self.assertRaises(ValueError):
                    self.d.scene(dict(scene,ms=ms))

    def test_module_sets(self):
        def data(version,native):
            buf=io.BytesIO()
            with zipfile.ZipFile(buf,"w") as z:
                for mod in MODULES:
                    if mod=="_native" and not native:
                        continue
                    z.writestr("pixelled/"+mod+".py",version)
            return buf.getvalue()
        self.assertEqual(len(package(data("1.1.0",False))),10)
        self.assertEqual(len(package(data("1.2.0",True))),11)
        with self.assertRaises(ValueError):
            package(data("1.2.0",False))

    def test_multicolor_heartbeat(self):
        m = self.d.m
        symbols = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdef"
        palette = {c:"%06x"%((i*327103+0x987635)%0x1000000)
                   for i,c in enumerate(symbols)}
        for rows, x, y, pal in (([symbols]*16,0,0,palette),
                                ([".aB","f.X"],9,5,palette),
                                (["..."],1,1,{})):
            scene = dict(mode="effect",effect="pulse",ms=16,rows=rows,
                         palette=pal,x=x,y=y)
            spec = planim.prepare(scene)
            pixels = spec[-1][2]
            self.assertEqual(len(pixels),3*len(rows)*len(rows[0]))
            self.assertEqual(len(spec[-1][3]),len(set(planim.BEAT)))
            for t,level in enumerate(planim.BEAT):
                m.clear()
                for j,row in enumerate(rows):
                    for i,c in enumerate(row):
                        if c!=".":
                            rgb=bytes.fromhex(pal[c])
                            m.set_pixel(x+i,y+j,tuple(v*level//255 for v in rgb))
                expected=bytes(m.buf)
                m.clear()
                with patch.object(m,"set_pixel",side_effect=AssertionError), \
                     patch.object(m,"set_pixel_bitmap_rgb",wraps=m.set_pixel_bitmap_rgb) as bitmap:
                    planim.render(m,spec,t)
                    bitmap.assert_called_once()
                    self.assertIs(bitmap.call_args.args[4],pixels)
                self.assertEqual(bytes(m.buf),expected,t)

    def test_heartbeat_fragmented_heap(self):
        rows = ["AB."*10+"BA", ".BA"*10+"A."]*8
        scene = dict(mode="effect",effect="pulse",ms=16,rows=rows,
                     palette={"A":"f70901","B":"1365ae"})
        full = planim.prepare(scene)
        m = self.d.m
        for fail_at in (1,2):
            attempts = 0
            def alloc(n):
                nonlocal attempts
                if n == 1536:
                    attempts += 1
                    if attempts == fail_at:
                        raise MemoryError
                return bytearray(n)
            with patch.object(planim,"bytearray",alloc,create=True):
                tiled = planim.prepare(scene)
            self.assertEqual(len(tiled[-1][2]),96)
            for t in range(len(planim.BEAT)):
                m.clear()
                planim.render(m,full,t)
                expected = bytes(m.buf)
                m.clear()
                planim.render(m,tiled,t)
                self.assertEqual(bytes(m.buf),expected)

    def test_particles(self):
        # Render against the original per-pixel formulas, including collisions,
        # the pause between meteors and the frame counter rollover.
        m = self.d.m
        w, h = m.width, m.height
        color = (171, 49, 237)
        for kind in ("snow", "stars"):
            for count in (1, 24, 64):
                data = planim.prepare(dict(mode="effect",effect=kind,
                                           color="ab31ed",density=count))
                for t in (0,1,5,16,31,32,36,37,67,68,543,959,9999999,0):
                    m.clear()
                    if kind=="snow":
                        m.set_pixel_bitmap_rgb(0,0,w,h,planim.background())
                    for i in range(count):
                        x = 13*i+2*i*i
                        if kind=="snow":
                            step = t//(1+i%3)
                            m.set_pixel((x+step//5)%w,(7*i+i//4+step)%h,
                                        planim.shade(color,255-60*(i%3)))
                        else:
                            m.set_pixel(x%w,(9*i+i//3)%h,
                                        planim.shade(color,42+13*abs((t+7*i)%32-16)))
                    if kind=="stars":
                        for j in range(6):
                            x = t%(2*w+4)-j
                            if 0<=x<w:
                                m.set_pixel(w-1-x,min(h-1,1+x//3),
                                            planim.shade(color,255-43*j))
                    expected=bytes(m.buf)
                    m.clear()
                    with patch.object(m,"set_pixel",side_effect=AssertionError), \
                         patch.object(m,"set_pixel_bitmap_rgb",wraps=m.set_pixel_bitmap_rgb) as bitmap:
                        planim.render(m,data,t)
                        bitmap.assert_called_once()
                    self.assertEqual(bytes(m.buf),expected,(kind,count,t))
