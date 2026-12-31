import gc
import json
from pldisplay import Display, Brightness, matrix
from plstore import remove, atomic


class App:
    def __init__(self, px, slots, pin, limit, arm):
        self.radio = None
        self.maintenance = False
        self.px = px
        self.slots = slots
        self.light = Brightness(limit)
        self.display = Display(matrix(px, pin, self.light), self.light, arm)
        self.left = 120 if slots.pending else 0
        if slots.pending:
            self.display.scene({"mode":"text", "text":"TEST" if self.display.m.width>=16 else "OK", "font":"mini"})
        else:
            try:
                self.display.resume()
            except Exception as e:
                self.display.fail(e)

    def status(self):
        d = self.display
        p = self.light
        return {"maintenance":self.maintenance, "wifi":self.radio() if self.radio else None, "studio":"0.2.0", "version":self.px.__version__, "slot":self.slots.slot,
                "trial":self.slots.pending, "seconds":self.left, "mode":d.mode,
                "limit":p.limit, "brightness":p.level, "applied":p.applied,
                "pending_save":p.dirty is not None,
                "error":d.error or p.warning,
                "fps":d.fps, "frame_ms":d.delay,
                "viper":bool(getattr(self.px,"VIPER",False)),
                "parallel_mix":bool(getattr(d.m,"parallel_mix",False)),
                "motion":d.motion(), "animations":True, "backend":d.m.backend, "free":gc.mem_free() if hasattr(gc, "mem_free") else None}

    def admin(self, path, body):
        s = self.slots
        if s.reboot:
            raise ValueError("Neustart laeuft")
        if self.maintenance and path in ("/admin/begin","/admin/launch","/admin/fallback"):
            raise ValueError("Erst USB-Wartung absagen")
        if path == "/admin/confirm":
            s.confirm()
            self.left = 0
        elif path == "/admin/fallback":
            s.fallback()
        elif s.pending:
            raise ValueError("Zuerst Testlauf bestaetigen")
        elif path == "/admin/maintenance":
            if body == b"cancel":
                remove("pl.usb")
                self.maintenance = False
            elif not body:
                atomic("pl.usb", "1")
                self.maintenance = True
            else:
                raise ValueError("Wartung nicht moeglich")
        elif path == "/admin/limit":
            self.light.configure(json.loads(body))
            self.display.m.show()
        elif path == "/admin/run":
            try:
                self.display.program(body.decode())
            except Exception as e:
                self.display.fail(e)
                raise
        elif path == "/admin/save":
            self.display.save()
        elif path == "/admin/clear":
            remove("pl.start")
            remove("pl.paused")
        elif path == "/admin/begin":
            s.begin(json.loads(body))
        elif path.startswith("/admin/chunk/"):
            _, _, _, name, pos = path.split("/")
            s.chunk(name, int(pos), body)
        elif path == "/admin/launch":
            s.launch()
        else:
            raise ValueError("Route unbekannt")
