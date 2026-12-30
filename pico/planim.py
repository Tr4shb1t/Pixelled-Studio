"""Bounded RGB motion for the selected panel. All input is data."""
import binascii
from plhw import W,H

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


def prepare(obj):
    mode = obj["mode"]
    integer(obj.get("ms",120),50,2000)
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
        return (mode, frames, pal, packed)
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
    return (mode,kind,tint,density,dx,dy,rows,pal,x,y)


def shade(col,v):
    return (col[0]*v//255,col[1]*v//255,col[2]*v//255)


def sprite(m,rows,pal,x,y,light=255):
    for j,row in enumerate(rows):
        if 0<=y+j<H:
            for i,c in enumerate(row):
                if c!="." and 0<=x+i<W:
                    col=pal[c]
                    m.set_pixel(x+i,y+j,col if light==255 else shade(col,light))


def reflect(v,span):
    return span-abs(v%(span*2)-span) if span else 0


def render(m,s,t):
    if s[0]=="animation":
        f=s[1][t%len(s[1])]
        if s[3]:
            i=0
            for n,c in runs(f):
                if c!=".":
                    col=s[2][c]
                    for p in range(i,i+n):
                        m.set_pixel(p%W,p//W,col)
                i+=n
        else:
            sprite(m,f,s[2],(W-len(f[0]))//2,(H-len(f))//2)
        return
    _,kind,col,count,dx,dy,rows,pal,x,y=s
    if kind=="pulse":
        sprite(m,rows,pal,x,y,BEAT[t%16])
    elif kind=="bounce" or kind=="fly":
        w,h=len(rows[0]),len(rows)
        if kind=="bounce":
            x,y=reflect(x+t*dx,W-w),reflect(y+t*dy,H-h)
        else:
            x=(x+t*dx+w)%(W+w)-w
            y=(y+t*dy+h)%(H+h)-h
        sprite(m,rows,pal,x,y)
    elif kind=="snow":
        for i in range(W):
            a=min(H-1,H*7//16+abs(i-W//5),H*6//16+abs(i-W*23//32))
            for j in range(a,H):
                c=(160,204,238) if j==a and a<=H*9//16 else ((30,54,104) if j-a<4 else (17,25,60))
                m.set_pixel(i,j,c)
        for i in range(count):
            u=t//(1+i%3)
            m.set_pixel((i*13+i*i*2+u//5)%W,(i*7+i//4+u)%H,shade(col,255-60*(i%3)))
    else:
        for i in range(count):
            b=42+13*abs((t+7*i)%32-16)
            m.set_pixel((i*13+i*i*2)%W,(i*9+i//3)%H,shade(col,b))
        q=t%(2*W+4)
        for j in range(6):
            if 0<=q-j<W:
                m.set_pixel(W-1-q+j,min(H-1,1+(q-j)//3),shade(col,255-43*j))

