function changedMcp(c){
 return !c.preserve&&(!base||base.preserve||base.mcp!==c.mcp||base.tools.join()!=c.tools.join()||on('rotate')&&c.mcp);
}
function config(c){
 const credentials=c.netMode==='ap'?{AP_SSID:c.ssid,AP_PASSWORD:c.wifi}:{SSID:c.ssid,PASSWORD:c.wifi};
 const obj={WIFI_MODE:c.netMode,...credentials,HOST:c.host,SHOW_IP:c.showIp,PIN:c.pin,LIMIT:c.limit,
  PW:c.pw,PH:c.ph,BPP:c.bpp,ROWS:!!c.rows,STARTS:c.starts,
  LAYOUT:Array.from({length:c.count/c.cols},(_,y)=>Array.from({length:c.cols},(_,x)=>y*c.cols+x)),
  TOKEN:c.token,ADMIN:c.admin,ACCESS:c.access,USERHASH:c.userhash};
 return Object.entries(obj).map(([k,v])=>k+' = '+(typeof v==='boolean'?(v?'True':'False'):JSON.stringify(v))).join('\n')+'\n';
}
async function generate(c){
 check(!!globalThis.crypto?.subtle&&'CompressionStream' in window,'Diese Datei lokal in einem aktuellen Chrome, Edge, Safari oder Firefox öffnen.');
 const update=mode==='update',fresh=mode==='new',files={};
 const writeMcp=!update&&changedMcp(c);
 if(fresh){c.token=randomKey();c.admin=randomKey()}
 if(!update&&c.access!=='pass'){c.userhash='';c.salt=''}
 else if(!update&&val('pw1')){c.salt=randomKey(16);c.userhash=await verifier(val('pw1'),c.salt)}
 if(writeMcp&&c.mcp&&(!c.mcpkey||on('rotate')))c.mcpkey=randomKey();
 verify(c);
 for(const [name,value] of Object.entries(activeAssets)){
  if(name==='Privat/web/studio.html'||(!withLibrary()&&name.startsWith('Pico/pixelled/')))continue;
  files[name]=decode(value);
 }
 if(!fresh){
  const ota={'LICENSE':decode(activeAssets['LICENSE-Pixelled.txt'])};
  for(const [name,value] of Object.entries(activeAssets)){
   if(name.startsWith('Pico/pixelled/'))ota[name.slice(5)]=decode(value);
  }
  files['Privat/Pixelled-'+selected.pixelled+'-Pico-W.zip']=new Uint8Array(await archive(ota).arrayBuffer());
 }
 const [w,h]=size(c),values={W:w,H:h,PIN:c.pin,LED:c.bpp===4?'RGBW':'RGB',SALT:c.salt,ACCESS:c.access};
 const html=dec.decode(decode(activeAssets['Privat/web/studio.html'])).replace(/@@([A-Z]+)@@/g,(_,k)=>{check(Object.hasOwn(values,k),'Fehlende Studio-Komponente');return values[k]});
 files['Privat/web/studio.html']=html;files['Pico/studio.gz']=await gzip(bytes(html));
 if(!update)files['Pico/plsettings.py']=config(c);
 if(fresh||(!update&&base.limit!==c.limit))files['Pico/pl.level']=JSON.stringify({brightness:Math.min(12,c.limit),limit:c.limit});
 const hash=c.mcpkey?await digest(c.mcpkey):'';
 if(writeMcp)files['Pico/pl.mcp']=JSON.stringify({enabled:c.mcp,tools:c.tools,digest:hash});
 files['Privat/device.json']=JSON.stringify(c,null,2);
 files['Privat/versions.json']=JSON.stringify({setup:bundled.setup,studio:selected.studio,build:selected.build,pixelled:selected.pixelled,libraryIncluded:withLibrary()},null,2);
 for(const name of ['display','admin'])files['Privat/'+name+'.key']=name==='admin'?c.admin:c.token;
 if(c.mcpkey){
  files['Privat/mcp-'+hash.slice(0,16)+'.key']=c.mcpkey;
  if(c.mcp)files['Privat/strata.json']=JSON.stringify({pixelled:{url:'http://'+(c.ip||'PICO-IP')+'/mcp',headers:{Authorization:'Bearer '+c.mcpkey}}},null,2);
 }
 const hot=c.netMode==='ap';
 if(hot)files['Privat/Hotspot.html']=hotspotCard(c);
 const ip=c.ip||'PICO-IP';
 files['LICENSE-Studio.txt']=@@STUDIO_LICENSE@@;
 files['START.txt']=[ 'Pixelled Studio '+selected.studio+buildLabel(selected)+'   |   '+label()+'   |   '+extent(c)+'   |   GP'+c.pin,
 '',
 'Dieses ZIP ist privat. Es enthält WLAN-Zugang und geheime Schlüssel im Klartext.',
 'Nur lokal aufbewahren. Nicht teilen, in Git übernehmen oder per E-Mail verschicken.',
 'Auch der Ordner Pico kann Geheimnisse enthalten. Nach dem Kopieren privat verwahren.',
 '',
 '1. Komplettes bisheriges Dateisystem des Pico und alten privaten Ordner sichern.',
 '   Für USB den Pico von direkt angeschlossenen externen 5 V trennen. Panels nicht aus USB versorgen.',
 '   Nur bei abgeschalteter Versorgung umstecken. Bestehende eigene Stromversorgung beachten.',
 '   https://datasheets.raspberrypi.com/picow/pico-w-datasheet.pdf (Powering Pico W)',
 '2. Raspberry Pi Pico W mit MicroPython 1.29.0 in Thonny verbinden. Programm stoppen.',
 withLibrary()?'   Pixelled '+selected.pixelled+' ist für den Basis-Slot enthalten.':'   Die bisherige Bibliothek bleibt aktiv. Studio '+selected.studio+buildLabel(selected)+' startet auch mit Pixelled 1.1.0.',
 '   Den INHALT von Pico mit allen Unterordnern ins Hauptverzeichnis hochladen.',
 '   Zuerst studio und ggf. pixelled samt Dateien, dann die übrigen Dateien, zuletzt main.py.',
 '   Keine anderen Dateien löschen. Bei bisheriger HTTPS-Version bleiben die alten TLS-Dateien ungenutzt.',
 update?'   plsettings.py, pl.level, pl.mcp und Autostart bleiben erhalten.':'   Die mitgelieferte plsettings.py ersetzt die bisherige Konfiguration.',
 '   Bei einem Wechsel der Geometrie zuvor gespeicherten Autostart im Expertenmodus löschen.',
 hot?'3. Pico neu starten und Privat/Hotspot.html auf dem Rechner öffnen. WLAN per QR-Code verbinden.':'3. Neu starten. IP im Router, in Thonny oder bei aktivierter Laufschrift am Panel ablesen.',
 hot?'   Bei „Kein Internet“ verbunden bleiben. Hotspot-Passwort und Studio-Anmeldung sind getrennt.':'   Bei ausgeschalteter Anzeige oder Python-Autostart kann die Laufschrift entfallen. PICO-IP durch die Adresse ersetzen.',
 '   Im Browser http://'+ip+'/ öffnen. HTTPS des früheren Teststands ist hier inaktiv.',
 '   Nur im vertrauten WLAN, ohne Portfreigaben. HTTP überträgt Daten und Zugriffstoken unverschlüsselt.',
 {key:'   Mit Privat/display.key anmelden.',pass:'   Mit dem gewählten Studio-Passwort anmelden. Für die Anzeige-API gilt auch display.key.',locked:'   Direkte Benutzeranmeldung ist deaktiviert.'}[c.access],
 '4. Expertenmodus am Computer mit Python 3.10+ im Ordner Privat starten.',
 '   macOS/Linux   python3 studio.py '+ip,
 '   Windows       py studio.py '+ip,
 '   http://127.0.0.1:8765/ öffnen. Mit Strg+C beenden. Nur vertrauenswürdigen Python-Code laden.',
 '   Im Expertenmodus ist voller Gerätezugriff einschließlich WLAN-Daten möglich.',
 fresh?'':'   Bei älterer aktiver Bibliothek unter Bibliothek die Datei Privat/Pixelled-'+selected.pixelled+'-Pico-W.zip testen.',
 fresh?'':'   Nach dem Neustart innerhalb von 120 Sekunden bestätigen, sonst wird der Test verworfen.',
 files['Privat/Diagnose.md']?'   Farbvergleich, Messung, MCP- und WLAN-Tests für 32 × 16 RGB siehe Privat/Diagnose.md.':'',
 '5. MCP mit Strata oder Bionic',
 hot?'   Den Rechner mit dem Hotspot verbinden und http://192.168.4.1/mcp als URL verwenden.':'   Die Adresse im MCP-Client muss mit der aktuellen Pico-IP übereinstimmen.',
 c.preserve?'   Vorhandene MCP-Freigaben bleiben auf dem Pico. Bisherige Privat/mcp-*.key nach Privat kopieren.':
 c.mcp?'   Privat/strata.json enthält einen geheimen Zugang. IP prüfen und den Eintrag lokal in Strata übernehmen.':'   Bei der Einrichtung war kein KI-Zugang aktiviert.',
 '   Bionic als Webadresse einrichten. Als Zugriffstoken nur den MCP-Schlüssel einfügen, ohne Bearer und ohne zusätzlichen Authorization-Header.',
 '   Nur das Status-Werkzeug zum ersten Test verwenden. Live-Einstellungen im Expertenmodus prüfen.',
 files['Privat/MCP.de.md']?'   Anleitung mit Beispielen und optionaler Ebenen-Demo in Privat/MCP.de.md oder Privat/MCP.md.':'',
 '   Nach Änderungen im lokalen Studio die aktuellen mcp-*.key separat sichern. device.json ist eine Momentaufnahme.',
 '6. Gerätetest ohne Änderungen im Ordner Privat mit python3 test_pico.py '+ip,
 '7. Für spätere Änderungen Privat/device.json im Offline-Assistenten laden.',
 '   Bei Problemen die vollständige Sicherung wiederherstellen, main.py zuletzt.',
 '   Die manuelle Helligkeitsgrenze ersetzt keine Strombegrenzung. RGBW sendet im LED-Modus Weiß = 0.',
 ''].join('\r\n');
 return archive(files);
}
function label(){return {new:'Neuinstallation',edit:'Einrichtung bearbeiten',update:'Update vorbereiten'}[mode]}
function review(c){
 const update=mode==='update';
 $('purpose').textContent=update?'main.py, studio/, studio.gz'+(withLibrary()?' und pixelled/':'')+' auf dem Pico ersetzen. Die Einstellungen bleiben erhalten.':'Das ZIP enthält die Pico-Dateien und einen privaten Ordner für deinen Rechner.';
 entries('review',[['Paket',label()],['Studio',selected.studio+buildLabel(selected)],['Pixelled',selected.pixelled+(withLibrary()?' · enthalten':' · WLAN-Test im Ordner Privat')],['Gerät',c.host],['Panel',extent(c)+' · GP'+c.pin+' · '+(c.bpp===4?'RGBW':'RGB')],
 ['Betriebsart',c.netMode==='ap'?'Pico-Hotspot':'Heimnetz'],['WLAN',c.ssid],...(c.netMode==='ap'?[['Studio',apURL]]:[]),['Helligkeitsgrenze',update||base&&c.limit===base.limit?'Bleibt erhalten':c.limit+' / 255'],
 ['Benutzer',({key:'Anzeigeschlüssel',pass:'Studio-Passwort',locked:'Gesperrt'})[c.access]],
 ['KI-Zugriff',update||!changedMcp(c)?'Bleibt auf dem Pico':c.mcp?c.tools.length+' Werkzeuge':'Aus'],
 ['Anzeigen- & Admin-Schlüssel',base?'Übernommen':'Neu erzeugen']]);
 $('sensitive').textContent='Das ZIP enthält WLAN-Passwort und Schlüssel im Klartext. Nicht teilen oder auf GitHub stellen. '+(mode==='new'?'Nur für eine frische Installation mit MicroPython.':'Vorher das Board sichern. Diese Version ersetzt HTTPS durch unverschlüsseltes HTTP. Nur im vertrauten Heimnetz verwenden. ')+(base&&extent(c)!==extent(base)?'Vor Größenwechsel den alten Autostart entfernen.':'');
}
function error(msg){$('error').hidden=!msg;$('error').textContent=msg}
const path=()=>mode==='update'?[0,4]:[0,1,2,3,4];
function go(i){
 step=i;error('');$('agree').checked=false;
 const nav=$('steps');nav.replaceChildren();
 path().forEach((id,j)=>{
  if(j)nav.append(element('em',''));
  const e=element('span','');e.className=i===id?'current':i>id?'done':'';
  if(i===id)e.setAttribute('aria-current','step');
  e.append(element('i',i>id?'✓':j+1),element('b',['Start','Panel','WLAN','Zugriff','Paket'][id]));nav.append(e);
 });
 for(let n=0;n<6;n++)$('s'+n).hidden=n!==i;
 $('back').hidden=i===0||i===5;
 $('next').textContent=i===4?'ZIP erstellen':i===5?'Neue Einrichtung':'Weiter →';
 if(i===4)review(current());
 if(i===5){
  $('otaHelp').hidden=mode==='new';
  $('otaHelp').textContent='Wenn noch eine ältere Bibliothek läuft, im neuen Expertenmodus unter „Bibliothek“ die Datei Privat/Pixelled-'+selected.pixelled+'-Pico-W.zip testen. Innerhalb von 120 Sekunden bestätigen.';
  $('apHelp').hidden=$('hotspot').hidden;$('stationHelp').hidden=!$('hotspot').hidden;
  $('apKey').value=$('wifi').value=$('pw1').value=$('pw2').value='';base=null;$('importFile').value=''}
 refresh();window.scrollTo(0,0);
 if(i) $('s'+i).querySelector('h1').focus({preventScroll:true});
}
function choose(next){
 mode=next;reading++;base=null;error('');$('importFile').value='';$('importState').textContent='';
 $('importBox').hidden=mode==='new';$('includeLibrary').checked=false;
 for(const item of all('[data-mode]'))item.setAttribute('aria-pressed',String(item.dataset.mode===mode));
 load(defaults);go(0);
}
for(const item of all('[data-mode]'))item.onclick=()=>{if(mode!==item.dataset.mode)choose(item.dataset.mode)};
$('back').onclick=()=>go(path()[path().indexOf(step)-1]);
$('next').onclick=async()=>{
 if(busy)return;
 try{
  error('');
  if(step===5){URL.revokeObjectURL(url);$('again').removeAttribute('href');choose('new');return}
  if(!step&&!withLibrary())check(selected.pixelled===bundled.pixelled,'Für diese Kombination die passende Bibliothek mitliefern oder die Offline-Version wählen.');
  if(!step)check(mode==='new'||base,'Zuerst die bisherige Einrichtung laden.');
  const c=current();
  if(step===1)hardware(c);
  if(step===2){
   network(c);
   if(c.netMode==='ap')check(c.wifi!==val('wifi'),'Für den Hotspot ein eigenes Passwort wählen.');
  }
  if(step===3)access(c);
  if(step<4)return go(path()[path().indexOf(step)+1]);
  hardware(c);network(c);access(c);check(on('agree'),'Bitte den Hinweis zum privaten Paket bestätigen.');
  busy=true;$('next').disabled=$('back').disabled=true;$('next').textContent='Erstelle ZIP …';
  const blob=await generate(c);
  url=URL.createObjectURL(blob);
  const kind={new:'Install',edit:'Config',update:'Update'}[mode];
  const a=$('again');a.href=url;a.download='Pixelled-Studio-'+kind+'-'+selected.studio+buildLabel(selected,'-')+'.zip';
  $('fileName').textContent=a.download+' · '+Math.ceil(blob.size/1024)+' KiB';
  go(5);a.click();
 }catch(e){error(e.message||'Paket konnte nicht erstellt werden.');if(step===4)$('next').textContent='ZIP erstellen'}
 finally{busy=false;$('next').disabled=$('back').disabled=false}
};
$('count').addEventListener('input',()=>layout(num('cols'),all('#starts select').map(x=>x.value)));
document.querySelector('.flow').addEventListener('input',e=>{error('');if(!['importFile','wifi','apKey','pw1','pw2','agree'].includes(e.target.id))refresh()});
$('view').onclick=()=>{wires=!wires;refresh()};
$('theme').onclick=()=>{const r=document.documentElement;r.dataset.theme=r.dataset.theme==='dark'?'light':'dark'};
for(const el of all('[data-eye]'))el.onclick=()=>{
 const f=$(el.dataset.eye);f.type=f.type==='password'?'text':'password';el.textContent=f.type==='password'?'Zeigen':'Verbergen';
};
choose('new');
