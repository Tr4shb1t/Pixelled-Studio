"""Pixelled Studio, MicroPython RP2040. Start from the root of the Pico W."""
import sys
import time
import gc
import machine
import asyncio
import plsettings as cfg
sys.path.insert(0,"/studio")
from plstore import Slots, atomic, read, remove

wdt = None

def arm():
    global wdt
    if wdt is None:
        wdt = machine.WDT(timeout=8000)
    wdt.feed()


async def run():
    from plapp import App
    from plhttp import Http
    import plwifi
    wlan, hotspot = plwifi.start(cfg)
    if hotspot:
        print("Pixelled Hotspot", cfg.AP_SSID)
    # RP2040 can report machine.reset() as WDT_RESET as well.
    expected = read("pl.expected")
    remove("pl.expected")
    if read("pl.loading"):
        # A previous non-trial package hung during startup.
        atomic("pl.active", "base")
        remove("pl.loading")
    slots = Slots()
    if not expected and machine.reset_cause() == machine.WDT_RESET:
        if not read("pl.paused"):
            atomic("pl.paused", "1")
    if slots.slot != "base":
        if not slots.pending:
            atomic("pl.loading", slots.slot)
        sys.path.insert(0, "/pl_" + slots.slot)
        arm()
    try:
        gc.collect()
        import pixelled
        app = App(pixelled, slots, cfg.PIN, cfg.LIMIT, arm)
        remove("pl.loading")
    except Exception as e:
        sys.print_exception(e)
        if slots.slot != "base":
            slots.fallback()
            atomic("pl.expected", "1")
            machine.reset()
        raise
    app.radio = plwifi.monitor(wlan, hotspot)
    http = Http(app, cfg.TOKEN, cfg.ADMIN)
    server = None
    d = app.display
    start = retry = last = time.ticks_ms()
    intro = None
    if not slots.pending:
        print("Pixelled", pixelled.__version__, "Slot", slots.slot)
    while True:
        if wdt:
            wdt.feed()
        now = time.ticks_ms()
        if http.sessions:
            http.expire(now)
        app.light.flush(now)
        if slots.pending:
            app.left = max(0, 120 - time.ticks_diff(now, start)//1000)
            if app.left == 0:
                slots.reboot = True
        if slots.reboot:
            await asyncio.sleep_ms(650)
            atomic("pl.expected", "1")
            machine.reset()
        if plwifi.ready(wlan, hotspot):
            if server is None:
                try:
                    server = await asyncio.start_server(http.client, "0.0.0.0", 80, 2)
                    if not slots.pending and getattr(cfg,"SHOW_IP",True) and not d.error and not d.callback and d.mode!="off":
                        addr=wlan.ifconfig()[0]
                        intro=(d.spec,addr,d.m.text_width(addr,font="mini"),now)
                    print("Pixelled Studio 0.1.2 | http://" + wlan.ifconfig()[0], "| RAM", gc.mem_free(), "Bytes")
                except OSError:
                    await asyncio.sleep_ms(500)
            retry = now
        elif not hotspot and time.ticks_diff(now, retry) > 20000:
            retry = now
            try:
                wlan.disconnect()
                wlan.connect(cfg.SSID, cfg.PASSWORD)
            except OSError:
                pass
        if intro:
            spec,addr,width,since=intro
            elapsed=time.ticks_diff(now,since)
            x=d.m.width-1-elapsed//68
            if spec is not d.spec:
                intro=None
            elif x < -width:
                intro=None
                try:
                    d.draw()
                except Exception as e:
                    d.fail(e)
            elif time.ticks_diff(now,last)>=55:
                last=now
                d.m.clear()
                d.m.set_text(x,(d.m.height-5)//2,addr,(45,220,150),font="mini")
                d.m.show()
        if not intro and d.delay and time.ticks_diff(now, last) >= d.delay:
            last = now
            try:
                d.draw()
            except Exception as e:
                d.fail(e)
        await asyncio.sleep_ms(10)


def usb_once():
    if read("pl.usb") != "1":
        return False
    remove("pl.usb")
    remove("pl.expected")
    print("Pixelled USB-Wartung | Studio pausiert. Neustart beendet Wartung.")
    return True


if __name__ == "__main__" and not usb_once():
    try:
        asyncio.run(run())
    finally:
        asyncio.new_event_loop()
