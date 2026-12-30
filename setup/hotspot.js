// All Wi-Fi details stay on the setup computer. Never insert secrets into studio.gz.
const apIP='192.168.4.1';
const apURL='http://'+apIP+'/';
function newPassword(){
 const alphabet='ABCDEFGHJKLMNPQRSTUVWXYZ23456789';
 const data=crypto.getRandomValues(new Uint8Array(16));
 $('apKey').value=Array.from(data,n=>alphabet[n&31]).join('');
 $('apKey').type='password';
 $('showAP').textContent='Zeigen';
 $('newAP').textContent='Neu erzeugen';
}
function selectNet(hot){
 $('station').hidden=hot;
 $('hotspot').hidden=!hot;
 $('useAP').setAttribute('aria-pressed',String(hot));
 $('useSTA').setAttribute('aria-pressed',String(!hot));
 $('networkIntro').textContent=hot?'Der Pico erstellt ein eigenes WLAN. Handy oder Laptop verbinden sich direkt mit dem Panel.':'Der Pico W verbindet sich mit deinem bestehenden 2,4-GHz-WLAN und erhält die IP-Adresse vom Router.';
 $('trust').textContent=hot?'Nur vertrauten Personen das Hotspot-Passwort geben. Das Studio läuft über unverschlüsseltes HTTP.':'HTTP ist unverschlüsselt. Verwende ein eigenes Studio-Passwort und nur dein vertrauenswürdiges Heimnetz. Keine Portfreigabe einrichten.';
 $('wifi').type=$('apKey').type='password';
 document.querySelector('[data-eye="wifi"]').textContent=$('showAP').textContent='Zeigen';
 if(hot&&!$('apKey').value)newPassword();
 error('');
}
function loadNet(c){
 const hot=c.netMode==='ap';
 $('ssid').value=hot?'':c.ssid;$('wifi').value=hot?'':c.wifi;$('ip').value=hot?'':c.ip;
 $('apName').value=hot?c.ssid:'Pixelled-'+randomKey(2).toUpperCase();
 $('apKey').value=hot?c.wifi:'';
 selectNet(hot);
}
function getNet(c){
 const hot=!$('hotspot').hidden;
 c.netMode=hot?'ap':'station';
 c.format=hot?2:1;
 c.ssid=val(hot?'apName':'ssid');
 c.wifi=val(hot?'apKey':'wifi');
 c.ip=hot?apIP:val('ip');
}
$('useAP').onclick=()=>selectNet(true);
$('useSTA').onclick=()=>selectNet(false);
$('newAP').onclick=()=>{newPassword();error('');$('apKey').focus()};
function qrSvg(value,title){
 const qr=makeQR(0,'M');
 makeQR.stringToBytes=s=>Array.from(bytes(s));
 qr.addData(value,'Byte');qr.make();
 const n=qr.getModuleCount();
 let path='';
 for(let y=0;y<n;y++)for(let x=0;x<n;x++)if(qr.isDark(y,x))path+='M'+(x+4)+' '+(y+4)+'h1v1h-1z';
 return '<svg role="img" aria-label="'+title+'" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 '+(n+8)+' '+(n+8)+'" shape-rendering="crispEdges"><rect width="100%" height="100%" fill="#fff"/><path d="'+path+'" fill="#000"/></svg>';
}
function hotspotCard(c){
 const escape=s=>s.replace(/[\\;,":]/g,'\\$&');
 const wifiQR=qrSvg('WIFI:T:WPA;S:'+escape(c.ssid)+';P:'+escape(c.wifi)+';;','WLAN verbinden');
 const urlQR=qrSvg(apURL,'Studio öffnen');
 const safe=s=>{const el=document.createElement('span');el.textContent=s;return el.innerHTML};
 return '<!doctype html><html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'+
 '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; base-uri \'none\'"><title>Pixelled · Hotspot</title>'+
 '<style>*{box-sizing:border-box}body{margin:0 auto;padding:32px 18px;font:16px/1.5 system-ui;color:#192034;max-width:780px;background:#f4f6fb}h1{font-size:26px;margin:0}h1 b{color:#c54711}h2{font-size:19px;margin:0}main{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,285px),1fr));gap:18px}section{border:1px solid #d5dbe5;background:#fff;padding:22px;border-radius:18px;text-align:center}svg{display:block;width:min(100%,255px);margin:14px auto}code{display:block;font:600 16px monospace;white-space:pre-wrap;overflow-wrap:anywhere;margin:4px 0 8px}a{color:#a9350a}small{color:#566177}@media print{body{background:white}main{grid-template-columns:1fr 1fr}section{break-inside:avoid}}</style></head>'+
 '<body><h1><b>Pixelled</b> Studio · Hotspot</h1><p>Diese Karte enthält das WLAN-Passwort. Bitte privat aufbewahren.</p><main>'+
 '<section><h2>1 · WLAN verbinden</h2>'+wifiQR+'WLAN-Name<code>'+safe(c.ssid)+'</code>Hotspot-Passwort<code>'+safe(c.wifi)+'</code></section>'+
 '<section><h2>2 · Studio öffnen</h2>'+urlQR+'<a href="'+apURL+'">'+apURL+'</a><p>'+
 ({pass:'Mit deinem separaten Studio-Passwort anmelden.',key:'Mit dem Schlüssel aus Privat/display.key anmelden.',locked:'Benutzerzugang gesperrt. Starte im Ordner Privat das lokale Studio mit <code>python3 studio.py '+apIP+'</code>'})[c.access]+
 '</p></section></main><p>Das Panel stellt kein Internet bereit. Bei einer Rückfrage „Verbunden bleiben“ wählen. Falls das Scannen nicht klappt, die Daten von Hand eingeben.</p></body></html>';
}
