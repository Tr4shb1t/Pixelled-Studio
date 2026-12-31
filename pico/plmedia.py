"""Private RGB media slots. No user paths, programs, or configuration files."""
import os
import binascii
from plhw import W,H
from plcanvas import snapshot,seconds
from planim import check,integer
from pldisplay import ticks_diff

FRAME=3*W*H
BLOCK=128*3


def path(slot):
    return "pl.pic%d"%integer(slot,1,8)


def exists(name):
    try:
        os.stat(name)
        return True
    except OSError as e:
        if e.args[0]!=2:
            raise
        return False


def header(slot,count,ms):
    return b"P2"+bytes((W,H,slot,count,ms>>8,ms&255))


def info(slot):
    name=path(slot)
    with open(name,"rb") as f:
        h=f.read(8)
    check(len(h)==8 and h[:5]==header(slot,1,0)[:5],"Wrong panel or invalid slot")
    count,ms=h[5],256*h[6]+h[7]
    check((count==1 and ms==0) or (2<=count<=64 and 40<=ms<=2000))
    check(os.stat(name)[6]==8+count*FRAME,"Truncated slot")
    return count,ms


def writable(d,slot,replace):
    check(not isinstance(d.live,Player) or slot not in d.live.slots,"Slot in use")
    check(replace or not exists(path(slot)),"Slot occupied. Set replace=true")


def write_frame(d,slot,index,count,ms,data,replace,offset=0):
    check(index<count and 0<len(data)<=FRAME-offset,"Invalid frame size or index")
    part="pl.pic.tmp" if count>1 else "pl.still.tmp"
    pos=8+index*FRAME+offset
    writable(d,slot,replace)
    h=header(slot,count,ms)
    if pos==8:
        # Keep free space for board settings and a library update.
        if hasattr(os,"statvfs"):
            fs=os.statvfs(".")
            check(fs[1]*fs[4] >= FRAME*count+131072,"Not enough free flash")
        with open(part,"wb") as f:
            check(f.write(h)==8,"Flash write failed")
    with open(part,"rb") as f:
        check(f.read(8)==h and os.stat(part)[6]==pos,"Restart at frame 0 or check index")
    with open(part,"ab") as f:
        check(f.write(data)==len(data),"Flash write failed")
    with open(part,"rb") as f:
        f.seek(pos)
        check(f.read(len(data))==data,"Flash verification failed")
    received=index+int(offset+len(data)==FRAME)
    done=received==count
    if done:
        os.rename(part,path(slot))
    return dict(slot=slot,stored=done,received=received,count=count)


class Player:
    def __init__(self,m,k,a):
        self.kind=k
        self.last=None
        self.elapsed=0
        self.old=None
        if k=="schedule":
            self.elapsed=1000*seconds(a["time"])
            times={}
            for item in a["entries"]:
                check(type(item) is dict and len(item)==2)
                at=seconds(item["at"],False)*1000
                check(at not in times,"Duplicate time")
                times[at]=integer(item["slot"],1,8)
            self.times=sorted(times)
            self.slots=[times[n] for n in self.times]
        elif k=="playlist":
            self.slots=a["slots"]
            self.duration=a["seconds"]*1000
        else:
            self.slots=[a["slot"]]
            if k=="transition":
                self.old=snapshot(m)
                self.duration=a["duration_ms"]
        self.specs=[info(n) for n in self.slots]
        self.buf=bytearray(FRAME)
        self.current=None

    def draw(self,m,now):
        if self.last is not None:
            self.elapsed+=max(0,ticks_diff(now,self.last))
        self.last=now
        i=0
        due=0
        if self.kind=="schedule":
            self.elapsed%=86400000
            i=len(self.times)-1
            for j,t in enumerate(self.times):
                if t>self.elapsed:
                    break
                i=j
            local=(self.elapsed-self.times[i])%86400000
            due=min(1000,(self.times[(i+1)%len(self.slots)]-self.elapsed)%86400000 or 86400000)
        elif self.kind=="playlist":
            self.elapsed%=self.duration*len(self.slots)
            i=self.elapsed//self.duration
            local=self.elapsed%self.duration
            due=min(1000,self.duration-local)
        elif self.old is not None:
            if self.elapsed>=self.duration:
                self.old=None
                self.elapsed=0
            local=0
        else:
            count,ms=self.specs[0]
            self.elapsed%=max(1,count*ms)
            local=self.elapsed
        count,ms=self.specs[i]
        index=(local//ms)%count if ms else 0
        if ms:
            due=min(due or ms,ms-local%ms)
        pos=(self.slots[i],index)
        if pos!=self.current:
            with open(path(pos[0]),"rb") as f:
                f.seek(8+index*FRAME)
                check(f.readinto(self.buf)==FRAME,"Read error")
            self.current=pos
        if self.old is not None:
            # One reusable blend buffer. Always blend from the original frame.
            if not hasattr(self,"blend"):
                self.blend=bytearray(FRAME)
            v=self.elapsed*255//self.duration
            src,dst,out=self.old,self.buf,self.blend
            for j in range(FRAME):
                out[j]=(src[j]*(255-v)+dst[j]*v+127)//255
            m.set_pixel_bitmap_rgb(0,0,W,H,out)
            return 50
        m.set_pixel_bitmap_rgb(0,0,W,H,self.buf)
        return max(16,due) if due else 0


def call(d,k,a):
    if k=="store":
        if a["action"]=="list":
            return {"slots":[{"slot":i,"frames":n,"ms":ms} for i in range(1,9)
                             if exists(path(i)) for n,ms in (info(i),)]}
        slot=a["slot"]
        if a["action"]=="delete":
            writable(d,slot,True)
            os.remove(path(slot))
            return {"deleted":slot}
        return write_frame(d,slot,0,1,0,snapshot(d.m),a.get("replace",False))
    if k=="upload":
        offset=a.get("block",0)*BLOCK
        length=min(BLOCK,FRAME-offset) if "block" in a else FRAME
        check(len(a["rgb"])==2*length,"Wrong RGB block length")
        return write_frame(d,a["slot"],a["index"],a["count"],a["ms"],
                           binascii.unhexlify(a["rgb"]),a.get("replace",False),offset)
    d.run_live(k,Player(d.m,k,a))
