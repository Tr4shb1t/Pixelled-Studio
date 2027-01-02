'use strict';
const $=id=>document.getElementById(id),all=s=>[...document.querySelectorAll(s)],val=id=>$(id).value,num=id=>Number(val(id)),on=id=>$(id).checked;
const corners={TL:'Oben links',TR:'Oben rechts',BL:'Unten links',BR:'Unten rechts'};
const tools={panel_status:'Status lesen',panel_text:'Text senden',panel_art:'Pixelbild senden',panel_brightness:'Helligkeit',panel_off:'Panel ausschalten',panel_animation:'Animation senden',panel_effect:'Effekte',panel_stop:'Animation stoppen',panel_speed:'Tempo ändern',"panel_info": "Panel-Infos", "panel_snapshot": "Bild auslesen", "panel_canvas": "Bereich ändern", "panel_draw": "Formen zeichnen", "panel_gradient": "Farbverlauf", "panel_shift": "Bild verschieben", "panel_program": "LED-Programm", "panel_layers": "Ebenen verwalten", "panel_ticker": "Lauftext im Bereich", "panel_sprite": "Figur bewegen", "panel_clock": "Uhr anzeigen", "panel_weather": "Wetter anzeigen", "panel_progress": "Fortschrittsbalken", "panel_store": "Motive verwalten", "panel_upload": "Animation hochladen", "panel_play": "Motiv abspielen", "panel_playlist": "Wiedergabeliste", "panel_transition": "Überblenden", "panel_schedule": "Tagesplan", "panel_diagnostics": "Diagnose lesen"};
const pins=Array.from({length:23},(_,n)=>n).concat(26,27,28);
const defaults={format:1,netMode:'station',pin:0,pw:32,ph:8,count:2,cols:1,bpp:3,rows:0,starts:['BR','TL'],limit:64,showIp:true,host:'pixelled',ssid:'',wifi:'',ip:'',access:'pass',salt:'',userhash:'',mcp:false,tools:['panel_status'],mcpkey:'',preserve:false};
let step=0,mode='new',base=null,wires=false,url='',busy=false,reading=0;
function element(tag,text){const e=document.createElement(tag);e.textContent=text;return e}
function entries(id,items){$(id).replaceChildren(...items.flatMap(([k,v])=>[element('dt',k),element('dd',v)]))}
function options(e,list,v){e.replaceChildren(...list.map(([k,t])=>new Option(t,k)));e.value=String(v)}
options($('pin'),pins.map(p=>[p,'GP'+p]),0);
options($('count'),Array.from({length:8},(_,i)=>[i+1,i+1]),2);
for(const [id,title] of Object.entries(tools)){
 const label=element('label',''),input=document.createElement('input');input.type='checkbox';input.id=id;
 label.className='check';label.append(input,' '+title);$('tools').append(label);
}
function layout(cols,starts){
 const n=num('count'),div=[];
 for(let i=1;i<=n;i++)if(!(n%i))div.push([i,i+' × '+n/i+' (Sp. × Z.)']);
 options($('cols'),div,n%cols?1:cols);
 $('starts').replaceChildren();
 for(let i=0;i<n;i++){
  const label=element('label','Panel '+(i+1)),e=document.createElement('select');
  options(e,Object.entries(corners),starts[i]||'TL');label.append(e);$('starts').append(label);
 }
}
const numbers=['pin','pw','ph','count','cols','bpp','rows','limit'],strings=['host','access'];
function load(c){
 loadNet(c);
 for(const id of [...numbers,...strings])$(id).value=c[id];
 layout(c.cols,c.starts);
 for(const id of ['showIp','mcp'])$(id).checked=c[id];
 for(const id of Object.keys(tools))$(id).checked=c.tools.includes(id);
 $('rotate').checked=false;$('pw1').value=$('pw2').value='';
 for(const e of all('[data-eye]')){$(e.dataset.eye).type='password';e.textContent='Zeigen'}
 refresh();
}
function current(){
 const c={...(base||defaults)};
 getNet(c);
 for(const id of numbers)c[id]=num(id);
 for(const id of strings)c[id]=val(id);
 c.starts=all('#starts select').map(x=>x.value);
 c.tools=Object.keys(tools).filter(id=>on(id)&&!$(id).disabled);
 c.mcp=on('mcp');c.showIp=on('showIp');
 if(c.mcp)c.preserve=false;
 return c;
}
const size=c=>[c.pw*c.cols,c.ph*c.count/c.cols];
const extent=c=>size(c).join(' × ');
const key=s=>typeof s==='string'&&/^[a-f0-9]{64}$/.test(s);
function check(ok,msg='Die Datei enthält keine gültige Pixelled-Einrichtung.'){if(!ok)throw Error(msg)}
function hardware(c){
 const [w,h]=size(c);
 check(numbers.every(k=>Number.isInteger(c[k]))&&pins.includes(c.pin)&&[3,4].includes(c.bpp)&&[0,1].includes(c.rows)&&c.limit>=1&&c.limit<=255&&c.count>=1&&c.count<=8&&c.cols>0&&c.count%c.cols===0&&Array.isArray(c.starts)&&c.starts.length===c.count&&c.starts.every(k=>typeof k==='string'&&Object.hasOwn(corners,k)),'Bitte Panelwerte und Startpunkte prüfen.');
 check(w>=8&&w<=64&&h>=8&&h<=64&&w*h<=512,'Diese Version unterstützt 8 bis 64 Pixel je Gesamtachse und höchstens 512 LEDs.');
}
function network(c){
 check(/^[A-Za-z0-9](?:[A-Za-z0-9-]{0,30}[A-Za-z0-9])?$/.test(c.host),'Gerätename mit 1–32 Buchstaben (A–Z), Ziffern oder Bindestrichen im Inneren wählen.');
 check(c.ssid.trim()&&bytes(c.ssid).length<=32,'WLAN-Name mit maximal 32 Byte erforderlich.');
 check(!/[\x00-\x1f\x7f]/.test(c.wifi+c.ssid),'Steuerzeichen in WLAN-Daten werden nicht unterstützt.');
 if(c.netMode==='ap'){
  check(c.format===2&&c.ip===apIP,'Ungültige Hotspot-Konfiguration.');
  check(c.ssid===c.ssid.trim(),'Am Anfang und Ende des Hotspot-Namens keine Leerzeichen verwenden.');
  check(/^[\x20-\x7e]{8,63}$/.test(c.wifi)&&c.wifi===c.wifi.trim(),'8–63 druckbare ASCII-Zeichen verwenden, ohne Leerzeichen am Rand.');
  check(!base||base.netMode!=='station'||base.wifi!==c.wifi,'Für den Hotspot ein eigenes Passwort wählen.');
  return;
 }
 check(c.netMode==='station'&&c.format===1,'Unbekannte WLAN-Betriebsart.');
 check((bytes(c.wifi).length>=8&&bytes(c.wifi).length<=63)||key(c.wifi.toLowerCase()),'WLAN-Passwort mit 8–63 Byte oder 64 Hex-Zeichen erforderlich.');
 check(!c.ip||(/^\d{1,3}(\.\d{1,3}){3}$/.test(c.ip)&&c.ip.split('.').every(x=>Number(x)<=255&&String(Number(x))===x)),'Eine gültige IPv4-Adresse eintragen oder das Feld frei lassen.');
}
function access(c){
 if(c.access==='pass'&&(!c.userhash||val('pw1')||val('pw2'))){
  check(Array.from(val('pw1').trim()).length>=8&&val('pw1')!==c.wifi,'Ein eigenes Studio-Passwort mit mindestens 8 Zeichen wählen.');
  check(val('pw1')===val('pw2'),'Die beiden Studio-Passwörter stimmen nicht überein.');
 }
 check(!c.mcp||c.tools.length,'Mindestens ein Werkzeug für die KI auswählen.');
}
function legacy(text){
 const f={};
 for(const line of text.split(/\r?\n/)){
  if(!line.trim()||line.trim().startsWith('#'))continue;
  const m=/^\s*(SSID|PASSWORD|ADMIN|TOKEN|PIN|LIMIT)\s*=\s*(.+?)\s*$/.exec(line);
  check(m,'Diese plsettings.py hat ein anderes Format. Bei neuen Paketen bitte Privat/device.json verwenden.');
  const s=m[2];
  if(/^\d+$/.test(s))f[m[1]]=Number(s);
  else{
   check(/^'(?:[^'\\]|\\['"\\])*'$|^"(?:[^"\\]|\\['"\\])*"$/.test(s));
   f[m[1]]=s.slice(1,-1).replace(/\\(['"\\])/g,'$1');
  }
 }
 return {...defaults,ssid:f.SSID,wifi:f.PASSWORD,token:f.TOKEN,admin:f.ADMIN,pin:f.PIN,limit:f.LIMIT,access:'key',preserve:true};
}
function verify(raw){
 if(raw?.format===1&&!Object.hasOwn(raw,'netMode'))raw.netMode='station';
 check(raw&&[1,2].includes(raw.format)&&key(raw.token)&&key(raw.admin)&&raw.token!==raw.admin);
 const c={token:raw.token,admin:raw.admin};
 for(const k of Object.keys(defaults)){
  check(Object.hasOwn(raw,k)&&typeof raw[k]===typeof defaults[k]);c[k]=raw[k];
 }
 hardware(c);network(c);
 check(['pass','key','locked'].includes(c.access));
 check(c.access==='pass'?(key(c.userhash)&&/^[a-f0-9]{32}$/.test(c.salt)):(!c.salt&&!c.userhash));
 check(Array.isArray(c.tools)&&c.tools.length<=Object.keys(tools).length&&new Set(c.tools).size===c.tools.length&&c.tools.every(t=>typeof t==='string'&&Object.hasOwn(tools,t)));
 check(!c.mcp||(c.tools.length&&!c.preserve&&key(c.mcpkey)));
 check(!c.mcpkey||(key(c.mcpkey)&&![c.token,c.admin].includes(c.mcpkey)));
 return c;
}
$('importFile').onchange=async()=>{
 const ticket=++reading,f=$('importFile').files[0];
 base=null;load(defaults);$('importState').textContent='';error('');
 if(!f)return;
 try{
  check(f.size<2000000,'Die Datei ist größer als 2 MB. Bitte Privat/device.json wählen.');
  const b=await f.arrayBuffer();if(ticket!==reading)return;
  check(/\.zip$/i.test(f.name)||b.byteLength<=16384,'Bitte eine kleine Konfigurationsdatei oder das Original-ZIP wählen.');
  const raw=/\.zip$/i.test(f.name)?readZip(b):/\.py$/i.test(f.name)?legacy(dec.decode(b)):JSON.parse(dec.decode(b));
  base=verify(raw);load(base);
  $('importState').textContent='Geladen · '+base.host+' · '+extent(base)+(base.preserve?' · bisherige KI-Freigaben bleiben auf dem Pico':'');
 }catch(e){if(ticket!==reading)return;error(e instanceof SyntaxError?'JSON-Datei nicht lesbar.':e.message)}
};
$('allTools').onclick=()=>{
 for(const id of Object.keys(tools))if(!$(id).disabled)$(id).checked=true;
 error('');refresh();
};
function refresh(){
 $('toolCount').textContent=Object.keys(tools).filter(id=>!$(id).disabled&&on(id)).length+' von '+Object.keys(tools).filter(id=>!$(id).disabled).length+' aktiv';
 const c=current(),legacy=c.preserve||base?.preserve;
 $('lv').textContent=c.limit+' / 255';
 $('passbox').hidden=c.access!=='pass';$('keep').textContent=base?.userhash?'· leer lassen zum Beibehalten':'';
 $('accessNote').textContent={key:'Anmeldung mit Privat/display.key.',pass:'Das Studio-Passwort wird nicht im Paket gespeichert. Für die API gilt zusätzlich der Anzeigeschlüssel.',locked:'Die direkte Benutzeranmeldung und die Anzeige-API bleiben gesperrt.'}[c.access];
 $('mcpbox').hidden=!c.mcp;$('rotateBox').hidden=!base?.mcpkey;
 $('mcpkeep').hidden=!legacy||c.mcp;
 $('mcpnote').textContent=legacy?'Achtung! Aktivieren ersetzt den bisherigen KI-Schlüssel und die Freigaben.':'Alle Werkzeuge erlauben zusammen auch das Auslesen der Anzeige sowie das Schreiben und Löschen von Motiven im Flash-Speicher.';
 $('geom').hidden=true;
 try{hardware(c)}catch(e){$('geom').hidden=false;$('geom').textContent=e.message}
 draw(c,!$('geom').hidden);
}
function draw(c,bad){
 const canvas=$('preview'),ctx=canvas.getContext('2d'),[w,h]=bad?[32,16]:size(c);
 $('dimensions').textContent=bad?'Größe prüfen':extent(c)+' px';
 $('prevInfo').textContent=bad?'Vorschau pausiert':c.count+' × '+c.pw+' × '+c.ph+' · '+(c.bpp===4?'RGBW':'RGB');
 $('view').textContent=wires?'Pixelbild':'Verdrahtung';$('legend').hidden=!wires;
 entries('stats',[['Controller','Raspberry Pi Pico W'],['Datenpin','GP'+c.pin],['LEDs',bad?'–':String(w*h)],['Startpunkte',bad?'–':c.starts.join(' · ')]]);
 const d=32;canvas.width=w*d;canvas.height=h*d;
 if(bad)return;
 const dot=(x,y,r,color)=>{ctx.beginPath();ctx.arc((x+.5)*d,(y+.5)*d,r*d,0,Math.PI*2);ctx.fillStyle=color;ctx.fill()};
 if(wires){
  for(let n=0;n<c.count;n++){
   const a=n%c.cols*c.pw,b=Math.floor(n/c.cols)*c.ph,p=c.starts[n],path=[];
   for(let j=0;j<c.pw*c.ph;j++){
    const len=c.rows?c.pw:c.ph,i=Math.floor(j/len),v=i%2?len-1-j%len:j%len;
    let x=c.rows?v:i,y=c.rows?i:v;
    if(p[1]==='R')x=c.pw-1-x;if(p[0]==='B')y=c.ph-1-y;
    path.push([x+a,y+b]);
   }
   ctx.beginPath();for(const [x,y] of path)ctx.lineTo((x+.5)*d,(y+.5)*d);
   ctx.strokeStyle=n%2?'#2a766f':'#845338';ctx.lineWidth=4;ctx.stroke();
   path.forEach(([x,y],j)=>dot(x,y,j===0?.45:.22,j===0?'#fff':n%2?'#49cdb9':'#ff854a'));
   if(path.length>1)dot(...path[1],.32,'#ffec82');
  }
  return;
 }
 const sky=['#282174','#322686','#4932a7','#6736b2','#9849b3','#e45f9c','#ff7163','#ff954d','#ffbf56','#ffa746','#df4763','#963875','#612d87','#38256a','#211d56','#1b1948'];
 for(let y=0;y<h;y++)for(let x=0;x<w;x++){
  const u=(x+.5)/w*32,v=(y+.5)/h*16;
  let col=sky[Math.floor(v)];
  if((x*41+y*19)%53===2&&v<5)col='#fbdcff';
  if(Math.hypot(u-19,v-8)<4&&v<10)col=v<6?'#fff8ab':v<8?'#ffeb79':'#ffd45b';
  if(v>=10&&Math.abs(u-19)<(16-v)*.65&&((x+y*5)%4!==2))col=v<12?'#ffc654':'#ff7970';
  if(v>Math.min(5+Math.abs(u-4)*.64,6+Math.abs(u-29)*.65,8+Math.abs(u-11)*.65)&&v<10.5)col='#422075';
  if(v>Math.min(7+Math.abs(u-1)*.52,8+Math.abs(u-31)*.46,10+Math.abs(u-8)*.6)&&v<12)col='#211c52';
  if(v>12+u*.31||v>11.8+(32-u)*.41)col='#141635';
  ctx.shadowBlur=10;ctx.shadowColor=col;dot(x,y,.385,col);
 }
 ctx.shadowBlur=0;
}

