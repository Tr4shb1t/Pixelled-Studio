// Embedded worker. Only the derived token ever leaves the browser.
function passwordTask(){
 const window=self;
 @@PASSWORD_JS@@
 const hex=b=>Array.from(new Uint8Array(b),n=>n.toString(16).padStart(2,'0')).join('');
 self.onmessage=async({data:{value,salt}})=>{
  try{
   const utf=new TextEncoder(),password=utf.encode(value),saltBytes=utf.encode(salt);
   if(password.length>448||saltBytes.length!==32)throw Error('Eingabe ungültig');
   if(self.crypto?.subtle){
    const k=await crypto.subtle.importKey('raw',password,'PBKDF2',false,['deriveBits']);
    const bits=await crypto.subtle.deriveBits({name:'PBKDF2',salt:saltBytes,iterations:600000,hash:'SHA-256'},k,256);
    return self.postMessage({token:hex(bits),engine:'Web Crypto'});
   }
   let lib;
   try{
    const code=Uint8Array.from(atob('@@WASM@@'),c=>c.charCodeAt(0));
    const imports={wasi_snapshot_preview1:{random_get:(p,n)=>{
     crypto.getRandomValues(new Uint8Array(lib.memory.buffer,p,n));return 0;
    }}};
    lib=(await WebAssembly.instantiate(code,imports)).instance.exports;
    lib._initialize();
   }catch(_){
    return self.postMessage({token:await self.deriveDisplay(value,salt),engine:'JS'});
   }
   const ptr=lib.buffer(),buf=new Uint8Array(lib.memory.buffer,ptr,512);
   buf.set(password);buf.set(saltBytes,448);
   if(lib.derive(password.length)!==0)throw Error('Berechnung fehlgeschlagen');
   const result=new Uint8Array(lib.memory.buffer,ptr+480,32);
   self.postMessage({token:hex(result),engine:'WASM'});result.fill(0);
  }catch(_){self.postMessage({error:true})}
 }
}
function calculateLogin(value){
 return new Promise((resolve,reject)=>{
  const src=URL.createObjectURL(new Blob(['('+passwordTask.toString()+')()'],{type:'text/javascript'}));
  let worker,timer;
  function finish(data){
   clearTimeout(timer);worker?.terminate();URL.revokeObjectURL(src);
   if(/^[a-f0-9]{64}$/.test(data?.token))resolve(data);
   else reject(Error('Anmeldung fehlgeschlagen. Web Worker im Browser zulassen.'));
  }
  try{
   worker=new Worker(src);worker.onmessage=e=>finish(e.data);worker.onerror=()=>finish();
   timer=setTimeout(()=>finish(),60000);worker.postMessage({value,salt});
  }catch(_){finish()}
 })
}
const sessionKey='pixelled.session.'+salt;
function clearSession(){try{localStorage.removeItem(sessionKey)}catch(_){}}
function resumeSession(){
 if(admin||demo||access!=='pass')return;
 try{
  const saved=JSON.parse(localStorage.getItem(sessionKey));
  if(!saved||saved.expires<Date.now()||!/^[a-f0-9]{64}$/.test(saved.token))return clearSession();
  token=saved.token;
  request('/api/status',undefined,'Sitzung wiederhergestellt.');
 }catch(_){clearSession()}
}
async function rememberUser(){
 const timeout=new AbortController(),timer=setTimeout(()=>timeout.abort(),5000);
 let data,r;
 try{
  r=await fetch('/api/session',{method:'POST',headers:{Authorization:'Bearer '+token},cache:'no-store',redirect:'error',signal:timeout.signal});
  data=await r.json()
 }finally{clearTimeout(timer)}
 if(!r.ok||!/^[0-9a-f]{64}$/.test(data.session))throw Error();
 localStorage.setItem(sessionKey,JSON.stringify({token:data.session,expires:Date.now()+43200000}));
 token=data.session
}
async function signOut(){
 const current=token;token='';clearSession();busy=true;
 try{
  await finishSample();
  const ctrl=new AbortController(),timer=setTimeout(()=>ctrl.abort(),2400);
  await fetch('/api/logout',{method:'POST',headers:{Authorization:'Bearer '+current},signal:ctrl.signal,redirect:'error'});
  clearTimeout(timer)
 }catch(_){}finally{location.reload()}
}
function radioStatus(s){
 const info=s.wifi||{},signal=$('radioBars'),n=info.rssi;
 const station=info.mode==='station'&&Number.isFinite(n);
 signal.hidden=!station;
 if(station)signal.dataset.level=n>=-55?4:n>=-67?3:n>=-78?2:1;
 $('radioText').textContent=info.mode==='ap'?'Hotspot'+(Number.isInteger(info.clients)?' · '+info.clients+' verbunden':''):station?'WLAN · '+n+' dBm':'';
 $('restart').hidden=!admin||demo||typeof s.can_restart!=='boolean';
 $('restart').disabled=!admin||demo||!s.can_restart||!!s.trial||!!s.maintenance||waiting;
 $('restart').title=$('restart').disabled?'USB-Wartung oder Bibliotheksupdate zuerst beenden.':'Pico mit dem gespeicherten Startbild neu starten';
 $('maintenance').hidden=!admin;
 $('maintenance').dataset.armed=s.maintenance?'yes':'no';
 $('maintenance').textContent=s.maintenance?'USB-Wartung absagen':'USB-Wartung';
 $('maintenance').disabled=!admin||!!s.trial||waiting;
}
$('restart').onclick=()=>{
 if(!admin||demo||!connected||busy||waiting||$('restart').disabled||$('restart').hidden)return;
 if(queuedLevel!==null)return message('Helligkeit wird noch übertragen. Bitte kurz warten.',true);
 if(confirm('Pico neu starten? Die aktuelle Anzeige endet und die Diagnose wird gelöscht. Das gespeicherte Startbild und die Einstellungen bleiben erhalten.'))request('/admin/restart','','Neustart')
};
$('maintenance').onclick=async()=>{
 if(!admin||!connected||busy||waiting)return;
 const cancel=$('maintenance').dataset.armed==='yes';
 if(!cancel&&!confirm('Studio beim nächsten Start einmal pausieren? Für die Wartung den Pico dann per USB starten. Ein weiterer Neustart startet das Studio wieder.'))return;
 busy=true;
 try{
  await finishSample();
  const [r,data]=await fetchJSON('/admin/maintenance',{method:'POST',headers:{'X-Studio':'1'},body:cancel?'cancel':''},30000);
  if(!r.ok)throw Error(data.error||'Wartungsmodus fehlgeschlagen.');
  radioStatus(data);
  message(cancel?'USB-Wartung abgesagt.':'Nächster Start ohne Studio. Für Thonny den Pico über USB starten. Ein weiterer Neustart beendet die Wartung.');
 }catch(e){message(e.message,true)}
 finally{busy=false}
};
$('login').oncancel=e=>{if(busy)e.preventDefault()};
$('loginForm').onsubmit=async e=>{
 e.preventDefault();if(busy)return;
 const value=$('token').value,keep=access==='pass'&&$('remember').checked;
 $('token').value='';
 const start=performance.now();
 const show=text=>{$('loginProgress').textContent=text;$('loginProgress').hidden=!text};
 for(const id of ['loginGo','token','close','remember'])$(id).disabled=true;
 try{
  busy=true;
  show(access==='pass'?'Passwort wird verarbeitet …':'Verbindung wird geprüft …');
  const result=access==='pass'?await calculateLogin(value):{token:value.trim(),engine:'Schlüssel'};
  const computed=performance.now();
  token=result.token;
  if(!token)throw Error('Zugangsdaten fehlen.');
  show('Pico antwortet …');
  busy=false;
  await request('/api/status');
  const end=performance.now();
  if(!connected){token='';throw Error($('msg').textContent||'Anmeldung fehlgeschlagen.')}
  busy=true;
  if(keep){
   try{await rememberUser()}catch(_){message('Verbunden. Sitzung konnte nicht gespeichert werden.',true)}
  }
  $('loginTimes').textContent='Anmeldung ('+result.engine+') '+Math.round(computed-start)+' ms · Status '+Math.round(end-computed)+' ms';
  $('login').close();
 }catch(err){
  token='';$('loginHelp').textContent=err.message;message(err.message,true);
 }finally{
  busy=false;show('');
  for(const id of ['loginGo','token','close','remember'])$(id).disabled=false;
  if($('login').open)$('token').focus()
 }
};
