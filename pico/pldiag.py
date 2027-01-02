"""Bounded RAM-only metrics. Never retain client input, addresses or credentials."""
import gc
from plhw import MCP_BODY
from pldisplay import ticks_ms, ticks_diff, ticks_add


class Trace:
    def __init__(self):
        self.t = ticks_ms()
        self.kind = "http"
        self.seq = self.size = self.code = 0
        self.error = ""
        self.parts = [0, 0, 0, 0, 0]
        self.fault_phase = None
        self.phase = 0
        self.received = 0
        self.drain = ""
        self.tx = None

    def mark(self, phase):
        now = ticks_ms()
        self.parts[self.phase] += max(0, ticks_diff(now, self.t))
        self.t = now
        self.phase = phase


class Diagnostics:
    def __init__(self):
        self.start = self.last = self.sample = ticks_ms()
        self.seconds = self.gap = self.count = self.fail = self.slow = 0
        self.serial = self.down = self.peak = 0
        self.ready = self.clients = self.low = self.worst = self.current = None
        self.radio = {}
        self.ram = {}
        self.low_at = self.last_413 = self.last_fault = None
        self.display = self.low_mode = self.low_effect = None
        self.low_frames = self.low_cached = None
        self.rejected = 0
        self.snapshot_tx = None
        self.early_gc = 0
        self.heap_check = self.start
        self.collected = None
        self.history = []
        self.events = []

    def begin(self):
        trace = Trace()
        self.serial = self.serial % 99999999 + 1
        trace.seq = self.serial
        return trace

    def memory(self, stage="loop", trace=None):
        if hasattr(gc, "mem_free"):
            n = gc.mem_free()
            try:
                if n < self.ram.get(stage, 10000000):
                    self.ram[stage] = n
                if self.low is None or n < self.low:
                    self.low_at = (self.seconds, stage, trace.kind if trace else "loop",
                                   trace.seq if trace else 0)
                    # Keep only the validated mode, effect ID and small scalars.
                    # Never retain the previous scene, palette or image data.
                    d = self.display
                    if d is not None:
                        self.low_mode = d.mode
                        self.low_effect = d.raw.get("effect") if d.mode == "effect" else None
                        self.low_frames = len(d.spec[2][1]) if d.mode == "animation" else None
                        self.low_cached = d.spec[2][4] is not None if d.mode == "animation" else None
                    self.low = n
            except MemoryError:
                pass
            return n

    def guard_heap(self, now):
        # Rate-limit collection even if most objects are still live.
        if ticks_diff(now, self.heap_check) < 500:
            return
        self.heap_check = now
        if not hasattr(gc, "mem_free") or gc.mem_free() >= 12288:
            return
        self.memory("loop")
        if self.collected is not None and ticks_diff(now, self.collected) < 2000:
            return
        self.collected = now
        gc.collect()
        self.early_gc += 1
        self.memory("early_gc")

    def event(self, kind, value=0):
        if len(self.events) >= 10:
            self.events.pop(0)
        self.events.append((self.seconds, kind, value))

    def tick(self, now, ready, radio):
        gap = ticks_diff(now, self.last)
        self.last = now
        # Keep a rolling reference so uptime survives ticks_ms wraparound.
        elapsed = ticks_diff(now, self.start)
        if elapsed >= 1000:
            n = elapsed // 1000
            self.seconds += n
            self.start = ticks_add(self.start, n * 1000)
        if gap > self.gap:
            self.gap = gap
            if gap >= 500:
                self.event("loop_gap", gap)
        self.guard_heap(now)
        changed = ready != self.ready
        if changed:
            if self.ready is True and ready is False:
                self.down += 1
            self.ready = ready
            self.event("link_up" if ready else "link_down")
        if not changed and self.radio and ticks_diff(now, self.sample) < 5000:
            return
        self.sample = now
        self.memory()
        try:
            info = radio()
            if info.get("mode") == "ap":
                self.radio = dict(mode="ap", clients=info.get("clients"))
            else:
                self.radio = dict(mode="station", rssi=info.get("rssi"), pm_none=info.get("pm_none"))
        except (MemoryError, OSError):
            return
        n = self.radio.get("clients")
        if n is not None and n != self.clients:
            self.event("clients", n)
            self.clients = n

    def finish(self, trace):
        trace.mark(trace.phase)
        total = sum(trace.parts)
        error = trace.error
        if not error and trace.code >= 400:
            error = "http_error"
        if trace.kind in ("diagnostics","challenge") and not error:
            return
        self.count += 1
        if trace.code == 413:
            self.rejected += 1
            self.last_413 = dict(at_s=self.seconds, seq=trace.seq, kind=trace.kind,
                                 body_B=trace.size, received_B=trace.received, drain=trace.drain)
        if trace.error in ("timeout", "transport", "memory", "short_body", "busy"):
            self.last_fault = dict(at_s=self.seconds, seq=trace.seq, kind=trace.kind,
                                   body_B=trace.size, received_B=trace.received,
                                   phase=trace.fault_phase or ("queue","gc","read","work","write")[trace.phase],
                                   error=trace.error)
        if error:
            self.fail += 1
            self.event(error, trace.code)
        if total >= 1000:
            self.slow += 1
            if not error:
                self.event("slow", total)
        # Compact positional rows keep the report below the local proxy limit.
        row = (self.seconds, trace.kind, trace.code, trace.size, total,
               trace.parts[0], trace.parts[1], trace.parts[2],
               trace.parts[3], trace.parts[4], error, trace.seq)
        if len(self.history) >= 10:
            self.history.pop(0)
        self.history.append(row)
        if not self.worst or total > self.worst[4]:
            self.worst = row

    def report(self):
        free = self.memory("report", self.current)
        return dict(schema=1, uptime_s=self.seconds, wifi=self.radio, ready=self.ready,
                    link_losses=self.down, free_B=free, min_free_B=self.low,
                    max_loop_ms=self.gap, requests=self.count, errors=self.fail,
                    slow_1s=self.slow, peak_clients_http=self.peak,
                    columns=("at_s","kind","http","body_B","total_ms","queue_ms",
                             "gc_ms","read_ms","work_ms","write_ms","error","seq"),
                    min_mode=self.low_mode, min_effect=self.low_effect,
                    min_frames=self.low_frames, min_cached=self.low_cached,
                    snapshot_tx=self.snapshot_tx, early_gc=self.early_gc,
                    mcp_limit_B=MCP_BODY, ram_min_B=self.ram, min_at=self.low_at,
                    rejected_413=self.rejected, last_413=self.last_413, last_fault=self.last_fault,
                    recent=self.history, worst=self.worst, events=self.events)
