"""Direct, stateless MCP over HTTP. No dependency on Python's desktop MCP SDK."""
import binascii
import hashlib
import json
import gc
from plhw import W, H, MCP_BODY
from plstore import atomic, read

TOOLS = ("panel_status", "panel_text", "panel_art", "panel_brightness", "panel_off",
         "panel_animation", "panel_effect", "panel_stop", "panel_speed")
EXTRA = ("panel_info","panel_snapshot","panel_canvas","panel_draw","panel_gradient",
         "panel_shift","panel_program","panel_layers","panel_ticker","panel_sprite",
         "panel_clock","panel_weather","panel_progress","panel_store","panel_upload",
         "panel_play","panel_playlist","panel_transition","panel_schedule","panel_diagnostics")
TOOLS += EXTRA
VERSIONS = ("2026-07-28", "2025-11-25", "2025-06-18", "2025-03-26")
META = "io.modelcontextprotocol/"
INFO = {"name":"pixelled-studio", "version":"0.2.1"}


def check(condition, msg="Invalid arguments"):
    if not condition:
        raise ValueError(msg)


def valid_key_hash(value):
    return type(value) is str and len(value)==64 and all(c in "0123456789abcdef" for c in value)


def schema(name):
    fields = {}
    required = []
    if name == "panel_status":
        desc = "Read mode, free RAM (bytes), backend, Viper, parallel mix and measured FPS (null while sampling, 0 when idle). Brightness, applied and limit use raw 0 to 255 levels."
    elif name == "panel_text":
        desc = "Replace the display with text. Scroll for long text. RRGGBB, no #. No emoji."
        fields = {"text":{"type":"string","minLength":1,"maxLength":80},
                  "scroll":{"type":"boolean","default":True},
                  "font":{"type":"string","enum":["mini","classic"],"default":"mini"},
                  "color":{"type":"string","pattern":"^[0-9a-fA-F]{6}$"},
                  "ms":{"type":"integer","minimum":16,"maximum":500}}
        required = ["text"]
    elif name == "panel_art":
        desc = 'Replace display with centered pixel art. Equal width rows. Dot = black. Example rows [".R.R.","RRRRR",".RRR.","..R.."], palette {"R":"ff3030"}.'
        fields = {"rows":{"type":"array","minItems":1,"maxItems":H,
                          "items":{"type":"string","minLength":1,"maxLength":W}},
                  "palette":{"type":"object","maxProperties":32,
                             "additionalProperties":{"type":"string","pattern":"^[0-9a-fA-F]{6}$"}}}
        required = ["rows","palette"]
    elif name == "panel_brightness":
        desc = "Set raw 0 to 255 brightness, not percent. Do not exceed limit from status. Saved after 3s."
        fields = {"brightness":{"type":"integer","minimum":0,"maximum":255}}
        required = ["brightness"]
    elif name in ("panel_effect","panel_animation","panel_speed"):
        fields = {"ms":{"type":"integer","minimum":16,"maximum":2000}}
        if name=="panel_speed":
            desc="Set milliseconds per frame on the current animation. Lower is faster. Keeps pause state."
            required=["ms"]
        else:
            rows={"type":"array","minItems":1,"maxItems":H,
                  "items":{"type":"string","minLength":1,"maxLength":W}}
            fields["palette"]={"type":"object","maxProperties":32,
                               "additionalProperties":{"type":"string","pattern":"^[0-9a-fA-F]{6}$"}}
            if name=="panel_animation":
                desc='Play centered frames on %dx%d. Each frame has equal width rows. Single ASCII symbols, . black. Example frames [["R.."],[".R."],["..R"]], palette {"R":"ff3045"}. ms per frame, loop defaults true. Entire JSON-RPC body including metadata up to %d bytes. For larger sets use panel_upload in 128-pixel blocks.' % (W,H,MCP_BODY)
                fields["frames"]={"type":"array","minItems":2,"maxItems":24,"items":rows}
                fields["loop"]={"type":"boolean"}
                required=["frames","palette"]
            else:
                desc="Run an effect on Pico. pulse = beating heart, snow = mountains, stars = meteor. bounce or fly moves an alien. Optional custom sprite for bounce/fly/pulse via rows and palette as in panel_art. x,y = initial top-left, dx,dy = pixels/step. ms per step. Color RRGGBB."
                fields.update({"effect":{"type":"string","enum":["pulse","snow","stars","bounce","fly"]},
                   "color":{"type":"string","pattern":"^[0-9a-fA-F]{6}$"},
                   "density":{"type":"integer","minimum":1,"maximum":64},"rows":rows})
                for k,lo,hi in (("x",0,W-1),("y",0,H-1),("dx",-3,3),("dy",-3,3)):
                    fields[k]={"type":"integer","minimum":lo,"maximum":hi}
                required=["effect"]
    elif name=="panel_stop":
        desc="Pause animation on current frame. Set resume=true to continue or replay."
        fields={"resume":{"type":"boolean"}}
    elif name=="panel_diagnostics":
        desc="Read volatile Pico diagnostics: uptime, Wi-Fi, sampled free RAM, server timings in ms, last ten events. No arguments. No changes."
    elif name in EXTRA:
        from plspec import fields as describe
        desc,fields,required = describe(name[6:])
    else:
        desc = "Stop the current scene and turn the LEDs off. Wi-Fi stays on."
    if "ms" in fields and name not in EXTRA:
        fields["ms"]["description"]="Milliseconds per step. 16 targets 60 FPS. Use panel_status for measured fps."
    return {"name":name, "description":desc,
            "inputSchema":{"type":"object","properties":fields,
                           "required":required,"additionalProperties":False}}


def color(value):
    check(type(value) is str and len(value)==6 and
          all(c in "0123456789abcdefABCDEF" for c in value), "Expected RRGGBB")
    return value


def art(args):
    rows, colors = args["rows"], args["palette"]
    check(type(rows) is list and 1 <= len(rows) <= H and type(rows[0]) is str)
    width = len(rows[0])
    check(1 <= width <= W and type(colors) is dict and len(colors)<=32)
    palette = {".":b"\x00\x00\x00"}
    for c in colors:
        check(type(c) is str and len(c)==1 and c!=".")
        palette[c] = binascii.unhexlify(color(colors[c]))
    image = bytearray(3*W*H)
    for y,row in enumerate(rows):
        check(type(row) is str and len(row)==width,"Unequal row lengths")
        i = 3*((y+(H-len(rows))//2)*W+(W-width)//2)
        for c in row:
            check(c in palette, "Symbol missing from palette")
            image[i:i+3] = palette[c]
            i += 3
    return binascii.hexlify(image).decode()


def error(req_id, code, message, status=200, data=None):
    e = {"code":code,"message":message}
    if data is not None:
        e["data"] = data
    return status, {"jsonrpc":"2.0","id":req_id,"error":e}


def content(text, failed=False):
    return {"content":[{"type":"text","text":text}],"isError":failed}


class MCP:
    def __init__(self, app):
        self.app = app
        self.enabled = False
        self.allowed = ["panel_status"]
        self.digest = ""
        self.invalid = False
        try:
            raw = read("pl.mcp")
            if raw:
                self.configure(json.loads(raw), False)
        except (ValueError, KeyError, TypeError, OSError):
            self.invalid = True

    def configure(self, config, save=True):
        check(type(config) is dict)
        enabled, names = config.get("enabled"), config.get("tools")
        digest = config.get("digest",self.digest)
        check(type(enabled) is bool and type(names) is list and len(names)<=len(TOOLS))
        selected = [name for name in TOOLS if name in names]
        check(len(selected)==len(names),"Unbekanntes oder doppeltes Werkzeug")
        check(not enabled or (selected and digest),"Schluessel und Werkzeug erforderlich")
        check(digest=="" or valid_key_hash(digest),"Schluessel ungueltig")
        if save:
            atomic("pl.mcp",json.dumps({"enabled":enabled,"tools":selected,"digest":digest}))
        self.enabled,self.allowed,self.digest = enabled,selected,digest
        self.invalid = False

    def status(self):
        return {"extended":True,"enabled":self.enabled,"tools":self.allowed,"key_id":self.digest[:16],
                "invalid":self.invalid}

    def call(self, name, args, stream=False):
        # Authorize every invocation, even after clients have cached tools/list.
        check(self.enabled and name in self.allowed,"Tool disabled")
        check(type(args) is dict)
        spec = schema(name)["inputSchema"]
        check(all(k in spec["properties"] for k in args) and
              all(k in args for k in spec["required"]))
        d = self.app.display
        if name == "panel_status":
            s = self.app.status()
            return content(json.dumps({k:s[k] for k in ("studio","build","version","mode","free",
                            "limit","brightness","applied","color_profile","slot","backend","trial","motion",
                            "fps","frame_ms","viper","parallel_mix") if k in s}))
        check(not self.app.slots.pending and not self.app.slots.reboot,"Update in progress")
        if name=="panel_diagnostics":
            return content(json.dumps(self.app.diag.report()))
        if name in EXTRA:
            from plspec import validate
            validate(args,spec["properties"])
            del spec
            k=name[6:]
            if k=="info":
                from plhw import BPP
                result=dict(width=W,height=H,channels=BPP,origin="top left",rgb="RRGGBB",layers=3,slots=8,upload_frames=64,block_pixels=128,body_bytes=MCP_BODY)
            elif k=="program":
                d.scene(dict(mode="led",ops=args["ops"],ms=args["ms"]))
                result=None
            elif k in ("store","upload","play","playlist","schedule","transition"):
                import plmedia
                result=plmedia.call(d,k,args)
            else:
                import plcanvas
                if k=="snapshot" and stream:
                    return {"_rgb":plcanvas.snapshot(d.m)}
                result=plcanvas.call(d,k,args)
            return content("OK" if result is None else json.dumps(result))
        if name == "panel_text":
            scroll = args.get("scroll",True)
            check(type(scroll) is bool)
            d.scene({"mode":"scroll" if scroll else "text","text":args["text"],
                     "font":args.get("font","mini"),"color":color(args.get("color","40e9bb")),
                     "ms":args.get("ms",70)})
        elif name == "panel_art":
            d.scene({"mode":"pixels","rgb":art(args)})
        elif name == "panel_brightness":
            d.brightness(args)
        elif name in ("panel_animation","panel_effect"):
            obj = args.copy()
            obj["mode"] = "animation" if name=="panel_animation" else "effect"
            d.scene(obj)
        elif name=="panel_stop":
            check(type(args.get("resume",False)) is bool)
            d.scene({"mode":"resume" if args.get("resume") else "stop"})
        elif name=="panel_speed":
            d.scene({"mode":"speed","ms":args["ms"]})
        elif name == "panel_off":
            d.scene({"mode":"off"})
        else:
            raise ValueError("Unknown tool")
        return content("OK")

    def http(self, method, headers, body, same, stream=False):
        if b"origin" in headers:  # no browser origins authorized for this endpoint
            return 403, {"error":"Origin rejected"}
        if not self.enabled:
            return 404, {"error":"MCP disabled"}
        auth = headers.get(b"authorization", b"")
        if (len(auth)!=71 or auth[:7].lower()!=b"bearer " or
                not same(binascii.hexlify(hashlib.sha256(auth[7:]).digest()),self.digest.encode())):
            return 401, {"error":"MCP key required"}
        if method!="POST":
            return 405, {"error":"POST required"}
        if headers.get(b"content-type",b"").split(b";",1)[0].strip().lower()!=b"application/json":
            return 415, {"error":"application/json required"}
        try:
            req = json.loads(body)
        except (TypeError,ValueError,RuntimeError):
            return error(None,-32700,"Parse error",400)
        diag = getattr(self.app, "diag", None)
        trace = getattr(diag, "current", None)
        if trace is not None:
            diag.memory("json", trace)
        if type(req) is not dict or req.get("jsonrpc")!="2.0" or type(req.get("method")) is not str:
            return error(None,-32600,"Invalid request",400)
        rid,op,p = req.get("id"),req["method"],req.get("params",{})
        if type(p) is not dict or ("id" in req and type(rid) not in (str,int)):
            return error(None,-32600,"Invalid request",400)
        meta = p.get("_meta",{})
        if type(meta) is not dict:
            return error(rid,-32602,"Invalid metadata",400)
        version = headers.get(b"mcp-protocol-version",b"").decode()
        mirror = meta.get(META+"protocolVersion")
        if version and version not in VERSIONS:
            return error(rid,-32022,"Unsupported protocol version",400,
                         {"supported":VERSIONS,"requested":version[:32]})
        modern = version==VERSIONS[0] or mirror is not None
        if modern:
            name = headers.get(b"mcp-name",b"").decode()
            if (version!=mirror or version!=VERSIONS[0] or
                    headers.get(b"mcp-method")!=op.encode() or
                    (op=="tools/call" and name!=p.get("name"))):
                return error(rid,-32020,"Header mismatch",400)
        if "id" not in req:
            if op.startswith("notifications/"):
                return 202, None
            return error(None,-32600,"Missing id",400)
        if op=="initialize":
            v = p.get("protocolVersion")
            result = {"protocolVersion":v if v in VERSIONS[1:] else VERSIONS[1],
                      "capabilities":{"tools":{}},"serverInfo":INFO}
        elif op=="server/discover":
            result = {"supportedVersions":VERSIONS,"capabilities":{"tools":{}},
                      "_meta":{META+"serverInfo":INFO}}
        elif op=="ping":
            result = {}
        elif op=="tools/list":
            # HTTP streams one schema at a time. Keep the dict API for in-process callers.
            result = {"tools":tuple(self.allowed) if stream and any(n in EXTRA for n in self.allowed) else [schema(n) for n in self.allowed]}
            if modern:
                # The tool list depends on per-key permissions and can change immediately.
                result["ttlMs"] = 0
                result["cacheScope"] = "private"
        elif op=="tools/call":
            name = p.get("name")
            if name not in self.allowed:
                return error(rid,-32602,"Unknown or disabled tool")
            try:
                if trace is not None:
                    # Only canonical, permitted names are retained.
                    trace.kind = "diagnostics" if name=="panel_diagnostics" else TOOLS[TOOLS.index(name)]
                args = p.get("arguments",{})
                del meta, mirror, req, p
                if len(body) >= 2048 and hasattr(gc,"mem_free") and gc.mem_free() < 24576:
                    gc.collect()
                if trace is not None:
                    diag.memory("tool", trace)
                result = self.call(name,args,stream)
                if trace is not None:
                    diag.memory("result", trace)
            except (TypeError,KeyError,ValueError,IndexError,OSError) as e:
                if trace is not None:
                    trace.error = "tool"
                result = content(str(e)[:100] or "Invalid arguments",True)
        else:
            return error(rid,-32601,"Method not found",404 if modern else 200)
        if modern:
            result["resultType"] = "complete"
            result["_meta"] = {META+"serverInfo":INFO}
        return 200, {"jsonrpc":"2.0","id":rid,"result":result}
