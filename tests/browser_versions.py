"""Offline test of opt-in requests, the catalogue and 7/8 character boundaries."""
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import zipfile
from playwright.sync_api import sync_playwright, expect

root = Path(__file__).resolve().parents[1]
url = Path(sys.argv[1]).resolve(strict=True).as_uri()
prefix = "https://api.github.com/repos/Tr4shb1t/Pixelled-Studio/contents/updates/"
index = json.loads((root/'dist/updates/stable.json').read_bytes())
release = index["releases"][0]
mock = {p.name:p.read_bytes() for d in ("updates","dist/updates") for p in (root/d).glob("*.json")}
for record in index["releases"]:
    for kind in ("studio","pixelled"):
        sha = record[kind+"Hash"]
        assert hashlib.sha256(mock[sha+".json"]).hexdigest()==sha
extra = dict(release,studio="99.0.0",minimumSetup="99.0.0")
less = dict(release,studio="0.1.1")
catalogue = dict(index,setup="99.0.0",releases=[extra,less,release,next(item for item in index["releases"] if item["studio"]=="0.2.0"),index["releases"][-1]])
mock["stable.json"] = json.dumps(catalogue).encode()
events = []
errors = []
issue = ""

def serve(route):
    req = route.request
    events.append(req.url)
    assert req.url.startswith(prefix) and req.url.endswith("?ref=main")
    assert req.method=="GET" and not req.post_data
    assert not ({"authorization","cookie","referer"} & req.headers.keys())
    key = req.url[len(prefix):].split("?")[0]
    assert key in mock
    if issue=="offline":
        return route.abort()
    data = mock[key]
    if issue=="integrity" and key==release['pixelledHash']+'.json':
        data += b'\n'
    route.fulfill(body=data,headers={"Access-Control-Allow-Origin":"*"},content_type="application/json")

with tempfile.TemporaryDirectory() as temp, sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM"))
    p = browser.new_page(viewport={"width":390,"height":844})
    p.set_default_timeout(5000)
    p.on("pageerror",lambda e: errors.append(str(e)))
    p.route("https://**/*",serve)
    p.goto(url)
    assert not events
    def click(name="next"):
        p.click("#"+name)
    def submit(name):
        p.check("#agree")
        with p.expect_download() as e:click()
        path = Path(temp)/name
        e.value.save_as(path)
        return path
    def load(kind,path):
        click()
        p.click('[data-mode='+kind+']')
        p.set_input_files("#importFile",path)
        expect(p.locator("#importState")).to_contain_text("Geladen")
    def password(pw):
        p.fill("#pw1",pw)
        p.fill("#pw2",pw)
        click()
    click()
    click()
    click("useAP")
    p.fill("#apKey","abc1234")
    click()
    expect(p.locator("#error")).to_contain_text("8")
    p.fill("#apKey","abc12345")
    click()
    password("1234567")
    expect(p.locator("#error")).to_contain_text("8")
    p.check("#mcp")
    click("allTools")
    assert p.locator("#tools input:checked").count()==29
    p.uncheck("#panel_off")
    expect(p.locator("#toolCount")).to_contain_text("28 von 29")
    password("12345678")
    expect(p.locator("#review")).to_contain_text("28 Werkzeuge")
    orig = submit("offline.zip")
    with zipfile.ZipFile(orig) as z:
        perms=json.loads(z.read("Pico/pl.mcp"))["tools"]
        assert len(perms)==28 and "panel_off" not in perms
    load("edit",orig)
    click()
    click()
    p.fill("#apKey","1234567")
    click()
    expect(p.locator("#error")).to_contain_text("8")
    p.fill("#apKey","new12345")
    click()
    password("tooShrt")
    expect(p.locator("#error")).to_contain_text("8")
    click("allTools")
    password("aNewPass")
    expect(p.locator("#review")).to_contain_text("29 Werkzeuge")
    edited=submit("edited.zip")
    with zipfile.ZipFile(edited) as z:
        assert len(json.loads(z.read("Pico/pl.mcp"))["tools"])==29
    load("update",edited)
    assert not events
    issue="offline"
    click("checkVersions")
    expect(p.locator("#vState")).to_contain_text("Weiterhin aktiv")
    assert len(events)==1
    issue=""
    click("checkVersions")
    expect(p.locator("#newSetup")).to_be_visible()
    expect(p.locator("#pairs option")).to_have_count(4)
    assert p.evaluate("document.documentElement.scrollWidth===innerWidth")
    p.select_option("#pairs","1")
    click("usePair")
    expect(p.locator("#selection")).to_contain_text("0.2.0")
    assert p.locator("#panel_diagnostics").is_disabled()
    assert p.locator("#panel_layers").is_enabled()
    click("resetVersions")
    p.select_option("#pairs","2")
    click("usePair")
    expect(p.locator("#selection")).to_contain_text("0.1.2")
    click("resetVersions")
    p.select_option("#pairs","3")
    click("usePair")
    expect(p.locator("#vState")).to_contain_text("Unbekanntes Paketformat")
    p.select_option("#pairs","0")
    issue="integrity"
    click("usePair")
    expect(p.locator("#vState")).to_contain_text("Prüfsumme stimmt nicht")
    expect(p.locator("#origin")).to_have_text("Enthalten")
    issue=""
    click("usePair")
    expect(p.locator("#origin")).to_have_text("Von GitHub")
    click("resetVersions")
    expect(p.locator("#origin")).to_have_text("Enthalten")
    click("usePair")
    expect(p.locator("#origin")).to_have_text("Von GitHub")
    p.check("#includeLibrary")
    click()
    expect(p.locator("#review")).to_contain_text("enthalten")
    updated=submit("online.zip")
    with zipfile.ZipFile(updated) as z, zipfile.ZipFile(edited) as prev, zipfile.ZipFile(orig) as source:
        assert z.read("Privat/device.json")==prev.read("Privat/device.json")
        assert z.read("Pico/studio.gz")==prev.read("Pico/studio.gz")
        assert z.read("Pico/pixelled/_native.mpy")==source.read("Pico/pixelled/_native.mpy")
        assert z.read("Pico/pixelled/_fast.mpy")==source.read("Pico/pixelled/_fast.mpy")
        assert not {"Pico/plsettings.py","Pico/pl.mcp","Pico/pl.level"}.intersection(z.namelist())
    assert len(events)==13 and not errors,(len(events),errors)
    browser.close()
    print("OK · compatible versions, SHA-256, offline fallback, library opt-in, MCP and 7/8 characters")
