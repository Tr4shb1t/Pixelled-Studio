let diagData=null;
function diagTime(seconds){
 return [Math.floor(seconds/3600),Math.floor(seconds/60)%60,seconds%60].map(n=>String(n).padStart(2,'0')).join(':')
}
function diagSummary(s){
 const wifi=s.wifi||{};
 $('diag').hidden=!Number.isFinite(s.uptime_s);
 if($('diag').hidden){
  $('diag').open=false;diagData=null;$('diagBody').hidden=true;$('diagExport').disabled=true;return
 }
 const mode=wifi.mode==='ap'?'Hotspot'+(wifi.clients==null?'':' · '+wifi.clients+' verbunden'):
  'WLAN'+(wifi.rssi==null?'':' · '+wifi.rssi+' dBm')+
  (wifi.pm_none===true?' · Energiesparen aus':wifi.pm_none===false?' · Energiesparen an':'');
 $('diagSummary').textContent=mode+' · Laufzeit '+diagTime(s.uptime_s)
}
function renderDiag(d){
 diagSummary(d);
 const stats=$('diagStats'),rows=$('diagRows'),events=$('diagEvents');
 stats.replaceChildren();rows.replaceChildren();events.replaceChildren();
 const add=(parent,tag,text)=>{
  const el=document.createElement(tag);el.textContent=text;parent.append(el);return el
 };
 const ram=d.min_free_B==null?'–':(d.min_free_B/1024).toLocaleString('de-DE',{maximumFractionDigits:1})+' KiB';
 for(const [title,value] of [['Anfragen',d.requests],['Fehler',d.errors],['Ab 1 s',d.slow_1s],['WLAN-Abbrüche',d.link_losses],
       ['RAM-Minimum',ram],['Längste Pause',d.max_loop_ms+' ms'],['HTTP parallel · max.',d.peak_clients_http]]){
  add(add(stats,'div',title),'strong',value)
 }
 const limits=$('diagLimits');
 limits.replaceChildren();
 if(d.mcp_limit_B){
  const phase={loop:'Hauptschleife',pre_gc:'vor GC',post_gc:'nach GC',header:'HTTP-Kopf',body:'Anfragedaten',body_gc:'nach Daten-GC',json:'JSON gelesen',tool:'vor Werkzeug',result:'nach Werkzeug',work:'Verarbeitung',send:'Antwort',report:'Diagnose',snapshot:'Bildantwort',early_gc:'nach früher GC'};
  const a=d.min_at,x=d.last_413,f=d.last_fault;
  add(limits,'p','MCP-Limit '+d.mcp_limit_B+' B · HTTP 413 insgesamt '+d.rejected_413);
  if(Number.isInteger(d.early_gc))add(limits,'p','Frühzeitige Speicherbereinigungen · '+d.early_gc);
  const tx=d.snapshot_tx;
  if(tx){
   const states={writing:'Übergabe läuft',drained:'übergeben',closed:'lokal geschlossen',failed:'Übergabe abgebrochen',close_error:'Schließen fehlgeschlagen'};
   add(limits,'p','Letzter Snapshot · Nr. '+tx.seq+' · '+tx.drained_B+' / '+tx.body_B+' B lokal übergeben · Schreibvorgänge '+tx.writes+' · '+(states[tx.state]||'unbekannt')+'. Empfang am Client separat prüfen.')
  }
  if(x){
   const drain={ok:'vollständig verworfen',limit:'Größenlimit',timeout:'Zeitlimit',closed:'Verbindung beendet'};
   add(limits,'p','Letzte Ablehnung · '+diagTime(x.at_s)+' · Nr. '+x.seq+' · '+x.received_B+' / '+x.body_B+' B · '+(drain[x.drain]||'offen'))
  }
  if(f)add(limits,'p','Letzte Störung · '+diagTime(f.at_s)+' · Nr. '+f.seq+' · '+f.kind+' · '+f.phase+' · '+f.error+' · '+f.received_B+' / '+f.body_B+' B');
  if(a)add(limits,'p','Niedrigster RAM-Messwert · '+diagTime(a[0])+' · '+(phase[a[1]]||a[1])+(a[3]?' · '+a[2]+' · Nr. '+a[3]:''));
  if(a&&d.min_mode){
   const frames=Number.isInteger(d.min_frames)?' · '+d.min_frames+' Bilder · RGB-Cache '+(d.min_cached?'aktiv':'aus'):'';
   add(limits,'p','Anzeige beim RAM-Minimum · '+d.min_mode+(d.min_effect?' · '+d.min_effect:'')+frames)
  }
  const minima=Object.entries(d.ram_min_B||{}).map(([k,n])=>(phase[k]||k)+' '+n+' B');
  if(minima.length)add(limits,'p','Minima seit Start · '+minima.join(' · '))
 }
 function row(r){
  const tr=add(rows,'tr','');
  for(const [i,v] of r.entries())add(tr,'td',i===0?diagTime(v):i===2&&!v?'–':v===''?'–':v);
  if(r[10])tr.className='problem'
 }
 d.recent.slice().reverse().forEach(row);
 const w=d.worst;
 $('diagWorst').textContent=w?'Langsamste Anfrage seit Start · '+diagTime(w[0])+' · '+w[1]+' · '+w[4]+' ms':'Noch keine Anfragen erfasst.';
 const names={link_up:'WLAN bereit',link_down:'WLAN nicht bereit',reconnect:'WLAN-Verbindung wird erneuert',
   clients:'Geräte am Hotspot',loop_gap:'Pause im Hauptprogramm',slow:'Langsame Anfrage',http_error:'HTTP-Fehler',
   rpc:'MCP-Anfrage abgelehnt',busy:'Server ausgelastet',transport:'Übertragung unterbrochen',timeout:'Zeitüberschreitung',
   short_body:'Anfrage unvollständig',memory:'RAM knapp',draw_error:'Anzeigefehler',tool:'Werkzeugfehler',listen_error:'HTTP-Start fehlgeschlagen'};
 for(const [t,k,v] of d.events.slice().reverse()){
  const li=add(events,'li','');add(li,'time',diagTime(t));
  li.append((names[k]||k)+(k==='clients'?' · '+v:k==='slow'||k==='loop_gap'?' · '+v+' ms':v?' · HTTP '+v:''))
 }
 $('diagBody').hidden=false
}
async function loadDiag(){
 const note=$('diagNote');
 if(!connected||busy||waiting){note.textContent='Verbindung belegt. Bitte gleich aktualisieren.';return}
 busy=true;$('diagRefresh').disabled=true;note.className='';note.textContent='Diagnose wird abgerufen …';
 try{
  await finishSample();
  const headers={'X-Studio':'1'};
  if(!admin)headers.Authorization='Bearer '+token;
  const [r,d]=await fetchJSON('/api/diagnostics',{headers},10000);
  if(!r.ok||d.schema!==1)throw Error('Diagnose nicht verfügbar.');
  renderDiag(d);diagData=d;$('diagExport').disabled=false;
  note.textContent='Stand bei '+diagTime(d.uptime_s)+' Laufzeit · Nur manuelle Aktualisierung. Fehler enthalten auch abgelehnte Anfragen.'
 }catch(e){
  note.className='problem';note.textContent='Abruf fehlgeschlagen. '+(diagData?'Die letzte Messung bleibt verfügbar. ':'')+'Bitte erneut versuchen.'
 }finally{busy=false;$('diagRefresh').disabled=false}
}
$('diag').ontoggle=()=>{if($('diag').open)loadDiag()};
$('diagRefresh').onclick=loadDiag;
$('diagExport').onclick=()=>{
 if(!diagData)return;
 const a=document.createElement('a');
 a.href=URL.createObjectURL(new Blob([JSON.stringify(diagData,null,2)],{type:'application/json'}));
 a.download='Pixelled-Diagnose-'+diagData.uptime_s+'s.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),2000)
};
