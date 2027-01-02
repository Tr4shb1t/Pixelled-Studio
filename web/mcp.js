const toolIds=['panel_status','panel_text','panel_art','panel_brightness','panel_off','panel_animation','panel_effect','panel_stop','panel_speed','panel_info','panel_snapshot','panel_canvas','panel_draw','panel_gradient','panel_shift','panel_program','panel_layers','panel_ticker','panel_sprite','panel_clock','panel_weather','panel_progress','panel_store','panel_upload','panel_play','panel_playlist','panel_transition','panel_schedule','panel_diagnostics'];
function toolCount(){
 const available=toolIds.filter(id=>!$(id).disabled);
 $('mcpTotal').textContent=available.filter(id=>$(id).checked).length+' von '+available.length+' gewählt'
}
let mcpLive=null, mcpAddress='', mcpDirty=false;
function mcpNotice(text,bad=false){
 $('mcpNotice').textContent=text;$('mcpNotice').className=bad?'bad':'muted'
}
function forgetKey(){
 $('connectionJSON').value='';$('connectionBox').hidden=true
}
function mcpState(s,force=false){
 const v=s.mcp;
 if(!v){
   forgetKey();mcpLive=null;$('mcpState').textContent='Modul fehlt';
   for(const id of toolIds.concat(['mcpEnabled','mcpAll','mcpMin','mcpSave','mcpRotate','mcpAccess','mcpTest']))$(id).disabled=true;
   mcpNotice('Prüfe die Dateien in /studio und den freien RAM auf dem Pico.',true);return
 }
 if(!mcpLive||mcpLive.key_id!==v.key_id||!v.enabled)forgetKey();
 mcpLive=v;
 mcpAddress=s.mcp_url||(!demo&& !admin?location.origin+'/mcp':'');
 $('mcpURL').textContent=mcpAddress||'http://PICO-IP/mcp';
 $('mcpRam').textContent=s.free?Math.floor(s.free/1024)+' KiB frei':'–';
 $('mcpState').textContent=demo?'Vorschau':v.enabled?'Aktiv':'Aus';
 $('mcpState').classList.toggle('on',!demo&&v.enabled);
 const edit=admin&&!s.trial;
 if(!mcpDirty||force){
   $('mcpEnabled').checked=v.enabled;
   for(const id of toolIds)$(id).checked=v.tools.includes(id);
   mcpDirty=false
 }
 for(const id of toolIds.concat(['mcpEnabled','mcpAll','mcpMin']))$(id).disabled=!(edit||demo);
 if(!demo&&!s.animations)for(const id of toolIds.slice(5))$(id).disabled=true;
 if(!demo&&!v.extended)for(const id of toolIds.slice(9))$(id).disabled=true;
 if(!demo&&s.uptime_s==null)$('panel_diagnostics').disabled=true;
 toolCount();
 $('mcpSave').disabled=!edit;
 for(const id of ['mcpRotate','mcpAccess','mcpTest'])$(id).disabled=!edit||!v.enabled;
 $('mcpKeyId').textContent=v.key_id?'Schlüssel-ID '+v.key_id:'Noch kein MCP-Schlüssel';
 if(v.invalid)mcpNotice('Konfiguration beschädigt. MCP bleibt bis zum Speichern deaktiviert.',true);
 if(s.trial)mcpNotice('Während des Bibliothekstests sind Änderungen gesperrt.',true)
}
for(const id of toolIds.concat(['mcpEnabled']))$(id).onchange=()=>{
 toolCount();mcpDirty=true;forgetKey();mcpNotice(demo?'Offline-Vorschau · Gerätezugriff ist deaktiviert.':'Änderungen noch nicht gespeichert.')
};
async function mcpAction(kind){
 if(!admin||!mcpLive||!connected||waiting)return;
 if(busy){mcpNotice('Panel ist beschäftigt. Bitte kurz warten.',true);return}
 const rotate=kind==='rotate',save=rotate||kind==='save';
 if(mcpDirty&&kind!=='save'){mcpNotice('Zuerst die Änderungen speichern.',true);return}
 const opts={enabled:$('mcpEnabled').checked,tools:toolIds.filter(id=>$(id).checked),rotate};
 if(save&&opts.enabled&&!opts.tools.length){mcpNotice('Mindestens ein Werkzeug auswählen oder MCP deaktivieren.',true);return}
 if(rotate&&!confirm('Bisherigen MCP-Schlüssel ungültig machen? Danach Strata neu konfigurieren.'))return;
 const path=save?'/admin/mcp':kind==='access'?'/local/mcp-key':'/local/mcp-test';
 forgetKey();busy=true;mcpNotice('Verbindung zum Pico …');
 const controls=toolIds.concat(['mcpEnabled','mcpAll','mcpMin','mcpSave','mcpRotate','mcpAccess','mcpTest']);
 const before=controls.map(id=>$(id).disabled);
 for(const id of controls)$(id).disabled=true;
 let changed=false;
 try{
   await finishSample();
   const [r,reply]=await fetchJSON(path,{method:'POST',headers:{'X-Studio':'1','Content-Type':'application/json'},
                            body:save?JSON.stringify(opts):'{}'},60000);
   if(!r.ok)throw Error(reply.error||'MCP-Anfrage fehlgeschlagen');
   if(save){
     mcpDirty=false;updateStatus(reply);changed=true;
     mcpNotice(reply.mcp.enabled?'Gespeichert. Prüfe die Verbindung und übernimm die Strata-Konfiguration.':'MCP ist deaktiviert.')
   }else if(kind==='access'){
     if(tab!=='mcp')return;
     $('connectionJSON').value=JSON.stringify({pixelled:{url:mcpAddress,headers:{Authorization:'Bearer '+reply.token}}},null,2);
     $('connectionBox').hidden=false;mcpNotice('Diese Konfiguration enthält den geheimen MCP-Schlüssel.')
   }else{
     mcpNotice('MCP '+reply.protocol+' erreichbar · '+reply.names.length+(reply.names.length===1?' Werkzeug · ':' Werkzeuge · ')+reply.names.join(', '))
   }
 }catch(e){mcpNotice(e.message,true)}
 finally{busy=false;if(!changed)controls.forEach((id,i)=>$(id).disabled=before[i])}
}
$('mcpMin').onclick=()=>{
 for(const id of toolIds)$(id).checked=id==='panel_status';
 $('mcpEnabled').onchange()
};
$('mcpAll').onclick=()=>{
 $('mcpEnabled').checked=true;
 for(const id of toolIds)if(!$(id).disabled)$(id).checked=true;
 $('mcpEnabled').onchange()
};
$('mcpSave').onclick=()=>mcpAction('save');
$('mcpRotate').onclick=()=>mcpAction('rotate');
$('mcpAccess').onclick=()=>mcpAction('access');
$('mcpTest').onclick=()=>mcpAction('test');
$('mcpHide').onclick=forgetKey;
$('mcpCopy').onclick=async()=>{
 const field=$('connectionJSON');field.focus();field.select();
 try{await navigator.clipboard.writeText(field.value);mcpNotice('Kopiert. Konfiguration vertraulich behandeln.')}
 catch(_){mcpNotice('Markierten Text mit Strg+C oder ⌘C kopieren.')}
};
if(demo)mcpState({mcp:{enabled:false,tools:['panel_status'],key_id:''}});
