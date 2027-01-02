"""One drawing task, with validated scenes and opt-in trusted callbacks."""
import binascii
import gc
import plhw as hw
import json
from plstore import read, atomic, remove
try:
    from time import ticks_ms, ticks_diff, ticks_add
except ImportError:
    from time import monotonic
    def ticks_ms():
        return int(monotonic()*1000)
    def ticks_add(a, b):
        return a+b
    def ticks_diff(a, b):
        return a-b


def number(n, lo, hi):
    if type(n) is not int or not lo <= n <= hi:
        raise ValueError("Bereich %d bis %d" % (lo, hi))
    return n


class Brightness:
    """One user setting and a manual ceiling. Store only settled changes."""
    def __init__(self, limit):
        self.limit = number(limit, 1, 255)
        self.level = min(12, limit)
        self.applied = 0
        self.dirty = None
        self.warning = ""
        try:
            raw = read("pl.level")
            if raw:
                obj = json.loads(raw)
                if type(obj) is not dict:
                    raise ValueError("pl.level")
                ceiling = number(obj.get("limit"), 1, 255)
                level = number(obj.get("brightness"), 0, ceiling)
                self.limit, self.level = ceiling, level
        except (ValueError, TypeError, OSError):
            self.limit = self.level = min(12, self.limit)
            self.warning = "pl.level ungueltig. Limit im Studio neu speichern."

    def change(self, value):
        level = number(value, 0, self.limit)
        if level != self.level:
            self.level = level
            self.dirty = ticks_ms()

    def persist(self):
        atomic("pl.level", json.dumps({"limit":self.limit,"brightness":self.level}))
        self.dirty = None
        self.warning = ""

    def flush(self, now):
        if self.dirty is not None and ticks_diff(now, self.dirty) >= 3000:
            try:
                self.persist()
            except OSError:
                self.dirty = None
                self.warning = "Helligkeit nur im RAM. Flash pruefen."

    def configure(self, obj):
        if type(obj) is not dict or len(obj)!=1:
            raise ValueError("Nur limit erwartet")
        previous = self.limit, self.level
        self.limit = number(obj.get("limit"), 1, 255)
        self.level = min(self.level, self.limit)
        try:
            self.persist()
        except OSError:
            self.limit, self.level = previous
            raise


def matrix(px, pin, light):
    # Keep the optional per-frame master independent of the global slider.
    # Only use the tested RGB composition path. A 1.1 base slot can still
    # boot during a library trial. RGBW retains its existing white handling.
    calibrated = (hw.COLOR_PROFILE and hw.BPP == 3 and
                  hasattr(px.PixelLED, "parallel_mix") and hasattr(px.PanelMatrix, "_compose"))
    if calibrated:
        from plcolor import apply as correct_rgb
    else:
        correct_rgb = None

    class StudioMatrix(px.PanelMatrix):
        def _compose(self, target):
            if correct_rgb is None:
                return px.PanelMatrix._compose(self, target)
            if target is self.buf:
                raise ValueError("RGB output buffer")
            # Let Pixelled finish all layers at full precision. Apply the
            # effective master exactly once, after saturation and gamma.
            level = self.master
            self.master = 255
            try:
                px.PanelMatrix._compose(self, target)
            finally:
                self.master = level
            correct_rgb(target, level)

        def show(self, wait=False):
            frame_cap = number(self.master, 0, 255)
            if correct_rgb is not None and self._tx is None:
                self._tx = bytearray(len(self.buf))
            self.master = min(frame_cap, light.level, light.limit)
            try:
                result = px.PanelMatrix.show(self, wait)
                light.applied = self.master
                return result
            finally:
                self.master = frame_cap

    StudioMatrix.color_profile = "gamma18-sat110" if calibrated else "linear"
    # An existing base slot can still contain 1.1.0 during an OTA trial.
    options = {"parallel_mix": True} if hasattr(px.PixelLED, "parallel_mix") else {}
    return StudioMatrix(pin,layout=hw.LAYOUT,starts=hw.STARTS,panel_width=hw.PW,
                        panel_height=hw.PH,bpp=hw.BPP,rows=hw.ROWS,keep_colors=False,**options)


def normal(text):
    if type(text) is not str or len(text) > 80:
        raise ValueError("Text maximal 80 Zeichen")
    for a, b in (("ß", "SS"), ("ä", "Ä"), ("ö", "Ö"), ("ü", "Ü")):
        text = text.replace(a, b)
    text = text.upper()
    if not text.strip() or len(text) > 80:
        raise ValueError("Text leer oder zu lang")
    for ch in text:
        if ch not in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789:!?<>-+ ./%=°ÄÖÜ":
            raise ValueError("Zeichen fehlt im Font")
    return text


def validate(scene, m, limit, level):
    if type(scene) is not dict:
        raise ValueError("JSON-Objekt erwartet")
    mode = scene.get("mode")
    level = number(scene.get("brightness", level), 0, limit)
    if mode in ("animation","effect"):
        import planim
        return (mode, level, planim.prepare(scene))
    if mode == "off":
        return (mode, 0)
    if mode == "led":
        import plled
        return (mode, level, plled.prepare(scene))
    if mode == "pixels":
        raw = scene.get("rgb")
        if type(raw) is not str or len(raw) != 6*m.width*m.height:
            raise ValueError("RGB-Hexdaten unvollstaendig")
        return (mode, level, binascii.unhexlify(raw))
    if mode not in ("text", "scroll"):
        raise ValueError("Modus ungueltig")
    font = scene.get("font", "classic")
    if font not in ("classic", "mini"):
        raise ValueError("Font ungueltig")
    text = normal(scene.get("text"))
    color = scene.get("color", "40e9bb")
    if type(color) is not str or len(color) != 6:
        raise ValueError("Farbe RRGGBB")
    color = tuple(binascii.unhexlify(color))
    speed = number(scene.get("ms", 70), 16, 500)
    if hasattr(m, "text_size"):
        w, h = m.text_size(text, font)
    else:
        w, h = m.text_width(text, font=font), 5 if font=="mini" else 7
    if mode == "text" and w > m.width:
        raise ValueError("Text zu breit. Laufschrift verwenden.")
    return (mode, level, text, font, color, speed, w, h)


class Display:
    def __init__(self, matrix, light, arm):
        self.m = matrix
        self.light = light
        self.arm = arm
        self.error = ""
        self.scene({"mode": "off"})

    def reset(self):
        self.live = self.code = self.callback = self.raw = self.spec = None
        self.frame = 0
        self.delay = 0
        self.state = {}
        self.clock_reset()
        self.error = ""
        self.m._layers[:] = []
        self.m.set_default_brightness(255)
        self.m.clear()

    def clock_reset(self):
        self.due = None
        self.fraction = 0
        self.fps = None if self.delay else 0
        self.since = None
        self.samples = 0

    def _schedule(self, now):
        # 16 requests the capped 60 Hz cadence. Alternate 16/17 ms without
        # ever accumulating a backlog when rendering or HTTP stalls the loop.
        if not self.delay:
            self.clock_reset()
            return
        step = self.delay
        if step == 16:
            self.fraction += 2
            if self.fraction >= 3:
                self.fraction -= 3
                step += 1
        # Live layers and media already account for lateness and return
        # the remaining time from now. Adding that to the old deadline
        # would wake early and resubmit the same frame.
        if self.live is not None or self.due is None or ticks_diff(now, self.due) >= step:
            self.due = now
        self.due = ticks_add(self.due, step)

    def _sample(self, now):
        # Count completed scene submissions, excluding slider refreshes.
        if self.since is None:
            self.since = now
            self.fps = None
            return
        self.samples += 1
        elapsed = ticks_diff(now, self.since)
        if elapsed >= 1000:
            self.fps = ((self.samples * 10000 + elapsed//2)//elapsed)/10
            self.since = now
            self.samples = 0

    def tick(self):
        if not self.delay:
            return 10
        now = ticks_ms()
        if self.due is None or ticks_diff(now, self.due) >= 0:
            self.draw()
            if not self.delay:
                return 10
            now = ticks_ms()
        return max(1, min(10, ticks_diff(self.due, now)))

    def motion(self):
        if self.mode not in ("animation","effect"):
            return None
        return {"paused":not self.delay,"ms":self.raw.get("ms",120),
                "effect":self.raw.get("effect"),
                "cached":self.spec[2][4] is not None if self.mode=="animation" else None,
                "frames":len(self.spec[2][1]) if self.mode=="animation" else None}

    def control(self,obj):
        if not self.motion():
            raise ValueError("Keine Animation aktiv")
        mode = obj["mode"]
        if mode=="speed" and set(obj)=={"mode","ms"}:
            ms = number(obj["ms"],16,2000)
            self.raw["ms"] = ms
            if self.delay:
                self.delay = ms
        elif mode=="stop" and len(obj)==1:
            self.delay = 0
        elif mode=="resume" and len(obj)==1:
            if self.mode=="animation" and not self.raw.get("loop",True) and self.frame>=len(self.spec[2][1]):
                self.frame = 0
            self.delay = self.raw.get("ms",120)
        else:
            raise ValueError("Animationssteuerung ungueltig")
        self.clock_reset()
        if self.delay:
            self._schedule(ticks_ms())

    def scene(self, obj):
        if type(obj) is dict and obj.get("mode") in ("stop","resume","speed"):
            return self.control(obj)
        try:
            spec = validate(obj, self.m, self.light.limit, self.light.level)
        except MemoryError:
            # Release only the derived RGB cache. Even if the retry fails,
            # the previous animation can still render from its source frames.
            if self.mode != "animation" or self.spec[2][4] is None:
                raise
            self.spec = (self.mode, self.spec[1], self.spec[2][:4]+(None,))
            gc.collect()
            spec = validate(obj, self.m, self.light.limit, self.light.level)
        if spec[0] != "off":
            self.light.change(spec[1])
        self.reset()
        self.raw = obj
        self.spec = spec
        self.mode = spec[0]
        if self.mode == "animation" and spec[2][4] is None:
            # Cold imports, validation and the previous scene can temporarily
            # consume the frame budget. Retry once after releasing the old
            # scene, never from the frame loop. Keep the same RAM reserve.
            import planim
            animation = spec[2]
            gc.collect()
            try:
                images = planim.rasters(animation[1], animation[2], animation[3])
                if images is not None:
                    self.spec = (self.mode, spec[1], animation[:4] + (images,))
            except MemoryError:
                pass  # The validated uncached scene is still usable.
            gc.collect()  # Discard decoding temporaries before the HTTP reply.
        self.draw()

    def run_live(self, mode, live):
        # Only internal renderers enter here. No HTTP scene or code deserialization.
        self.reset()
        self.mode = mode
        self.live = live
        try:
            self.draw()
        except Exception as exc:
            self.fail(exc)
            raise

    def program(self, code):
        if not code.strip() or len(code.encode()) > 4096:
            raise ValueError("1 bis 4096 Bytes Quelltext")
        self.arm()
        ns = {"__name__": "panel_program"}
        exec(code, ns)
        if not callable(ns.get("draw")):
            raise ValueError("draw(m, frame, state) fehlt")
        self.reset()
        self.mode = "python"
        self.code = code
        self.callback = ns["draw"]
        self.draw()

    def draw(self):
        started = ticks_ms()
        m = self.m
        m.clear()
        if self.live is not None:
            m.master = 255
            self.delay = self.live.draw(m,started)
            if not self.delay:
                self.fps = 0
        elif self.callback:
            m.master = 255
            delay = self.callback(m, self.frame, self.state)
            self.delay = number(delay, 16, 5000) if delay is not None else 0
            m.master = number(m.master, 0, 255)
        else:
            s = self.spec
            m.master = 0 if self.mode == "off" else 255
            if self.mode == "led":
                import plled
                self.delay=plled.render(m,s[2],self.frame)
            elif self.mode in ("animation","effect"):
                import planim
                planim.render(m,s[2],self.frame)
                self.delay = self.raw.get("ms",120)
                if self.mode=="animation" and not self.raw.get("loop",True) and self.frame+1>=len(s[2][1]):
                    self.delay = 0
            elif self.mode == "pixels":
                m.set_pixel_bitmap_rgb(0, 0, m.width, m.height, s[2])
            elif self.mode in ("text", "scroll"):
                x = (m.width-s[6])//2
                if self.mode == "scroll":
                    self.delay = s[5]
                    x = m.width-1-self.frame % (m.width+s[6]+1)
                y = (m.height-s[7])//2
                m.set_text(x, y, s[2], s[4], font=s[3])
        m.show()
        self._schedule(started)
        if self.delay:
            self._sample(ticks_ms())
        self.frame = (self.frame + 1) % 10000000

    def brightness(self, obj):
        if type(obj) is not dict or len(obj) != 1:
            raise ValueError("Nur brightness erwartet")
        self.light.change(obj.get("brightness"))
        self.m.show()  # No draw callback, advance or restart.

    def fail(self, exc):
        self.scene({"mode":"off"})
        self.error = repr(exc)[:150]
        gc.collect()

    def save(self):
        if self.live is not None:
            raise ValueError("MCP-Szene als Motiv mit panel_store sichern")
        self.light.persist()
        if self.code:
            data = "P" + self.code
        else:
            data = "J" + json.dumps(self.raw)
        atomic("pl.start", data)
        remove("pl.paused")

    def resume(self):
        data = read("pl.start")
        if read("pl.paused"):
            self.error = "Autostart pausiert. Nach Test neu speichern."
        elif data.startswith("P"):
            self.program(data[1:])
        elif data.startswith("J"):
            obj = json.loads(data[1:])
            if type(obj) is dict:
                obj.pop("brightness", None)
            self.scene(obj)
        else:
            self.scene({"mode":"text", "text":"PICO W" if self.m.width>=24 else "OK", "font":"mini"})
