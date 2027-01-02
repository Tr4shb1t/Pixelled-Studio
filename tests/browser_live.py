"""Race the built UI against delayed status reads, without a physical Pico."""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright

html = (Path(__file__).resolve().parents[1] / "web/studio.html").read_text()
mock = """
window.reads = 0;
window.sends = 0;
window.inFlight = 0;
window.overlap = false;
window.stall = false;
window.fetch = async (path, opts) => {
  const write = path === '/api/scene';
  if (write) ++sends;
  else ++reads;
  if (++inFlight > 1) overlap = true;
  return {ok:true, status:200, json:async () => {
    try {
      if (!write && stall) await new Promise((resolve,reject) => {
        window.release = resolve;
        opts.signal.addEventListener('abort', () => reject(new Error('timeout')), {once:true});
      });
      return {studio:'0.2.1', frame_ms:16, fps:write?60:55, free:60000,
        color_profile:'gamma18-sat110', animations:true, mode:'animation', brightness:5, limit:64, applied:5,
        motion:{ms:16, paused:false, frames:8}};
    } finally { --inFlight; }
  }};
};
"""


def scenario(browser, expert):
    p = browser.new_page()
    p.set_default_timeout(6500)
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e)))
    doc = html.replace('data-admin="0"', 'data-admin="1"', 1) if expert else html
    p.route("http://studio.test/", lambda r: r.fulfill(body=doc, content_type="text/html"))
    p.add_init_script(mock)
    p.goto("http://studio.test/")
    if not expert:
        p.evaluate("token='dummy'; request('/api/status')")
    p.wait_for_function("connected && !busy")
    assert "Gamma 1,8 · Sättigung 110 %" in p.inner_text("#limitInfo")
    p.click("[data-tab=animation]")
    p.click('#aRates [data-ms="16"]')
    p.evaluate("stall=true")
    p.check("#liveStats")
    p.wait_for_function("inFlight===1")
    assert p.evaluate("!busy && !$('send').disabled")
    p.click("#aSend")
    p.wait_for_function("sends===1 && !busy")
    assert p.evaluate("connected && !overlap && $('rate').textContent.includes('60,0')")
    # A stale read after switching off must not change the rate or poll again.
    p.wait_for_function("inFlight===1")
    p.uncheck("#liveStats")
    p.evaluate("release()")
    p.wait_for_function("inFlight===0")
    assert p.evaluate("reads===3 && !busy && $('rate').textContent.includes('60,0')")
    p.check("#liveStats")
    p.wait_for_function("inFlight===1")
    p.wait_for_function("$('rate').textContent==='Keine Daten'")
    assert p.evaluate("connected && !busy")
    p.evaluate("stall=false")
    p.wait_for_function("$('rate').textContent.includes('55,0')")
    p.uncheck("#liveStats")
    assert p.evaluate("sends===1 && reads===5 && !overlap && connected && !busy")
    assert not errors, errors
    p.close()
    print("Live OK", "expert" if expert else "direct")


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM"))
        for expert in (False, True):
            scenario(browser, expert)
        browser.close()
