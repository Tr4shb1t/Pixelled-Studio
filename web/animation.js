// Frames are edited as RGB strings. Only the compact scene is transmitted.
const motionUI=(()=>{
 const cv=$('aCanvas'),g=cv.getContext('2d'), blank=()=>Array(W*H).fill(black);
 const heart=W<13||H<11?['.R.R.','RRRRR','RRRRR','.RRR.','..R..']:["..RRR...RRR..",".RRRRR.RRRRR.","RRRRRRRRRRRRR","RRRRRRRRRRRRR","RRRRRRRRRRRRR",".RRRRRRRRRRR.","..RRRRRRRRR..","...RRRRRRR...","....RRRRR....",".....RRR.....","......R......"];
 const bug=W<9?['R...R','.RRR.','R.R.R','RRRRR','.R.R.']:["..R...R..","...R.R...","..RRRRR..",".R.RRR.R.","RRRRRRRRR","R.RRRRR.R","..R...R.."];
 const beat=[90,120,190,255,190,125,155,205,158,113,96,90,90,90,90,90];
 const names={pulse:'Herzschlag',snow:'Schnee in den Bergen',stars:'Sternschnuppe',bounce:'Abprallen',fly:'Überflug'};
 const tips={pulse:'Zwei kurze Lichtimpulse und eine Pause. Die globale Helligkeit bleibt gleich.',snow:'Drei Schneeschichten driften mit unterschiedlichem Tempo über die Bergkette.',stars:'Zwischen den funkelnden Sternen zieht eine Sternschnuppe ihre Bahn.',bounce:'Das Motiv kehrt an den Rändern um. Für Bewegung braucht es Platz auf der gewählten Achse.',fly:'Das Motiv verlässt die Matrix und tritt auf der anderen Seite wieder ein.'};
 const symbols='ABCDEFGHIJKLMNOPQRSTUVWXYZabcdef';
 let frames=[],idx=0,tick=0,effects=false,playing=false,timer=null,rubber=false,last=null;
 let history=[],current=null,live=null,ready=false;
 const ms=()=>Number($('aMs').value);
 const mod=(a,n)=>(a%n+n)%n;
 const bounce=(a,n)=>n?n-Math.abs(mod(a,2*n)-n):0;
 const shade=(s,b)=>s.match(/../g).map(v=>Math.floor(parseInt(v,16)*b/255).toString(16).padStart(2,'0')).join('');
 function example(kind){
  frames=Array.from({length:kind==='empty'?2:8},(_,t)=>{
   const p=Array(512).fill(black);
   const put=(x,y,c)=>{if(x>=0&&x<32&&y>=0&&y<16)p[y*32+x]=c};
   if(kind==='city'){
    for(let y=0;y<16;y++)p.fill(['090d28','171447','332466','633478','ab4974','f88068','291943','0d1025'][y>>1],y*32,y*32+32);
    for(let i=0;i<13;i++)put((i*13+3)%32,(i*7)%8,(i+t)%4?'6c71b0':'fff1c4');
    for(let y=-2;y<=2;y++)for(let x=-2;x<=2;x++)if(x*x+y*y<=5&&(x-1)**2+(y+1)**2>4)put(26+x,3+y,'fff1c4');
    for(let x=0;x<32;x++){
     const u=(x+t)%8,top=[13,12,12,14,11,11,11,14][u];
     for(let y=top;y<16;y++)put(x,y,(y===top+1&&u===5)?'ffb969':'10112f')
    }
    const ship=['....BB...','...BWWB..','.BBBBBBB.','RRWWWWWWR','..HHHHH..'];
    const y=3+[1,0,0,1,2,3,3,2][t];
    ship.forEach((row,j)=>[...row].forEach((a,i)=>{if(a!=='.')put(i+10,y+j,({B:'44d9ec',W:'f4ffff',R:'ff5d43',H:i%2===t%2?'f87654':'8048a0'})[a])}));
    for(let j=0;j<4;j++)put(8-j,y+3,t%2===j%2?'ff9955':'a84663')
   }else if(kind==='wave'){
    for(let x=0;x<32;x++)for(let k=0;k<3;k++){
     const y=Math.round(7+Math.sin((x+t*2+k*3)*Math.PI/8)*4)+k;
     put(x,y,['27dfcf','ac77ff','ff7642'][k])
    }
   }
   return resample(p)
  });
  idx=tick=0;$('aExample').value=kind
 }
 function snap(){
  history.push([frames.map(f=>f.slice()),idx,$('aExample').value]);
  if(history.length>25)history.shift();
  $('aExample').value='custom'
 }
 function encode(){
  const palette={},map=new Map([[black,'.']]);
  function letter(c){
   if(!map.has(c)){
    if(map.size>32)throw Error('Maximal 32 Farben zusätzlich zu Schwarz verwenden.');
    const a=symbols[map.size-1];palette[a]=c;map.set(c,a)
   }
   return map.get(c)
  }
  if(!effects){
   const packed=frames.map(p=>{
    let s='';
    for(let i=0;i<p.length;){
     const a=letter(p[i]);let j=i+1;while(j<p.length&&p[j]===p[i])j++;
     s+=(j-i>1?String(j-i):'')+a;i=j
    }
    return s
   });
   return {mode:'animation',ms:ms(),loop:$('aLoop').checked,palette,packed}
  }
  const k=$('aKind').value;
  const obj={mode:'effect',effect:k,ms:ms(),color:$('aTint').value.slice(1)};
  if(k==='snow'||k==='stars'){obj.density=Number($('aCount').value);return obj}
  if(k!=='pulse'){
   obj.dx=Number($('aDX').value);obj.dy=Number($('aDY').value);
   if(!obj.dx&&!obj.dy)throw Error('Mindestens eine Bewegungsrichtung wählen.')
  }
  if($('aCustom').checked){
   const p=frames[idx];let left=W,right=-1,top=H,bottom=-1;
   p.forEach((c,i)=>{if(c!==black){
    left=Math.min(left,i%W);right=Math.max(right,i%W);
    top=Math.min(top,Math.floor(i/W));bottom=Math.max(bottom,Math.floor(i/W))
   }});
   if(right<0)throw Error('Das gewählte Einzelbild ist leer.');
   obj.rows=[];obj.palette=palette;delete obj.color;
   for(let y=top;y<=bottom;y++)obj.rows.push(p.slice(y*W+left,y*W+right+1).map(letter).join(''));
   if(k==='bounce'&&(!obj.dx||right-left===W-1)&&(!obj.dy||bottom-top===H-1))throw Error('Motiv verkleinern oder eine andere Richtung wählen.')
  }
  return obj
 }
 function renderEffect(o,t){
  const p=blank();if(!o)return p;
  const put=(x,y,c)=>{if(x>=0&&x<W&&y>=0&&y<H)p[y*W+x]=c};
  const k=o.effect,col=o.color;
  if(k==='snow'){
   for(let i=0;i<W;i++){
    const a=Math.min(H-1,Math.floor(H*7/16)+Math.abs(i-Math.floor(W/5)),Math.floor(H*6/16)+Math.abs(i-Math.floor(W*23/32)));
    for(let j=a;j<H;j++)put(i,j,j===a&&a<=Math.floor(H*9/16)?'a0ccee':j-a<4?'1e3668':'11193c')
   }
   for(let i=0;i<o.density;i++){
    const u=Math.floor(t/(1+i%3));put((i*13+i*i*2+Math.floor(u/5))%W,(i*7+Math.floor(i/4)+u)%H,shade(col,255-60*(i%3)))
   }
  }else if(k==='stars'){
   for(let i=0;i<o.density;i++)put((i*13+i*i*2)%W,(i*9+Math.floor(i/3))%H,shade(col,42+13*Math.abs((t+7*i)%32-16)));
   const q=t%(2*W+4);for(let j=0;j<6;j++)if(q-j>=0&&q-j<W)put(W-1-q+j,Math.min(H-1,1+Math.floor((q-j)/3)),shade(col,255-43*j))
  }else{
   const rows=o.rows||(k==='pulse'?heart:bug),pal=o.palette||{R:col};
   const w=rows[0].length,h=rows.length;
   let x=Math.floor((W-w)/2),y=Math.floor((H-h)/2);
   if(k==='bounce'){x=bounce(x+t*o.dx,W-w);y=bounce(y+t*o.dy,H-h)}
   if(k==='fly'){x=mod(x+t*o.dx+w,W+w)-w;y=mod(y+t*o.dy+h,H+h)-h}
   rows.forEach((row,j)=>[...row].forEach((c,i)=>{if(c!=='.')put(x+i,y+j,k==='pulse'?shade(pal[c],beat[t%16]):pal[c])}))
  }
  return p
 }
 function preview(){
  const data=effects?renderEffect(current,tick):frames[idx];
  g.clearRect(0,0,cv.width,cv.height);
  data.forEach((c,i)=>{
    g.fillStyle=c===black?'#242c3a':'#'+c;g.beginPath();g.arc(i%W*30+15,(Math.floor(i/W))*30+15,12,0,Math.PI*2);g.fill()
  });
  $('aCounter').textContent=effects?W+' × '+H:(idx+1)+' / '+frames.length;
  if(!effects){
   const strip=$('aStrip');
   for(const [i,b] of [...strip.children].entries())b.setAttribute('aria-current',String(i===idx));
   const b=strip.children[idx];
   if(b){
    const l=b.getBoundingClientRect(),r=strip.getBoundingClientRect();
    if(l.left<r.left)strip.scrollLeft+=l.left-r.left;
    if(l.right>r.right)strip.scrollLeft+=l.right-r.right
   }
   $('aLeft').disabled=idx===0;$('aRight').disabled=idx===frames.length-1
  }
 }
 function thumb(b,i){
  const c=b.firstChild.getContext('2d');
  frames[i].forEach((color,j)=>{c.fillStyle='#'+color;c.fillRect(j%W,Math.floor(j/W),1,1)})
 }
 function timeline(){
  const strip=$('aStrip');strip.replaceChildren();
  frames.forEach((f,i)=>{
   const b=document.createElement('button'),c=document.createElement('canvas'),s=document.createElement('small');
   c.width=W;c.height=H;s.textContent=String(i+1).padStart(2,'0');
   b.append(c,s);b.setAttribute('aria-label','Bild '+(i+1));thumb(b,i);
   b.onclick=()=>{play(false);idx=i;preview()};strip.append(b)
  })
 }
 function sync(){
  const k=$('aKind').value,weather=k==='stars'||k==='snow',sprite=!weather&&$('aCustom').checked;
  $('aFrames').setAttribute('aria-pressed',String(!effects));$('aEffects').setAttribute('aria-pressed',String(effects));
  $('aEffectOptions').hidden=$('aEffectInfo').hidden=!effects;
  $('aFrameOptions').hidden=$('aEdit').hidden=$('aRepeat').hidden=effects;
  $('aName').textContent=effects?'Effektvorschau':$('aExample').selectedOptions[0].textContent;
  $('aEffectName').textContent=names[k];$('aEffectText').textContent=tips[k];
  $('aTintLabel').hidden=sprite;$('aQuantity').hidden=!weather;$('aVector').hidden=weather||k==='pulse';
  $('aCustomLine').hidden=weather;
  $('aAmount').textContent=$('aCount').value;
  $('aVX').textContent=$('aDX').value+' px';$('aVY').textContent=$('aDY').value+' px';
  for(const button of $('aRates').children)button.setAttribute('aria-pressed',String(Number(button.dataset.ms)===ms()));
  $('aFPS').textContent='Ziel '+Math.min(60,1000/ms()).toLocaleString('de-DE',{maximumFractionDigits:1})+' FPS';
  $('aTime').textContent=ms()===16?'≈16,7 ms':ms()+' ms';$('aUndo').disabled=!history.length;
  $('aDelete').disabled=frames.length<=2;$('aCopy').disabled=$('aNew').disabled=frames.length>=24;
  cv.style.cursor=effects?'default':'crosshair';
  let n=0,error='';current=null;
  try{
   current=encode();n=new TextEncoder().encode(JSON.stringify(current)).length;
   if(n>4096)error=n+' / 4096 B · Bilder oder Details reduzieren.'
  }catch(e){error=e.message}
  const fill=$('aMeter').firstElementChild;fill.style.width=(error?100:n/40.96)+'%';
  fill.style.background=error?'var(--error)':'var(--online)';
  $('aSize').textContent=error||n+' / 4096 B · '+(effects?'Effekt':frames.length+' Bilder');
  $('aSize').className=error?'bad':'';
  $('aReduce').hidden=!(error.startsWith('Maximal 32')&&!effects);
  $('aSend').disabled=!!error||(!demo&&connected&&!levelState?.animations);
  $('aPlay').disabled=effects&&!current;
  if($('aPlay').disabled)play(false);
  preview()
 }
 function play(on){
  clearInterval(timer);playing=on;
  $('aPlay').textContent=on?'Ⅱ Pause':'▶ Abspielen';$('aPlay').setAttribute('aria-pressed',String(on));
  if(!on)return;
  if(!effects&&idx===frames.length-1&&!$('aLoop').checked)idx=0;
  preview();
  timer=setInterval(()=>{
   if(effects)tick++;
   else if(idx===frames.length-1&&!$('aLoop').checked){play(false);return}
   else idx=(idx+1)%frames.length;
   preview()
  },Math.max(ms(),1000/60))
 }
 function switchMode(value){
  play(false);effects=value;tick=0;sync();
  if(effects&&current)play(true)
 }
 function edit(op){
  play(false);
  if(op==='undo'){
   if(!history.length)return;
   let v;[frames,idx,v]=history.pop();$('aExample').value=v
  }else{
   snap();
   if(op==='left'||op==='right'){
    const j=idx+(op==='left'?-1:1);[frames[idx],frames[j]]=[frames[j],frames[idx]];idx=j
   }else if(op==='delete'){frames.splice(idx,1);idx=Math.min(idx,frames.length-1)}
   else if(op==='import')frames[idx]=pixels.map(c=>c.toLowerCase());
   else{frames.splice(idx+1,0,op==='copy'?frames[idx].slice():blank());idx++}
  }
  timeline();sync()
 }
 function pen(erase){
  rubber=erase;$('aPen').classList.toggle('active',!erase);$('aErase').classList.toggle('active',erase);
  $('aHex').textContent=$('aColor').value.toUpperCase();
  for(const b of $('aPalette').children)b.classList.toggle('chosen',b.title===$('aColor').value)
 }
 function mark(e){
  const r=cv.getBoundingClientRect(),x=Math.floor(W*(e.clientX-r.left)/r.width),y=Math.floor(H*(e.clientY-r.top)/r.height);
  if(x<0||x>=W||y<0||y>=H)return;
  const [a,b]=last||[x,y],n=Math.max(1,Math.abs(x-a),Math.abs(y-b));
  for(let i=0;i<=n;i++)frames[idx][Math.round(b+(y-b)*i/n)*W+Math.round(a+(x-a)*i/n)]=rubber||e.buttons===2?black:$('aColor').value.slice(1);
  last=[x,y];thumb($('aStrip').children[idx],idx);sync()
 }
 cv.onpointerdown=e=>{if(effects||!e.isPrimary)return;play(false);cv.setPointerCapture(e.pointerId);snap();last=null;mark(e)};
 cv.onpointermove=e=>{if(e.isPrimary&&last&&cv.hasPointerCapture(e.pointerId))mark(e)};
 cv.onpointercancel=cv.onpointerup=cv.onlostpointercapture=()=>last=null;
 cv.oncontextmenu=e=>e.preventDefault();
 $('aPen').onclick=()=>pen(false);$('aErase').onclick=()=>pen(true);$('aColor').oninput=()=>pen(false);
 for(const key of ['Copy','New','Delete','Left','Right','Undo','Import'])$('a'+key).onclick=()=>edit(key.toLowerCase());
 $('aReduce').onclick=()=>{
  play(false);snap();
  const freq=new Map(),table=new Map([[black,black]]);
  for(const f of frames)for(const c of f)if(c!==black)freq.set(c,(freq.get(c)||0)+1);
  const channels=c=>c.match(/../g).map(h=>parseInt(h,16));
  const palette=[...freq.keys()].sort((a,b)=>freq.get(b)-freq.get(a)).slice(0,32).map(c=>[c,channels(c)]);
  for(const c of freq.keys()){
   let best=Infinity,chosen=black;const [r,g,b]=channels(c);
   for(const [color,[x,y,z]] of palette){
    const dist=(r-x)**2+2*(g-y)**2+(b-z)**2;
    if(dist<best){best=dist;chosen=color}
   }
   table.set(c,chosen)
  }
  frames=frames.map(f=>f.map(c=>table.get(c)));timeline();sync()
 };
 $('aExample').onchange=()=>{
  const v=$('aExample').value;play(false);snap();history[history.length-1][2]='custom';example(v);timeline();sync()
 };
 $('aKind').onchange=()=>{
  const k=$('aKind').value;
  $('aTint').value=({snow:'#b6eaff',stars:'#ffdc95',pulse:'#ff3561',bounce:'#62ee96',fly:'#70e8fb'})[k];
  $('aDY').value=k==='bounce'?'1':'0';$('aCustom').checked=false;switchMode(true)
 };
 for(const button of $('aRates').children)button.onclick=()=>{
  $('aMs').value=button.dataset.ms;sync();if(playing)play(true)
 };
 $('aFrames').onclick=()=>switchMode(false);$('aEffects').onclick=()=>switchMode(true);
 $('aPlay').onclick=()=>play(!playing);
 for(const key of ['Ms','Loop','Tint','Count','DX','DY','Custom'])$('a'+key).oninput=()=>{
  sync();if(playing&&key==='Ms')play(true)
 };
 function send(s,msg){
  if(demo){$('aState').textContent='Offline-Vorschau · Senden im verbundenen Studio möglich.';return}
  if(busy||waiting)return message('Panel beschäftigt. Bitte kurz warten.',true);
  request('/api/scene',JSON.stringify(s),msg)
 }
 $('aSend').onclick=()=>{if(current&&!$('aSend').disabled)send(current,'Animation gestartet.')};
 $('aPause').onclick=()=>send({mode:live?.paused?'resume':'stop'},'Wiedergabe geändert.');
 $('aSpeed').onclick=()=>send({mode:'speed',ms:ms()},'Tempo auf dem Pico geändert.');
 function status(s){
  live=s.motion;$('aLive').hidden=!live;
  $('aPause').textContent=live?.paused?'Panel fortsetzen':'Panel pausieren';
  $('aState').textContent=!s.animations?'Zuerst das Animationsupdate installieren.':live?'Pico · '+(live.paused?'pausiert':'läuft')+' · '+(live.ms===16?'Ziel 60 FPS':live.ms+' ms'):'';
  if(ready&&tab==='animation')sync()
 }
 $('aExport').onclick=()=>{
  const obj={type:'pixelled-motion-1',w:W,h:H,frames:frames.map(f=>f.join('')),idx,effects,ms:ms(),loop:$('aLoop').checked,
   kind:$('aKind').value,tint:$('aTint').value,dx:Number($('aDX').value),dy:Number($('aDY').value),density:Number($('aCount').value),custom:$('aCustom').checked};
  const link=document.createElement('a');link.download='pixelled-animation.json';
  link.href=URL.createObjectURL(new Blob([JSON.stringify(obj)],{type:'application/json'}));link.click();setTimeout(()=>URL.revokeObjectURL(link.href),1000)
 };
 $('aLoad').onclick=()=>$('aFile').click();
 $('aFile').onchange=async()=>{
  const file=$('aFile').files[0];if(!file)return;
  const valid=(n,a,b)=>Number.isInteger(n)&&n>=a&&n<=b;
  try{
   if(file.size>100000)throw Error();
   const o=JSON.parse(await file.text());
   if(o.type!=='pixelled-motion-1'||(o.w??32)!==W||(o.h??16)!==H||!Array.isArray(o.frames)||!valid(o.frames.length,2,24)||
      !o.frames.every(f=>typeof f==='string'&&f.length===W*H*6&&/^[a-f0-9]+$/i.test(f))||!valid(o.idx,0,o.frames.length-1)||
      !valid(o.dx,-3,3)||!valid(o.dy,-3,3)||!valid(o.ms,16,2000)||!valid(o.density,1,64)||
      !Object.keys(names).includes(o.kind)||typeof o.tint!=='string'||!/^#[0-9a-f]{6}$/i.test(o.tint)||
      ![o.custom,o.loop,o.effects].every(b=>typeof b==='boolean'))throw Error();
   play(false);snap();frames=o.frames.map(f=>f.toLowerCase().match(/.{6}/g));idx=o.idx;
   for(const [k,v] of Object.entries({Kind:o.kind,Ms:o.ms,Tint:o.tint,DX:o.dx,DY:o.dy,Count:o.density}))$('a'+k).value=v;
   $('aLoop').checked=o.loop;$('aCustom').checked=o.custom;timeline();switchMode(o.effects);message('Projekt geladen.')
  }catch(_){message('Ungültiges Pixelled-Animationsprojekt.',true)}
  finally{$('aFile').value=''}
 };
 function enter(){
  if(!ready){
   for(const c of ['ff6633','ffcc44','61df88','28e3df','447dff','ae70ff','ff3461','ffffff','ffb390','ffeb98','239756','0b649d','171447','633478','ab4974','000000']){
    const b=document.createElement('button');b.title='#'+c;b.setAttribute('aria-label','#'+c);b.style.background='#'+c;
    b.onclick=()=>{$('aColor').value='#'+c;pen(false)};$('aPalette').append(b)
   }
   ready=true;pen(false);example('city');timeline();play(false);
   if(demo)$('aState').textContent='Offline-Vorschau · kein Gerät verbunden.'
  }
  sync()
  if(demo&&document.documentElement.dataset.preview==='animation'&&!window.matchMedia('(prefers-reduced-motion: reduce)').matches&&!effects)play(true)
 }
 return {enter,leave:()=>play(false),status}
})();
