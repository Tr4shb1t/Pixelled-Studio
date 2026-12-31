"""Bounded RGB motion for the selected panel. All input is data."""
import binascii
import gc
from plhw import W,H
try:
    import framebuf
except ImportError:
    framebuf = None

EFFECTS = ("pulse", "snow", "stars", "bounce", "fly")
HEART = ("..RRR...RRR..", ".RRRRR.RRRRR.", "RRRRRRRRRRRRR",
         "RRRRRRRRRRRRR", "RRRRRRRRRRRRR", ".RRRRRRRRRRR.",
         "..RRRRRRRRR..", "...RRRRRRR...", "....RRRRR....",
         ".....RRR.....", "......R......")
BUG = ("..R...R..", "...R.R...", "..RRRRR..", ".R.RRR.R.",
       "RRRRRRRRR", "R.RRRRR.R", "..R...R..")
BEAT = (90,120,190,255,190,125,155,205,158,113,96,90,90,90,90,90)


def check(ok, msg="Invalid animation"):
    if not ok:
        raise ValueError(msg)


def integer(n, low, high):
    check(type(n) is int and low <= n <= high, "Integer outside allowed range")
    return n


def rgb(s):
    check(type(s) is str and len(s)==6 and all(c in "0123456789abcdefABCDEF" for c in s),
          "Color must be RRGGBB")
    return tuple(binascii.unhexlify(s))


def colors(p, packed=False):
    check(type(p) is dict and len(p)<=32, "Max 32 colors")
    result = {}
    for c in p:
        check(type(c) is str and len(c)==1 and c!="." and 33<=ord(c)<=126
              and not (packed and "0"<=c<="9"), "Invalid palette symbol")
        result[c] = rgb(p[c])
    return result


def bitmap(rows, pal):
    check(type(rows) is list and 1<=len(rows)<=H and type(rows[0]) is str)
    w = len(rows[0])
    check(1<=w<=W)
    for row in rows:
        check(type(row) is str and len(row)==w, "Rows must have equal width")
        for c in row:
            check(c=="." or c in pal, "Missing palette symbol")
    return rows


def runs(data):
    n = 0
    for ch in data:
        if "0"<=ch<="9":
            n = n*10+ord(ch)-48
            check(0<n<=512)
        else:
            yield n or 1, ch
            n = 0
    check(n==0, "Incomplete run")


def rasters(frames, pal, packed):
    # Limit the retained cache to eight 32x16 RGB frames. Leave space for
    # network requests, native code and the previous scene during a switch.
    needed = 3*W*H*len(frames)
    if needed > 12288 or (hasattr(gc,"mem_free") and gc.mem_free() < needed+32768):
        return None
    try:
        images = []
        colors = {key:bytes(value) for key,value in pal.items()}
        for frame in frames:
            if packed:
                data = bytearray(3*W*H)
                pos = 0
                for n, c in runs(frame):
                    end = pos+3*n
                    if c != ".":
                        data[pos:end] = colors[c]*n
                    pos = end
            else:
                data = raster(frame, colors)
            images.append(data)
        return images
    except MemoryError:
        return None


def raster(rows, colors):
    data = bytearray(3*len(rows)*len(rows[0]))
    pos = 0
    for row in rows:
        for c in row:
            if c != ".":
                data[pos:pos+3] = colors[c]
            pos += 3
    return data


def background():
    data = bytearray(3*W*H)
    for i in range(W):
        a=min(H-1,H*7//16+abs(i-W//5),H*6//16+abs(i-W*23//32))
        for j in range(a,H):
            c=(160,204,238) if j==a and a<=H*9//16 else ((30,54,104) if j-a<4 else (17,25,60))
            pos = 3*(j*W+i)
            data[pos:pos+3] = bytes(c)
    return data


def prepare(obj):
    mode = obj["mode"]
    integer(obj.get("ms",120),16,2000)
    if mode=="animation":
        check(all(k in ("mode","frames","packed","palette","ms","loop") for k in obj))
        check(type(obj.get("loop",True)) is bool and ("frames" in obj)!=("packed" in obj))
        packed = "packed" in obj
        frames = obj["packed" if packed else "frames"]
        check(type(frames) is list and 2<=len(frames)<=24, "Use 2 to 24 frames")
        pal = colors(obj.get("palette"),packed)
        for f in frames:
            if packed:
                check(type(f) is str and len(f)<=1024)
                size=0
                for n,c in runs(f):
                    check(c=="." or c in pal)
                    size+=n
                check(size==W*H, "Frame size mismatch")
            else:
                bitmap(f,pal)
        return (mode, frames, pal, packed, rasters(frames,pal,packed))
    check(mode=="effect" and all(k in ("mode","effect","color","ms","density","dx","dy",
                                      "rows","palette","x","y") for k in obj))
    kind = obj.get("effect")
    check(kind in EFFECTS,"Unknown effect")
    tint = rgb(obj.get("color","ff3561" if kind=="pulse" else "5de5ff"))
    density = integer(obj.get("density",24),1,64)
    dx = integer(obj.get("dx",1),-3,3)
    dy = integer(obj.get("dy",1 if kind=="bounce" else 0),-3,3)
    check(dx or dy or kind not in ("bounce","fly"), "Choose a direction")
    if "rows" in obj or "palette" in obj:
        check(kind in ("bounce","fly","pulse"), "Sprite not supported here")
        pal = colors(obj.get("palette"))
        rows = bitmap(obj.get("rows"),pal)
    else:
        pal = {"R":tint}
        rows = HEART if kind=="pulse" else BUG
        if len(rows)>H or len(rows[0])>W:
            rows=(".R.R.","RRRRR","RRRRR",".RRR.","..R..") if kind=="pulse" else ("R...R",".RRR.","R.R.R","RRRRR",".R.R.")
    x = integer(obj.get("x",(W-len(rows[0]))//2),0,W-len(rows[0]))
    y = integer(obj.get("y",(H-len(rows))//2),0,H-len(rows))
    if kind=="bounce":
        check((dx and len(rows[0])<W) or (dy and len(rows)<H), "Sprite has no room to move")
    image = None
    if kind == "pulse" and len(pal)==1:
        # A single mask and one color per frame preserve exact pulse rounding.
        stride = (len(rows[0])+7)//8
        mask = bytearray(stride*len(rows))
        for j,row in enumerate(rows):
            for i,c in enumerate(row):
                if c!=".":
                    mask[j*stride+i//8] |= 128 >> (i%8)
        image = mask, next(iter(pal.values()))
    elif kind == "pulse":
        image = pulse_data(rows,pal)
    elif kind == "snow":
        image = snow_data(tint,density)
    elif kind == "stars":
        image = star_data(tint,density)
    elif kind in ("bounce","fly"):
        image = raster(rows, {c:bytes(v) for c,v in pal.items()})
    return (mode,kind,tint,density,dx,dy,rows,pal,x,y,image)


def shade(col,v):
    return (col[0]*v//255,col[1]*v//255,col[2]*v//255)


def pulse_data(rows,pal):
    # Each RGB channel is a GS8 index. Zero stays black, including holes.
    # At most 1 + 3*32 entries per shade, even for a full 512-pixel frame.
    channels = bytearray(1)
    indices = {}
    for symbol,col in pal.items():
        i = len(channels)
        indices[symbol] = bytes((i,i+1,i+2))
        channels.extend(bytes(col))
    def view(buf):
        return framebuf.FrameBuffer(buf,len(buf),1,framebuf.GS8) if framebuf else buf
    try:
        pixels = bytearray(3*len(rows)*len(rows[0]))
        sources = (view(raster(rows,indices)),)
    except MemoryError:
        # A previous scene can still occupy the largest contiguous blocks.
        # Keep the same color tables but reuse one output row instead.
        pixels = None
        gc.collect()
        pixels = bytearray(3*len(rows[0]))
        sources = tuple(view(raster((row,),indices)) for row in rows)
    levels = {}
    for v in BEAT:
        if v not in levels:
            levels[v] = view(bytearray(c*v//255 for c in channels))
    return sources,view(pixels),pixels,levels


def pulse_frame(m,image,x,y,w,h,light):
    sources,dst,pixels,levels = image
    lut = levels[light]
    height = h if len(sources)==1 else 1
    for src in sources:
        if framebuf:
            dst.blit(src,0,0,-1,lut)
        else:
            for i in range(len(src)):
                pixels[i] = lut[src[i]]
        m.set_pixel_bitmap_rgb(x,y,w,height,pixels)
        y += height


def snow_data(col, count):
    colors = tuple(bytes(shade(col,255-60*k)) for k in range(3))
    flakes = tuple(((13*i+2*i*i)%W, (7*i+i//4)%H, i%3) for i in range(count))
    return background(), bytearray(3*W*H), colors, flakes


def snow_frame(m, data, t):
    mountains, pixels, colors, flakes = data
    steps = (t,t//2,t//3)
    wind = (t//5,t//10,t//15)
    pixels[:] = mountains
    for x,y,k in flakes:
        pos = 3*(((y+steps[k])%H)*W+(x+wind[k])%W)
        pixels[pos:pos+3] = colors[k]
    m.set_pixel_bitmap_rgb(0,0,W,H,pixels)


def star_data(col, count):
    # Precompute the 32-step twinkle cycle and the six meteor shades.
    colors = tuple(bytes(shade(col,42+13*abs(k-16))) for k in range(32))
    tail = tuple(bytes(shade(col,255-43*j)) for j in range(6))
    stars = tuple((3*(((i*9+i//3)%H)*W+(13*i+2*i*i)%W), (7*i)%32)
                  for i in range(count))
    path = tuple(3*(min(H-1,1+x//3)*W+W-1-x) for x in range(W))
    return bytes(3*W*H), bytearray(3*W*H), colors, tail, stars, path


def star_frame(m, data, t):
    sky, pixels, colors, tail, stars, path = data
    # Draw in the original order, including overlapping stars and the tail.
    pixels[:] = sky
    for pos,phase in stars:
        pixels[pos:pos+3] = colors[(t+phase)%32]
    q = t%(2*W+4)
    for j in range(6):
        if 0 <= q-j < W:
            pos = path[q-j]
            pixels[pos:pos+3] = tail[j]
    m.set_pixel_bitmap_rgb(0,0,W,H,pixels)


def sprite(m,rows,pal,x,y):
    for j,row in enumerate(rows):
        if 0<=y+j<H:
            for i,c in enumerate(row):
                if c!="." and 0<=x+i<W:
                    m.set_pixel(x+i,y+j,pal[c])


def reflect(v,span):
    return span-abs(v%(span*2)-span) if span else 0


def render(m,s,t):
    if s[0]=="animation":
        index=t%len(s[1])
        f=s[1][index]
        if s[4] is not None:
            w,h=(W,H) if s[3] else (len(f[0]),len(f))
            m.set_pixel_bitmap_rgb((W-w)//2,(H-h)//2,w,h,s[4][index])
            return
        if s[3]:
            i=0
            for n,c in runs(f):
                if c!=".":
                    col=s[2][c]
                    p=i
                    while p<i+n:
                        x=p%W
                        count=min(W-x,i+n-p)
                        if count==1:
                            m.set_pixel(x,p//W,col)
                        else:
                            m.set_pixel_line_horizontal(x,p//W,count,col)
                        p+=count
                i+=n
        else:
            sprite(m,f,s[2],(W-len(f[0]))//2,(H-len(f))//2)
        return
    _,kind,col,count,dx,dy,rows,pal,x,y,image=s
    if kind=="pulse":
        if len(pal)==1:
            m.set_pixel_bitmap(x,y,len(rows[0]),len(rows),image[0],shade(image[1],BEAT[t%16]))
        else:
            pulse_frame(m,image,x,y,len(rows[0]),len(rows),BEAT[t%16])
    elif kind=="bounce" or kind=="fly":
        w,h=len(rows[0]),len(rows)
        if kind=="bounce":
            x,y=reflect(x+t*dx,W-w),reflect(y+t*dy,H-h)
        else:
            x=(x+t*dx+w)%(W+w)-w
            y=(y+t*dy+h)%(H+h)-h
        m.set_pixel_bitmap_rgb(x,y,w,h,image)
    elif kind=="snow":
        snow_frame(m,image,t)
    else:
        star_frame(m,image,t)
