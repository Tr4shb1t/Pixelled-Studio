"""Small, on-demand MCP schemas. Never keep the entire catalog in RAM."""
from plhw import W,H


def num(lo,hi):
    return {"type":"integer","minimum":lo,"maximum":hi}


def enum(*opts):
    return {"type":"string","enum":list(opts)}


def text(n):
    return {"type":"string","minLength":1,"maxLength":n}


def array(n,item):
    return {"type":"array","minItems":1,"maxItems":n,"items":item}


def fields(k):
    slot=num(1,8)
    if k=="info":
        return "Panel size, color format, limits and coordinate system.",{},[]
    if k=="snapshot":
        return "Read logical RGB before global brightness. Hex RRGGBB, row major from top left.",{},[]
    if k=="layers":
        return "List overlays, remove one by layer or clear overlays to reveal the frozen base.",{"action":enum("list","remove","clear"),"layer":num(1,3)},["action"]
    if k=="store":
        return "List slots, save current RGB still or delete a slot. Use replace=true to overwrite. No autostart.",{"action":enum("list","save","delete"),"slot":slot,"replace":{"type":"boolean"}},["action"]
    if k=="upload":
        return "Upload RGB hex in order. Frame index from 0. Prefer numbered 128-pixel blocks from 0 (last may be shorter). Omit block only for a full frame within the JSON-RPC limit including metadata (panel_info.body_bytes). Repeat slot/count/ms and replace=true if overwriting. One upload at a time.",{"slot":slot,"index":num(0,63),"block":num(0,(W*H-1)//128),"count":num(2,64),"ms":num(40,2000),"rgb":text(W*H*6),"replace":{"type":"boolean"}},["slot","index","count","ms","rgb"]
    if k=="play":
        return "Play a stored still or looping animation.",{"slot":slot},["slot"]
    if k=="playlist":
        return "Cycle through stored slots locally, seconds per item.",{"slots":array(12,slot),"seconds":num(1,3600)},["slots","seconds"]
    if k=="transition":
        return "Crossfade current RGB to a stored slot then play it.",{"slot":slot,"duration_ms":num(200,10000)},["slot","duration_ms"]
    if k=="schedule":
        entry={"type":"object","properties":{"at":text(5),"slot":slot},"required":["at","slot"],"additionalProperties":False}
        return "Daily schedule until replaced or reboot. Supply current local time HH:MM:SS and entries at HH:MM. Wraps midnight.",{"time":text(8),"entries":array(12,entry)},["time","entries"]
    if k=="program":
        return 'Restricted LED commands only. Each is [op,null,arguments...] or ["text","HI",arguments...]. Each argument is a postfix list of integers, frame, + - * // % abs neg. dot(x,y,r,g,b), line(x,y,x2,y2,r,g,b), rect(x,y,w,h,fill,r,g,b), circle(x,y,radius,fill,r,g,b), text(x,y,r,g,b).',{"ms":num(16,2000),"ops":array(32,array(10,{}))},["ms","ops"]
    if k=="shift":
        return "Shift current picture, freezing motion. Optional wrap.",{"dx":num(-W,W),"dy":num(-H,H),"wrap":{"type":"boolean"}},["dx","dy"]
    p={"x":num(0,W-1),"y":num(0,H-1)}
    color={"type":"string","pattern":"^[0-9a-fA-F]{6}$"}
    if k in ("canvas","sprite"):
        p.update({"rows":array(H,text(W)),"palette":{"type":"object","maxProperties":32,"additionalProperties":color}})
        if k=="canvas":
            return "Patch RGB base at x,y. Single ASCII symbols, . transparent, palette maps symbols to RRGGBB. Freezes previous motion except overlays.",p,["rows","palette"]
    if k in ("progress","gradient","draw"):
        p.update({"width":num(1,W),"height":num(1,H)})
    if k=="draw":
        p.update({"shape":enum("dot","line","rect","circle"),"color":color,"x2":num(0,W-1),"y2":num(0,H-1),"radius":num(1,32),"fill":{"type":"boolean"}})
        return "Draw on base. Line needs x2,y2. Rect needs width,height. Circle needs radius. Freezes previous motion except overlays.",p,["shape","x","y","color"]
    if k=="gradient":
        p.update({"start":color,"end":color,"axis":enum("x","y")})
        return "Paint a linear RGB gradient on base. Default full screen, horizontal.",p,["start","end"]
    p["layer"]=num(1,3)
    suffix=" Omit layer to replace display. Layer 1..3 overlays a frozen base, 3 on top."
    if k=="sprite":
        p.update({"dx":num(-3,3),"dy":num(-3,3),"ms":num(40,2000)})
        return "Bouncing sprite, rows and palette like panel_art. Dot transparent."+suffix,p,["rows","palette"]
    p["color"]=color
    if k=="ticker":
        p.update({"text":text(80),"width":num(1,W),"ms":num(40,2000)})
        return "Scroll text in a 5-pixel high horizontal region."+suffix,p,["text"]
    if k=="progress":
        p["percent"]=num(0,100)
        return "Horizontal percentage bar, default height 2."+suffix,p,["percent"]
    if k=="clock":
        p["time"]=text(8)
        return "Local HH:MM clock (19x5). Supply current HH:MM:SS. Runs until replaced or reboot."+suffix,p,["time"]
    if k=="weather":
        p.update({"celsius":num(-99,99),"condition":enum("sun","cloud","rain","snow")})
        return "Show a supplied weather reading and icon. No online fetch."+suffix,p,["celsius","condition"]
    raise ValueError("Unknown tool")


def validate(args,properties):
    for k,v in args.items():
        field=properties[k]
        t=field["type"]
        if t=="integer":
            ok=type(v) is int and field["minimum"]<=v<=field["maximum"]
        elif t=="boolean":
            ok=type(v) is bool
        elif t=="string":
            ok=type(v) is str and 0<len(v)<=field.get("maxLength",32) and ("enum" not in field or v in field["enum"])
        elif t=="array":
            ok=type(v) is list and 1<=len(v)<=field["maxItems"]
        else:
            ok=type(v) is dict
        if not ok:
            raise ValueError("Invalid "+k)
