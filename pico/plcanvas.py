"""MCP compositing. One frozen base and at most three timed overlays."""
import binascii
from plhw import W,H
from pldisplay import normal,ticks_ms,ticks_diff
from planim import bitmap,colors,rgb,reflect,check


def offsets(m):
    # The wiring is immutable for the lifetime of a Studio matrix. Keep one
    # table shared by readback and moving sprites (2 bytes per logical LED).
    table=getattr(m,"_studio_offsets",None)
    if table is None:
        from array import array
        table=array("H")
        for y in range(H):
            for x in range(W):
                table.append(m.index(x,y)*m.bpp)
        m._studio_offsets=table
    return table


def snapshot(m):
    # Convert GRB(W) in physical wiring order to row-major logical RGB.
    out=bytearray(3*W*H)
    p=0
    buf=m.buf
    for i in offsets(m):
        out[p]=buf[i+1]
        out[p+1]=buf[i]
        out[p+2]=buf[i+2]
        p+=3
    return out


def mini_bitmap(text,pad=0):
    # The mini font uses three bits per character plus one space. Pack two
    # glyphs into each byte. Pad the ticker on both sides for clipped reads.
    from pixelled.fonts import glyph
    pitch=(len(text)+1)//2+2*pad
    data=bytearray(5*pitch)
    for i,ch in enumerate(text):
        p=pad+i//2
        shift=4*(i&1)
        for row in glyph(ch,"mini")[2]:
            data[p]|=(row&224)>>shift
            p+=pitch
    return data


def seconds(s,full=True):
    check(type(s) is str and len(s)==(8 if full else 5) and s[2]==":"
          and (not full or s[5]==":"),"Use HH:MM:SS or HH:MM")
    n=0
    for i in range(0,len(s),3):
        part=s[i:i+2]
        check(all("0"<=c<="9" for c in part) and int(part)<(24 if i==0 else 60),"Invalid time")
        n=n*60+int(part)
    return n if full else n*60


def size(x,y,w,h):
    check(x+w<=W and y+h<=H,"Outside panel")


def sprite(a):
    pal=colors(a["palette"])
    rows=bitmap(a["rows"],pal)
    size(a.get("x",0),a.get("y",0),len(rows[0]),len(rows))
    return rows,pal


def paint(m,k,a):
    x,y=a.get("x",0),a.get("y",0)
    if k=="canvas":
        rows,pal=sprite(a)
        for j,row in enumerate(rows):
            for i,c in enumerate(row):
                if c!=".":
                    m.set_pixel(x+i,y+j,pal[c])
    elif k=="shift":
        pixels=snapshot(m)
        dx,dy=a["dx"],a["dy"]
        m.clear()
        if a.get("wrap"):
            dx,dy=dx%W,dy%H
            for i in (dx,dx-W):
                for j in (dy,dy-H):
                    m.set_pixel_bitmap_rgb(i,j,W,H,pixels)
        else:
            m.set_pixel_bitmap_rgb(dx,dy,W,H,pixels)
    elif k=="gradient":
        w,h=a.get("width",W-x),a.get("height",H-y)
        size(x,y,w,h)
        c,b=rgb(a["start"]),rgb(a["end"])
        if a.get("axis","x")=="x":
            for j in range(h):
                m.set_pixel_line_gradient_horizontal(x,y+j,w,c,b)
        else:
            for i in range(w):
                m.set_pixel_line_gradient_vertical(x+i,y,h,c,b)
    else:
        c=rgb(a["color"])
        fill=a.get("fill",False)
        shape=a["shape"]
        if shape=="dot":
            m.set_pixel(x,y,c)
        elif shape=="line":
            m.set_pixel_line(x,y,a["x2"],a["y2"],c)
        elif shape=="circle":
            m.set_pixel_circle(x,y,a["radius"],c,fill=fill)
        else:
            size(x,y,a["width"],a["height"])
            m.rect(x,y,a["width"],a["height"],c,fill=fill)


ICONS={"sun":b"\x20\x70\xf8\x70\x20","cloud":b"\x00\x30\x78\xf8\x00",
       "rain":b"\x30\x78\xf8\x00\x50","snow":b"\xa8\x70\xf8\x70\xa8"}


class Overlay:
    def __init__(self,k,a):
        self.kind=k
        self.x=x=a.get("x",0)
        self.y=y=a.get("y",0)
        self.color=rgb(a.get("color","40e9bb"))
        self.period=0
        self.step=0
        self.last=ticks_ms()
        self.rest=0
        if k=="ticker":
            self.w=a.get("width",W-x)
            size(x,y,self.w,5)
            text=normal(a["text"])
            self.stride=(self.w+7)//8
            self.strip=mini_bitmap(text,self.stride)
            self.mask=bytearray(5*self.stride)
            self.last_col=-1
            self.period=a.get("ms",90)
            self.cycle=self.w+4*len(text)
        elif k=="clock":
            size(x,y,19,5)
            self.period=1000
            self.minute=-1
            self.step=seconds(a["time"])
            self.cycle=86400
        elif k=="weather":
            self.text=str(a["celsius"])+"C"
            size(x,y,5+4*len(self.text),5)
            self.icon=ICONS[a["condition"]]
        elif k=="progress":
            self.w=a.get("width",W-x)
            self.h=a.get("height",2)
            size(x,y,self.w,self.h)
            self.done=(self.w*a["percent"]+50)//100
        else:
            rows,pal=sprite(a)
            self.w,self.h=len(rows[0]),len(rows)
            self.dx=a.get("dx",1)
            self.dy=a.get("dy",0)
            check((self.dx and self.w<W) or (self.dy and self.h<H),"No room to move")
            self.period=a.get("ms",120)
            self.cycle=2*max(1,W-self.w)*max(1,H-self.h)
            check(sum(c!="." for row in rows for c in row)<=64,"Max 64 sprite pixels")
            self.dots=[(j*W+i,pal[c]) for j,row in enumerate(rows) for i,c in enumerate(row) if c!="."]
            check(0<len(self.dots)<=64,"Use 1..64 sprite pixels")

    def draw(self,m,now):
        if self.period:
            elapsed=max(0,ticks_diff(now,self.last))+self.rest
            self.last=now
            self.step=(self.step+elapsed//self.period)%self.cycle
            self.rest=elapsed%self.period
        t,x,y,c=self.step,self.x,self.y,self.color
        if self.kind=="clock":
            minute=t//60
            if minute!=self.minute:
                self.mask=mini_bitmap("%02d:%02d"%(minute//60,minute%60))
                self.minute=minute
            m.set_pixel_bitmap(x,y,19,5,self.mask,c)
        elif self.kind=="weather":
            m.set_pixel_bitmap(x,y,5,5,self.icon,c)
            m.set_text(x+6,y,self.text,c,font="mini")
        elif self.kind=="progress":
            m.rect(x,y,self.w,self.h,(6,9,16),fill=True)
            if self.done:
                m.rect(x,y,self.done,self.h,c,fill=True)
        elif self.kind=="ticker":
            # Move the 5-row window only when the text advances. Pixelled
            # draws the entire visible mask in one bitmap operation.
            if t!=self.last_col:
                src,dst,n=self.strip,self.mask,self.stride
                col=n*8-self.w+t
                shift=col&7
                p=col//8
                skip=len(src)//5-n
                q=0
                for j in range(5):
                    for i in range(n):
                        dst[q]=((src[p]<<shift)&255)|(src[p+1]>>(8-shift))
                        q+=1
                        p+=1
                    p+=skip
                self.last_col=t
            m.set_pixel_bitmap(x,y,self.w,5,self.mask,c)
        else:
            left=reflect(x+t*self.dx,W-self.w)
            top=reflect(y+t*self.dy,H-self.h)
            origin=top*W+left
            table,buf=offsets(m),m.buf
            white=m.bpp==4
            # The Studio framebuffer stores full-level GRB(W). Master
            # brightness and the hardware limit still apply in show().
            for pos,color in self.dots:
                i=table[origin+pos]
                buf[i]=color[1]
                buf[i+1]=color[0]
                buf[i+2]=color[2]
                if white:
                    buf[i+3]=0


class Layers:
    def __init__(self,base,items):
        self.base=base
        self.items=items

    def draw(self,m,now):
        m.buf[:]=self.base
        wait=0
        for item in self.items:
            if item:
                item.draw(m,now)
                if item.period:
                    due=max(16,item.period-item.rest)
                    wait=min(wait,due) if wait else due
        return wait


def call(d,k,a):
    m=d.m
    if k=="snapshot":
        return dict(width=W,height=H,rgb=binascii.hexlify(snapshot(m)).decode())
    current=d.live if d.mode=="layers" else None
    items=current.items[:] if current else [None,None,None]
    if k=="layers" and a["action"]=="list":
        return {"layers":[item.kind if item else None for item in items]}
    base=current.base if current else bytes(m.buf)
    if k=="layers":
        check(current is not None,"No active layers")
        if a["action"]=="remove":
            items[a["layer"]-1]=None
        else:
            items=[None,None,None]
    elif k in ("canvas","draw","gradient","shift"):
        # Never publish a partial patch when validation fails.
        original=bytes(m.buf)
        try:
            m.buf[:]=base
            paint(m,k,a)
            base=bytes(m.buf)
        finally:
            m.buf[:]=original
    else:
        overlay=Overlay(k,a)
        if "layer" not in a:
            items=[None,None,None]
            base=bytes(len(m.buf))
        items[a.get("layer",1)-1]=overlay
    d.run_live("layers",Layers(base,items))
