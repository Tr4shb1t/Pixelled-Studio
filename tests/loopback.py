"""Unix MicroPython test fixture. Run ONLY inside a disposable test directory.
Set PL_TEST_TOKEN and PL_TEST_ADMIN to fresh, throwaway hex keys.
Copy pico/*.py (except main.py), studio.gz and the external pixelled/ here first.
"""
import asyncio, os, time
import pixelled
from plapp import App
from plhttp import Http
from plstore import Slots

async def run():
    app = App(pixelled, Slots(), None, 12, lambda: None)
    http = Http(app, os.getenv("PL_TEST_TOKEN"), os.getenv("PL_TEST_ADMIN"))
    server = await asyncio.start_server(http.client, "127.0.0.1", 18808, 2)
    print("loopback ready")
    while not app.slots.reboot:
        await asyncio.sleep_ms(50)
        app.light.flush(time.ticks_ms())
        if app.display.delay:
            app.display.draw()
    await asyncio.sleep_ms(300)

asyncio.run(run())
