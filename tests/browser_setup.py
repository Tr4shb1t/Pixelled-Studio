from playwright.sync_api import sync_playwright
from pathlib import Path
import zipfile,json,os,ast,hashlib,gzip,sys
import tempfile,subprocess
url=(Path(sys.argv[1]) if len(sys.argv)>1 else Path('Pixelled-Studio-Setup-0.2.1.html')).resolve(strict=True).as_uri()
root=Path(__file__).resolve().parents[1]
record=json.loads((root/'dist/updates/stable.json').read_bytes())['releases'][0]
import base64
sys.path.insert(0,str(root))
from studio import package
expected_http=base64.b64decode(json.loads((root/'dist/updates'/(record['studioHash']+'.json')).read_bytes())['files']['Pico/studio/plhttp.mpy'])
with tempfile.TemporaryDirectory() as temp, sync_playwright() as pw:
 os.chdir(temp)
 Path('tmp').mkdir()
 b=pw.chromium.launch(executable_path=os.getenv('CHROMIUM'))
 p=b.new_page(viewport={'width':1270,'height':920},locale="de-DE")
 p.set_default_timeout(3500)
 errors=[]
 p.on('pageerror',lambda e: (errors.append(str(e)),print('ERR',e)))
 p.on('console',lambda msg:print('LOG',msg.text[:150]))
 p.on('request',lambda r:errors.append(r.url) if r.url.startswith('http') else None)
 p.goto(url)
 p.screenshot(path='wiz.png',full_page=True)
 def nxt():
  p.click('#next')
  if p.is_visible('#error'):raise Exception(p.inner_text('#error'))
 def save(name):
  p.check('#agree')
  with p.expect_download() as e:nxt()
  kind={'new':'Install','mobile':'Install','update':'Update','old':'Update',
        'apupdate':'Update','edit':'Config','ap':'Config','back':'Config'}[name]
  expected=f'Pixelled-Studio-{kind}-0.2.1.zip'
  assert e.value.suggested_filename==expected, e.value.suggested_filename
  assert p.get_attribute('#again','download')==expected
  assert p.inner_text('#fileName').startswith(expected+' · ')
  e.value.save_as('tmp/'+name+'.zip')
  z=zipfile.ZipFile('tmp/'+name+'.zip')
  assert z.testzip() is None
  assert z.read('Pico/studio/plhttp.mpy')==expected_http
  assert 'Pico/studio/pldiag.mpy' in z.namelist()
  assert z.read('Pico/studio/plcolor.mpy')[:3]==bytes([77,6,19])
  assert z.read('Privat/Farbtempo.py')==(root/'examples/color_timing.py').read_bytes()
  assert z.read('Privat/Farbkontrolle.py')==(root/'examples/color_check.py').read_bytes()
  assert z.read('LICENSE-Studio.txt')==(root/'LICENSE').read_bytes()
  studio=json.loads(z.read('Privat/versions.json'))['studio']
  assert json.loads(z.read('Privat/versions.json')).get('build') is None
  assert z.read('Privat/test_mcp_3h.py')==(root/'tools/test_mcp_3h_diagnose.py').read_bytes()
  assert z.read('Privat/test_mcp_gross.py')==(root/'tools/test_mcp_gross.py').read_bytes()
  assert z.read('Privat/Diagnose.md')==(root/'docs/diagnostics-test.md').read_bytes()
  assert ('Pixelled Studio '+studio+' | http://').encode() in z.read('Pico/main.py')
  assert gzip.decompress(z.read('Pico/studio.gz'))==z.read('Privat/web/studio.html')
  print(name,len(z.namelist()),z.getinfo('Pico/studio.gz').file_size)
  return z,json.loads(z.read('Privat/device.json'))
 def load(kind,path):
  nxt()
  p.click('[data-mode='+kind+']')
  p.set_input_files('#importFile',path)
  p.locator('#importState').filter(has_text='Geladen').wait_for()
  nxt()
 nxt();p.click('#view');p.screenshot(path='wiring.png',full_page=True);p.click('#view')
 nxt()
 p.fill('#ssid','Tëst"W\\LAN');p.fill('#wifi',"A'bcD\\efg123");p.fill('#ip','192.0.2.123')
 nxt();p.fill('#pw1','Display#Ä123');p.fill('#pw2','Display#Ä123')
 p.check('#mcp');p.check('#panel_animation')
 nxt();z,c=save('new')
 cfg=ast.parse(z.read('Pico/plsettings.py'))
 d={s.targets[0].id:ast.literal_eval(s.value) for s in cfg.body}
 assert d['PASSWORD']==c['wifi'] and d['SSID']==c['ssid']
 assert d['USERHASH']==hashlib.sha256(hashlib.pbkdf2_hmac('sha256','Display#Ä123'.encode(),c['salt'].encode(),600000).hex().encode()).hexdigest()
 assert len({c['token'],c['admin'],c['mcpkey']})==3
 assert all(c[k].encode() not in z.read('Privat/web/studio.html') for k in ['ssid','wifi','token','admin','mcpkey','userhash'])
 z.extractall('tmp/device')
 load('update','tmp/new.zip')
 u,bak=save('update');assert c==bak
 ota=u.read('Privat/Pixelled-1.2.0-Pico-W.zip')
 assert all(c[k].encode() not in ota for k in ('token','admin','mcpkey','wifi'))
 modules=package(ota)
 assert len(modules)==11 and '_native.mpy' in modules
 for name,data in modules.items():
  assert data==z.read('Pico/pixelled/'+name)
 assert all(f in ['Pico/main.py','Pico/studio.gz'] or f.startswith('Pico/studio/') for f in u.namelist() if f.startswith('Pico/'))
 load('edit','tmp/device/Privat/device.json')
 p.select_option('#count','1');p.fill('#pw','16');p.select_option('#bpp','4')
 nxt();nxt();nxt();e,x=save('edit')
 assert all(x[k]==c[k] for k in ('token','admin','userhash','mcpkey'))
 assert 'Pico/pl.mcp' not in e.namelist()
 e.extractall('tmp/small')
 Path('tmp/plsettings.py').write_text(''.join(f'{k} = {d[k]!r}\n' for k in ('SSID','PASSWORD','TOKEN','ADMIN','PIN','LIMIT')))
 load('update','tmp/plsettings.py')
 g,v=save('old');assert v['preserve'] and v['wifi']==c['wifi']
 # A pre-hotspot wizard's device.json must still open as a station.
 old=dict(c)
 old.pop('netMode',None)
 Path('tmp/old.json').write_text(json.dumps(old))
 load('edit','tmp/old.json');nxt()
 assert p.input_value('#ssid')==c['ssid']
 p.click('#useAP')
 assert p.is_hidden('#station') and p.is_visible('#hotspot')
 generated=p.input_value('#apKey')
 assert len(generated)==16 and generated!=c['wifi']
 p.click('#newAP');assert p.input_value('#apKey')!=generated
 p.fill('#apKey','1234567');p.click('#next')
 assert p.is_visible('#error') and p.is_visible('#hotspot')
 p.click('#newAP')
 p.click('#useSTA')
 assert p.input_value('#wifi')==c['wifi']
 p.click('#useAP')
 apkey=p.input_value('#apKey')
 apname=p.input_value('#apName')
 assert apname.startswith('Pixelled-')
 nxt();nxt();assert '192.168.4.1' in p.inner_text('#review')
 assert apkey not in p.inner_text('#review')
 a,hot=save('ap')
 assert hot['netMode']=='ap' and hot['ip']=='192.168.4.1'
 assert hot['ssid']==apname and hot['wifi']==apkey
 assert all(hot[k]==c[k] for k in ('token','admin','userhash','mcpkey'))
 assert 'Pico/pl.mcp' not in a.namelist()
 assert all(old[k].encode() not in a.read(f) for k in ['ssid','wifi','ip'] for f in a.namelist())
 assert 'Pico/studio/plwifi.mpy' in a.namelist()
 assert a.read('Privat/web/studio.html')==z.read('Privat/web/studio.html')
 assert a.read('Pico/studio.gz')==z.read('Pico/studio.gz')
 assert all(apkey.encode() not in a.read(f) for f in a.namelist() if f not in ('Privat/device.json','Privat/Hotspot.html','Pico/plsettings.py'))
 assert json.loads(a.read('Privat/strata.json'))['pixelled']['url']=='http://192.168.4.1/mcp'
 acfg=ast.parse(a.read('Pico/plsettings.py'))
 ap={s.targets[0].id:ast.literal_eval(s.value) for s in acfg.body}
 assert ap['WIFI_MODE']=='ap' and ap['AP_SSID']==apname and ap['AP_PASSWORD']==apkey
 assert 'SSID' not in ap and 'PASSWORD' not in ap
 assert p.is_visible('#apHelp')
 load('update','tmp/ap.zip')
 u,bak=save('apupdate')
 assert bak==hot and 'Pico/plsettings.py' not in u.namelist()
 load('edit','tmp/ap.zip');nxt()
 assert p.is_visible('#hotspot') and p.input_value('#apKey')==apkey
 p.click('#useSTA')
 assert not p.input_value('#wifi') and not p.input_value('#ssid') and not p.input_value('#ip')
 p.fill('#ssid','StationTest');p.fill('#wifi','backToStation123')
 nxt();nxt();u,back=save('back')
 assert 'Privat/Hotspot.html' not in u.namelist() and back['netMode']=='station'
 assert all(apkey.encode() not in u.read(f) for f in u.namelist())
 nxt();nxt();nxt()
 p.click('#useAP')
 p.fill('#apName','Pico W;Ä <&>');p.fill('#apKey','WiFi"Key;a:b,c\\d')
 nxt();p.select_option('#access','key');nxt()
 f,h=save('mobile')
 assert 'Pico/pixelled/_fast.mpy' in f.namelist() and 'Privat/Hotspot.html' in f.namelist()
 assert h['access']=='key' and not h['mcp']
 Path('tmp/card.html').write_bytes(f.read('Privat/Hotspot.html'))
 card=b.new_page()
 card.goto(Path('tmp/card.html').resolve().as_uri())
 assert card.locator('svg').count()==2
 assert card.locator('code').nth(0).inner_text()==h['ssid']
 assert card.locator('code').nth(1).inner_text()==h['wifi']
 card.close()

 nxt();p.click('#theme');p.set_viewport_size({'width':390,'height':850})
 for _ in range(3):
  assert p.evaluate("document.documentElement.scrollWidth===innerWidth")
  nxt() if _<2 else None
 p.click('#useAP')
 assert p.evaluate("document.documentElement.scrollWidth===innerWidth")
 assert not errors,errors
 b.close()
 print('Setup OK')
 if os.getenv("PL_MICROPYTHON"):
  env=dict(os.environ,PL_DISPOSABLE="1")
  subprocess.run([sys.executable,str(Path(__file__).with_name("browser_studio.py"))],env=env,check=True)
