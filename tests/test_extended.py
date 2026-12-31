"""Integration with Pixelled's real in-memory matrix and temporary flash files."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import pixelled
from studio import ROOT
sys.path.insert(0,str(ROOT/"pico"))
from plapp import App
from plmcp import MCP, TOOLS, EXTRA, schema
from plstore import Slots


class Extended(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(os.chdir,os.getcwd())
        os.chdir(tmp.name)
        self.app=App(pixelled,Slots(),None,64,lambda:None)
        self.d=self.app.display
        self.m=MCP(self.app)
        self.grant(TOOLS)
        timer=patch("pldisplay.ticks_ms",return_value=0)
        self.now=timer.start()
        self.addCleanup(timer.stop)
        t=patch("plcanvas.ticks_ms",self.now)
        t.start()
        self.addCleanup(t.stop)

    def grant(self,names):
        self.m.configure(dict(enabled=True,tools=list(names),digest="ab"*32))

    def go(self,name,**args):
        r=self.m.call("panel_"+name,args)["content"][0]["text"]
        return None if r=="OK" else json.loads(r)

    def at(self,ms):
        self.now.return_value=ms
        self.d.draw()

    def screen(self):
        return self.go("snapshot")["rgb"]

    def solid(self,c,slot=None):
        self.go("gradient",start=c,end=c)
        if slot:
            self.go("store",action="save",slot=slot)

    def test_switch_with_fragmented_heap(self):
        import pldisplay
        self.go("animation",frames=[["x."],[".x"]],palette={"x":"abcdef"})
        new=dict(mode="effect",effect="snow")
        with patch("pldisplay.validate",side_effect=[MemoryError(),ValueError()]):
            with self.assertRaises(ValueError):
                self.d.scene(new)
        self.assertIsNone(self.d.spec[2][4])
        self.at(100)
        self.assertIn("abcdef",self.screen())
        self.go("animation",frames=[["x."],[".x"]],palette={"x":"abcdef"})
        with patch("pldisplay.validate",side_effect=[MemoryError(),pldisplay.validate(new,self.d.m,64,10)]):
            self.d.scene(new)
        self.assertEqual(self.d.mode,"effect")

    def test_scopes(self):
        self.assertEqual(len(set(TOOLS)),28)
        self.assertEqual(len(EXTRA),19)
        self.assertLess(len(json.dumps([schema(n) for n in TOOLS])),30000)
        self.grant(TOOLS[:9])
        self.assertEqual(MCP(self.app).allowed,list(TOOLS[:9]))
        for n in EXTRA:
            with self.assertRaisesRegex(ValueError,"disabled"):
                self.m.call(n,{})
        self.grant(["panel_info"])
        self.assertEqual(self.go("info")["block_pixels"],128)
        self.app.slots.pending=True
        with self.assertRaisesRegex(ValueError,"progress"):
            self.go("info")

    def test_drawing_and_readback(self):
        self.solid("123456")
        self.go("canvas",x=30,y=15,rows=[".b"],palette={"b":"2122fe"})
        self.assertEqual(self.screen(),"123456"*511+"2122fe")
        self.go("shift",dx=1,dy=1,wrap=True)
        self.assertEqual(self.screen(),"2122fe"+"123456"*511)
        self.go("shift",dx=-1,dy=0)
        self.assertEqual(self.screen(),("123456"*31+"000000")*16)
        self.go("gradient",axis="y",start="000000",end="ffffff")
        self.assertEqual(self.screen()[-6:],"ffffff")
        for shape,args in (("line",dict(x2=4,y2=3)),("rect",dict(width=5,height=6,fill=True)),
                           ("dot",{}),("circle",dict(radius=2,fill=True))):
            self.go("draw",shape=shape,color="ff2233",x=2,y=2,**args)
            self.assertEqual(self.screen()[396:402],"ff2233")
        before=self.screen()
        with self.assertRaises(ValueError):
            self.go("canvas",x=31,rows=["xx"],palette={"x":"ffffff"})
        self.assertEqual(before,self.screen())
        self.go("brightness",brightness=1)
        self.assertEqual(before,self.screen())
        with self.assertRaises(ValueError):
            self.d.save()
        self.assertFalse(Path("pl.start").exists())

    def test_layers_and_midnight(self):
        self.solid("000000")
        self.go("clock",time="23:59:59",layer=1)
        self.go("ticker",text="TEST",width=8,x=5,y=6,layer=2,ms=50)
        self.go("sprite",x=30,y=12,rows=["x"],palette={"x":"1234ff"},ms=100,layer=3)
        self.at(200)
        pixels=self.screen()
        self.assertEqual(pixels[(32*12+30)*6:][:6],"1234ff")
        self.assertTrue(any(pixels[32*6*6:32*11*6].strip("0")))
        for row in range(6,11):
            s=pixels[row*192:][:192]
            self.assertFalse((s[:30]+s[78:]).strip("0"))
        self.at(1000)
        self.assertEqual(self.d.live.items[0].step,0)
        self.go("layers",action="remove",layer=3)
        self.assertEqual(self.go("layers",action="list")["layers"],["clock","ticker",None])
        self.go("weather",layer=3,y=11,condition="rain",celsius=-5)
        self.go("progress",y=7,width=10,height=1,percent=50,layer=2,color="00ff00")
        self.assertEqual(self.screen()[7*192:][:30],"00ff00"*5)
        self.go("draw",shape="dot",x=0,y=0,color="ff1234")
        self.go("layers",action="clear")
        self.assertEqual(self.screen(),"ff1234"+"000000"*511)
        self.go("off")
        self.assertIsNone(self.d.live)

    def test_ticker_mask_and_clock_cache(self):
        from plcanvas import Overlay
        m=self.d.m
        for width in (1,3,7,8,9,17,31,32):
            x=32-width
            ticker=Overlay("ticker",dict(text="A:Ä5",x=x,y=2,width=width,ms=50,color="abcdef"))
            for col in range(ticker.cycle+1):
                m.clear()
                ticker.draw(m,col*50)
                actual=bytes(m.buf)
                m.clear()
                m.set_text(x+width-col%ticker.cycle,2,"A:Ä5",(171,205,239),font="mini")
                for y in range(2,7):
                    for j in range(x):
                        m.set_pixel(j,y,(0,0,0))
                self.assertEqual(actual,bytes(m.buf),(width,col))
        clock=Overlay("clock",dict(time="23:59:58",x=2,y=3,color="abc123"))
        for t,label in ((0,"23:59"),(1000,"23:59"),(2000,"00:00"),(362000,"00:06")):
            m.clear()
            clock.draw(m,t)
            actual=bytes(m.buf)
            m.clear()
            m.set_text(2,3,label,(171,193,35),font="mini")
            self.assertEqual(actual,bytes(m.buf))

    def test_snapshot_and_sprite_wiring(self):
        import plcanvas
        from pldisplay import Brightness,matrix
        import plhw
        for bpp in (3,4):
            for rows in (True,False):
                with patch.object(plhw,"BPP",bpp), patch.object(plhw,"ROWS",rows):
                    m=matrix(pixelled,None,Brightness(64))
                for y in range(16):
                    for x in range(32):
                        m.set_pixel(x,y,(x,y,9,97))
                before=bytes(m.buf)
                spr=plcanvas.Overlay("sprite",dict(x=30,y=7,rows=[".b","a."],
                    palette={"a":"fe10cc","b":"000000"},ms=40))
                spr.draw(m,0)
                data=plcanvas.snapshot(m)
                actual=bytes(m.buf)
                m.buf[:]=before
                m.set_pixel(31,7,(0,0,0))
                m.set_pixel(30,8,(254,16,204))
                self.assertEqual(actual,bytes(m.buf))
                expected=bytearray()
                for y in range(16):
                    for x in range(32):
                        expected.extend(m.get_pixel(x,y)[0][:3])
                self.assertEqual(data,expected)
                with patch.object(m,"index",side_effect=AssertionError("cache miss")):
                    self.assertEqual(plcanvas.snapshot(m),expected)
                    spr.draw(m,40)

    def test_slot_safety_and_upload(self):
        self.solid("010203",1)
        f=Path("pl.pic1")
        before=f.read_bytes()
        args=dict(slot=1,ms=100,count=2,rgb="aa3344"*128)
        with self.assertRaises(ValueError):
            self.go("upload",index=0,block=0,**args)
        args["replace"]=True
        self.assertFalse(self.go("upload",index=0,block=0,**args)["stored"])
        with self.assertRaises(ValueError):
            self.go("upload",index=0,block=2,**args)
        self.assertEqual(f.read_bytes(),before)
        for b in (1,2,3):
            self.go("upload",index=0,block=b,**args)
        self.assertEqual(f.read_bytes(),before)
        args["rgb"]="45ff45"*512
        self.assertTrue(self.go("upload",index=1,**args)["stored"])
        self.go("play",slot=1)
        self.assertEqual(self.screen(),"aa3344"*512)
        with self.assertRaises(ValueError):
            self.go("store",slot=1,action="delete")
        self.at(100)
        self.assertEqual(self.screen(),args["rgb"])
        self.at(200)
        self.assertEqual(self.screen(),"aa3344"*512)
        self.go("off")
        self.assertEqual(self.go("store",action="list")["slots"],[dict(slot=1,frames=2,ms=100)])
        self.go("store",slot=1,action="delete")
        self.assertFalse(f.exists())

    def test_live_delays_are_relative_to_render_start(self):
        for i in range(2):
            self.go("upload",slot=2,index=i,count=2,ms=160,rgb=("ff0000","001122")[i]*512)
        self.go("play",slot=2)
        d=self.d
        self.assertEqual(d.due,160)
        # 20 ms late: the player already reduced the next wait to 140 ms.
        self.now.return_value=180
        d.tick()
        self.assertEqual(d.live.current,(2,1))
        self.assertEqual(d.due,320)
        self.now.return_value=300
        d.tick()
        self.assertEqual(d.frame,2)
        for i in range(2,20):
            self.now.return_value=160*i + (i*7)%29
            d.tick()
            self.assertEqual(d.due,(i+1)*160)
            self.assertEqual(d.live.current,(2,i%2))
        self.assertEqual(d.frame,20)
        self.assertAlmostEqual(d.fps,6.25,delta=0.25)

    def test_playlist_deadlines_and_overlay_deadlines(self):
        self.solid("aa1122",1)
        self.solid("113355",2)
        self.go("playlist",slots=[1,2],seconds=2)
        self.now.return_value=1013
        self.d.tick()
        self.assertEqual(self.d.due,2000)
        self.now.return_value=2000
        self.d.tick()
        self.assertEqual(self.d.live.current,(2,0))
        self.go("ticker",text="TEST",ms=95)
        self.now.return_value=2110
        self.d.tick()
        self.assertEqual(self.d.due,2190)

    def test_maximum_animation(self):
        for i in range(64):
            r=self.go("upload",slot=8,index=i,count=64,ms=40,rgb=("%02x0000"%i)*512)
            self.assertEqual(r["stored"],i==63)
        self.assertEqual(Path("pl.pic8").stat().st_size,98312)
        self.go("play",slot=8)
        self.at(2520)
        self.assertEqual(self.screen(),"3f0000"*512)
        self.at(2560)
        self.assertEqual(self.screen(),"000000"*512)

    def test_playlist_fade_schedule(self):
        self.solid("ff0000",1)
        self.solid("0000ff",2)
        self.go("transition",slot=1,duration_ms=500)
        self.at(250)
        self.assertEqual(self.screen(),"7f0080"*512)
        self.at(500)
        self.assertEqual(self.screen(),"ff0000"*512)
        self.go("playlist",slots=[1,2],seconds=2)
        self.at(2500)
        self.assertEqual(self.screen(),"0000ff"*512)
        self.at(4500)
        self.assertEqual(self.screen(),"ff0000"*512)
        self.go("schedule",time="23:59:59",entries=[dict(at="15:00",slot=1),dict(at="00:00",slot=2)])
        self.assertEqual(self.screen(),"ff0000"*512)
        self.at(5500)
        self.assertEqual(self.screen(),"0000ff"*512)
        with self.assertRaises(ValueError):
            self.go("store",action="save",slot=1,replace=True)
        self.go("schedule",time="00:00:00",entries=[dict(at="12:00",slot=1),dict(at="01:00",slot=2)])
        self.assertEqual(self.screen(),"ff0000"*512)

    def test_bounded_commands(self):
        self.go("program",ms=50,ops=[["dot",None,["frame",32,"%"],[0],[1],[2],[3]]])
        self.at(50)
        self.assertEqual(self.screen()[:12],"000000010203")
        for n,params in (("program",dict(ms=16,ops=[["import",None]])),
                         ("clock",dict(time="24:00:00")),("clock",dict(time="00:60:00")),
                         ("gradient",dict(start="zzzzzz",end="ababab")),
                         ("ticker",dict(y=12,text="HEY")),("sprite",dict(rows=["x"*9]*8,palette={"x":"abcdef"})),
                         ("schedule",dict(time="02:03:04",entries=[dict(slot=1,at="02:00")]*2)),
                         ("store",dict(action="delete",slot=True)),("play",dict(slot="../")),
                         ("playlist",dict(slots=[False],seconds=1)),("info",dict(code="x")),
                         ("upload",dict(slot=1,index=0,count=2,ms=40,rgb="zz"*1536))):
            with self.subTest(n=n),self.assertRaises(ValueError):
                self.go(n,**params)
        self.assertEqual(self.d.mode,"led")
        self.assertFalse(Path("pl.pic.tmp").exists())

    def test_examples_in_both_mcp_guides(self):
        # Exercise the documented calls on a 32 x 16 in-memory display.
        import re
        for guide in ("MCP.md", "MCP.de.md"):
            doc = (ROOT / guide).read_text(encoding="utf-8")
            rows = re.findall(r"^\| `(panel_\w+)` \| ([^|]+) \|", doc, re.M)
            self.assertCountEqual([name for name, _ in rows], TOOLS)
            for name, example in rows:
                with self.subTest(guide=guide, tool=name):
                    if name == "panel_upload":
                        self.assertIn('call("panel_upload"', doc)
                        for index, color in enumerate(("401000", "002040")):
                            for block in range(4):
                                self.go("upload", slot=2, index=index, block=block,
                                        count=2, ms=400, rgb=color * 128)
                    else:
                        self.go(name[6:], **json.loads(example.strip("`")))
            self.go("off")
            for slot in (1, 2):
                self.go("store", action="delete", slot=slot)
