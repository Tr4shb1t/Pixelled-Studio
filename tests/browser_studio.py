"""Run from browser_setup.py using fresh fixtures, never a real device."""
import atexit
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import time
import zipfile

if os.getenv("PL_DISPOSABLE") != "1":
    sys.exit("Run tests/browser_setup.py with PL_PIXELLED and PL_MICROPYTHON.")
root = Path(__file__).resolve().parents[1]
pico = Path("Pico")
pico.mkdir()
for name in ("new","ap"):
    with zipfile.ZipFile("tmp/"+name+".zip") as z:
        z.extractall()
# Test the packaged bytecode. For upgrades, swap the base library with
# the requested release asset before starting Unix MicroPython.
library = Path(os.environ["PL_PIXELLED"]) / "pico_w_mpy" / "pixelled"
if not (library / "_native.mpy").exists():
    assert (library / "__init__.mpy").is_file()
    shutil.rmtree(pico / "pixelled")
    shutil.copytree(library, pico / "pixelled")
else:
    for module in library.glob("*.mpy"):
        assert (pico / "pixelled" / module.name).read_bytes() == module.read_bytes()
# The Unix interpreter cannot import ARMv6-M Viper code.
(pico/"studio"/"plcolor.mpy").unlink()
shutil.copyfile(Path(__file__).resolve().parents[1]/"pico"/"plcolor.py",pico/"studio"/"plcolor.py")
with socket.socket() as sock:
    sock.bind(("127.0.0.1",0))
    port=sock.getsockname()[1]
addr="127.0.0.1:"+str(port)
main=pico/"main.py"
code=main.read_text().replace('"/studio"','"studio"')
code=code.replace('"0.0.0.0", 80','"127.0.0.1", '+str(port)).replace("cfg.PIN, cfg.LIMIT","None, cfg.LIMIT")
main.write_text(code.replace("import machine","import fake_machine as machine"))
(pico/"fake_machine.py").write_text("""
WDT_RESET=1
def reset_cause():return 2
class WDT:
    def __init__(self,timeout):pass
    def feed(self):pass
""")
radio=(root/"tests/test_wifi.py").read_text().split("class Radio:")[1].split("class WLAN:")[0]
(pico/"network.py").write_text("class Radio:"+radio+"""
def hostname(name):pass
class WLAN(Radio):
    IF_STA=0
    IF_AP=1
    SEC_WPA_WPA2=0x400006
    def status(self,typ):return [b"host"]
    def isconnected(self):raise AssertionError()
    def connect(self,*args):raise AssertionError()
""")
# Unix uses 64-bit objects. Run the integration scenario with a fixed heap.
mp=subprocess.Popen([os.environ["PL_MICROPYTHON"],"-X","heapsize=210k","main.py"],cwd=pico)
def stop():
    if mp.poll() is None:
        mp.terminate()
    mp.wait(timeout=5)
atexit.register(stop)
time.sleep(0.7)
assert mp.poll() is None

from playwright.sync_api import sync_playwright
from pathlib import Path
import sys,threading,json,http.client
sys.path.insert(0,'Privat')
import studio
d=json.loads(Path('Privat/device.json').read_text())
panel=studio.Panel('127.0.0.1',d['token'],d['admin'],port)
server=studio.HTTPServer(('127.0.0.1',0),studio.Handler)
studio.HOST='127.0.0.1:'+str(server.server_port)
server.panel=panel
threading.Thread(target=server.serve_forever,daemon=True).start()
import test_pico;test_pico.check(panel)
print('MCP',studio.mcp_local.test(panel,studio.PRIVATE))
def call(path,body,token=d['token']):
 c=http.client.HTTPConnection('127.0.0.1',port);c.request("POST",path,body,{'Authorization':'Bearer '+token});r=c.getresponse();data=r.read();return r.status
assert call('/admin/run','pass')==403
assert call('/api/scene','{"mode":"python"}')>=400
assert call('/api/scene','{"mode":"led","ms":80,"ops":[["import",null]]}')>=400
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=os.getenv("CHROMIUM"))
 p=b.new_page(viewport={'width':1270,'height':920},locale="de-DE")
 p.set_default_timeout(3900)
 errors=[]
 p.on('pageerror',lambda e: (errors.append(str(e)),print('ERR',e)))
 p.on('console',lambda msg:print('LOG',msg.text[:100]))
 p.on('dialog',lambda dlg:dlg.accept())
 p.route("http://pixelled.test/**", lambda route: route.continue_(url=route.request.url.replace("pixelled.test",addr)))
 p.goto('http://pixelled.test/')
 assert not p.evaluate('isSecureContext')
 def tab(k):p.click('[data-tab='+k+']')
 def ready():
  for i in range(220):
   if not p.evaluate('busy'):break
   p.wait_for_timeout(60)
  print(p.inner_text('#meta'),p.inner_text('#msg'))
 def go(k,expect=None):
  p.click('#'+k)
  ready()
  if expect:assert expect in p.inner_text('#meta'),expect
 print('loaded',p.title())
 if not p.is_visible('#token'):p.click('#connect')
 p.fill('#token','Display#Ä123')
 p.check('#remember')
 p.evaluate("window.framesSeen=0;setInterval(()=>window.framesSeen++,25)")
 p.press('#token','Enter')
 p.locator('#loginProgress').wait_for()
 ready()
 assert p.inner_text('#connect')=='Abmelden'
 print('login',p.inner_text('#loginTimes'),p.inner_text('#radioText'),p.evaluate('framesSeen'))
 assert 'WASM' in p.inner_text('#loginTimes') and p.evaluate('framesSeen')>1
 assert p.evaluate("!!localStorage.getItem(sessionKey)")
 p.reload()
 ready()
 assert p.inner_text('#connect')=='Abmelden'
 go('send','pixels')
 tab('animation')
 p.click('#aRates [data-ms="16"]')
 assert p.input_value('#aMs')=='16' and '60 FPS' in p.inner_text('#aFPS')
 go('aSend','animation')
 p.wait_for_function("document.getElementById('rate').textContent.includes('FPS')")
 print("Simulated display",p.inner_text('#metrics'))
 status=panel.request('/api/status')
 assert status['frame_ms']==16 and status['motion']['cached']
 def run_live():
  p.check('#liveStats')
  for i in range(5):
   tab('pixels'); go('send','pixels')
   tab('animation'); p.click('#aRates [data-ms="16"]'); go('aSend','animation')
   for j in range(60):
    if p.evaluate("document.getElementById('rate').textContent.includes('FPS') && !metricRead"):break
    p.wait_for_timeout(100)
   else:raise AssertionError(p.inner_text('#metrics'))
   assert p.evaluate("!busy && connected && $('liveStats').checked")
  p.uncheck('#liveStats')
  print("Live 5/5",p.url)
 run_live()
 p.set_viewport_size(dict(width=390,height=844))
 assert p.evaluate("document.documentElement.scrollWidth===innerWidth")
 p.set_viewport_size(dict(width=1270,height=920))
 go('aPause')
 assert p.inner_text('#rate')=='Standbild'
 go('aPause')
 p.click('#aRates [data-ms="50"]')
 go('aSpeed')
 assert panel.request('/api/status')['frame_ms']==50
 p.click('#aEffects')
 go('aSend','effect')
 p.select_option('#aKind','pulse')
 p.check('#aCustom')
 p.click('#aRates [data-ms="16"]')
 go('aSend','effect')
 pulse=panel.request('/api/status')
 assert pulse['motion']['effect']=='pulse' and pulse['frame_ms']==16 and not pulse['error']
 tab('code');go('run','led');go('save','led')
 p.fill('#source','def draw(m, frame, state):\n    import os\n    return 100')
 go('run');assert 'Zeile' in p.inner_text('#msg')
 assert not p.is_visible('[data-tab=mcp]')
 with p.expect_navigation():p.click('#connect')
 assert not p.evaluate("localStorage.getItem(sessionKey)")
 p.goto('http://'+studio.HOST+'/')
 ready();run_live();tab('code');go('run','python')
 assert call('/api/start','')==403
 tab('mcp')
 p.click('#mcpAll')
 assert p.evaluate("toolIds.every(id=>document.getElementById(id).checked)")
 p.uncheck('#panel_off')
 assert p.evaluate("toolIds.filter(id=>document.getElementById(id).checked).length===28")
 p.check('#panel_off')
 go('mcpSave')
 go('mcpTest')
 assert '29 Werkzeuge' in p.inner_text('#mcpNotice'),p.inner_text('#mcpNotice')
 test_pico.layers_demo(panel)
 assert panel.request("/api/status")["mode"]=="layers"
 snapshot=panel.rpc(studio.mcp_local.access(panel,studio.PRIVATE),"test~id","tools/call",
                    {"name":"panel_snapshot","arguments":{}},"2025-11-25")
 pixels=json.loads(snapshot["content"][0]["text"])
 assert len(bytes.fromhex(pixels["rgb"]))==pixels["width"]*pixels["height"]*3
 assert not snapshot["isError"]
 go('refresh','layers')
 assert not p.is_visible('#save')
 go('maintenance')
 assert Path('Pico/pl.usb').read_bytes()==b'1'
 go('maintenance')
 assert not Path('Pico/pl.usb').exists()
 assert not errors,errors
 print('browser integration OK')
 b.close()
# Stage the actual RP2040 files through signed requests. Unix MicroPython
# cannot run RP2040 native code, so verify the trial ticket and bytes only.
ota=Path("Privat/Pixelled-1.2.0-Pico-W.zip").read_bytes()
assert panel.upload(ota)=={"restarting":True}
assert (pico/"pl.trial").read_text()=="A"
for name,value in studio.package(ota).items():
 assert (pico/"pl_A"/"pixelled"/name).read_bytes()==value
print('Signed OTA to inactive slot OK')
stop()
server.shutdown()
server.server_close()
