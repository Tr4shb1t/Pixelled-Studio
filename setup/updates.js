// Only public, immutable release data is fetched. No input fields enter the request.
const bundled=@@VERSIONS@@;
const endpoint='https://api.github.com/repos/Tr4shb1t/Pixelled-Studio/contents/updates/';
let activeAssets=assets, selected=bundled, choices=[];
const withLibrary=()=>mode==='new'||on('includeLibrary');
const buildLabel=(v,sep=' ')=>/^RC[1-9]\d*$/.test(v.build)?sep+v.build:'';
const versionName=v=>'Studio '+v.studio+buildLabel(v)+' · Pixelled '+v.pixelled;
const validVersion=v=>typeof v==='string'&&/^(0|[1-9]\d{0,4})(\.(0|[1-9]\d{0,4})){2}$/.test(v);
function compare(a,b){
 const x=a.split('.'),y=b.split('.');
 return x[0]-y[0]||x[1]-y[1]||x[2]-y[2];
}
function selectPackage(v,files){
 selected=v;activeAssets=files;
 for(const id of Object.keys(tools).slice(9)){
  $(id).disabled=!files[id==='panel_diagnostics'?'Pico/studio/pldiag.mpy':'Pico/studio/plspec.mpy'];
  $(id).parentElement.hidden=$(id).disabled;
 }
 $('selection').textContent=versionName(v);
 $('origin').textContent=v===bundled?'Enthalten':'Von GitHub';
 $('resetVersions').hidden=v===bundled;
 $('setupVersion').textContent='Einrichtung '+bundled.setup+buildLabel(bundled);
 $('packageVersion').textContent=versionName(v)+' · MicroPython '+v.micropython;
}
function versionStatus(text,warn=false){
 $('vState').classList.toggle('warn',warn);$('vState').textContent=text;
}
async function downloadFile(id){
 const ctrl=new AbortController(),timer=setTimeout(()=>ctrl.abort(),14000);
 try{
  const res=await fetch(endpoint+id+'.json?ref=main',{credentials:'omit',cache:'no-store',redirect:'error',
   headers:{Accept:'application/vnd.github.raw+json'},referrerPolicy:'no-referrer',signal:ctrl.signal});
  if(!res.ok)throw Error('GitHub antwortet mit HTTP '+res.status+'.');
  const limit=id==='stable'?65536:900000;
  const reader=res.body.getReader(),out=new Uint8Array(limit);
  let length=0;
  while(true){
   const {value,done}=await reader.read();if(done)break;
   if(length+value.length>limit){ctrl.abort();throw Error('Das Paket ist zu groß.')}
   out.set(value,length);length+=value.length;
  }
  const raw=out.subarray(0,length);
  if(id!=='stable'&&hex(await crypto.subtle.digest('SHA-256',raw))!==id)throw Error('Die Prüfsumme stimmt nicht.');
  return JSON.parse(dec.decode(raw))
 }finally{clearTimeout(timer)}
}
function packageCheck(ok){if(!ok)throw Error('Unbekanntes Paketformat. Bitte den aktuellen Assistenten verwenden.')}
function catalogue(data){
 packageCheck(data?.schema===1&&validVersion(data.setup)&&Array.isArray(data.releases)&&data.releases.length<=128);
 for(const v of data.releases){
  packageCheck(v&&[v.studio,v.pixelled,v.minimumSetup,v.micropython].every(validVersion)&&
   [v.studioHash,v.pixelledHash].every(x=>typeof x==='string'&&/^[0-9a-f]{64}$/.test(x)));
 }
 return data.releases.filter(v=>v.board===bundled.board&&v.micropython===bundled.micropython&&compare(v.minimumSetup,bundled.setup)<=0)
  .sort((a,b)=>compare(b.studio,a.studio)||compare(b.pixelled,a.pixelled));
}
const isLibrary=path=>path.startsWith('Pico/pixelled/')||path==='LICENSE-Pixelled.txt';
async function retrieve(v,kind){
 const p=await downloadFile(v[kind+'Hash']);
 packageCheck(p?.version===v[kind]&&p.kind===kind&&p.files&&typeof p.files==='object');
 const expected=Object.keys(assets).filter(path=>isLibrary(path)===(kind==='pixelled')&&
   !(path==='Pico/pixelled/_native.mpy'&&v.pixelled==='1.1.0')&&
   !(compare(v.studio,'0.2.1')<0&&['Privat/test_mcp_3h.py','Privat/test_mcp_gross.py','Privat/Diagnose.md','Privat/Farbkontrolle.py','Privat/Farbtempo.py'].includes(path))&&
   !(compare(v.studio,'0.2.1')<0&&['Pico/studio/pldiag.mpy','Pico/studio/plcolor.mpy'].includes(path))&&
   !(v.studio==='0.1.2'&&path.startsWith("Privat/MCP."))&&
   !(v.studio==='0.1.2'&&/^Pico\/studio\/pl(canvas|media|spec)\.mpy$/.test(path)));
 packageCheck(Object.keys(p.files).length===expected.length);
 for(const name of expected){
  const encoded=p.files[name];
  packageCheck(typeof encoded==='string'&&encoded.length>0);
  const content=decode(encoded);
  if(name.endsWith('.mpy')){
   packageCheck(content[0]===77&&content[1]===6);
   if(name.endsWith('/_native.mpy')||name.endsWith('/_fast.mpy')||name.endsWith('/plcolor.mpy'))packageCheck(content[2]===19);
  }
  else if(name==='Privat/web/studio.html'){
   const html=dec.decode(content);
   packageCheck(['W','H','PIN','LED','ACCESS','SALT'].every(k=>html.includes('@@'+k+'@@')));
  }
 }
 return p.files;
}
async function onlineAction(action){
 if(step!==0||busy)return;
 busy=true;
 const buttons=['next','checkVersions','usePair','resetVersions','pairs'];
 for(const id of buttons)$(id).disabled=true;
 try{await action()}
 catch(e){
  const msg=e.name==='AbortError'?'Zeitüberschreitung.':e.name==='TypeError'?'GitHub ist nicht erreichbar.':
   e.name==='SyntaxError'?'Ungültige Versionsdaten.':e.message;
  versionStatus(msg+' Weiterhin aktiv bleibt '+versionName(selected)+'.',true)
 }finally{
  busy=false;
  for(const id of buttons)$(id).disabled=false;
 }
}
$('checkVersions').onclick=()=>onlineAction(async()=>{
 $('onlineVersions').hidden=$('newSetup').hidden=true;
 versionStatus('Prüfe verfügbare Versionen …');
 const data=await downloadFile('stable');choices=catalogue(data);
 if(compare(data.setup,bundled.setup)>0){
  $('newSetup').textContent='Neuen Assistenten '+data.setup+' auf GitHub öffnen ↗';$('newSetup').hidden=false;
 }
 if(!choices.length)return versionStatus('Keine passende Kombination für diesen Assistenten. Die bisherige Auswahl bleibt aktiv.',true);
 options($('pairs'),choices.map((v,i)=>[i,versionName(v)+(i===0&&compare(v.studio,bundled.studio)>=0?' · empfohlen':'')]),0);
 $('onlineVersions').hidden=false;
 const top=choices[0];
 if(compare(top.studio,bundled.studio)<0)return versionStatus('Der enthaltene Teststand ist neuer als die veröffentlichte Version. Die Auswahl bleibt aktiv.');
 versionStatus(top.studio===selected.studio&&top.pixelled===selected.pixelled?
  'Die gewählte Kombination ist aktuell. Du kannst direkt fortfahren.':
  'Empfohlen wird '+versionName(top)+'. Lade die gewünschte Kombination vor dem Fortfahren.')
});
$('usePair').onclick=()=>onlineAction(async()=>{
 const v=choices[num('pairs')];packageCheck(!!v);
 versionStatus('Lade Studio und Pixelled und prüfe beide Pakete …');
 const core=await retrieve(v,'studio'),lib=await retrieve(v,'pixelled');
 if(v.studio===bundled.studio && core['Pico/studio/plhttp.mpy']!==assets['Pico/studio/plhttp.mpy']){
   throw Error('Diese Studio-Version enthält ein anderes HTTP-Modul. Bitte die Offline-Version nutzen oder den aktuellen Assistenten herunterladen.');
 }
 selectPackage(v,{...core,...lib});
 versionStatus('Beide Prüfsummen stimmen. Die Auswahl gilt bis zum Schließen dieser Seite.');
});
$('resetVersions').onclick=()=>{
 selectPackage(bundled,assets);versionStatus('Die enthaltenen Versionen sind aktiv.')
};
selectPackage(bundled,assets);
