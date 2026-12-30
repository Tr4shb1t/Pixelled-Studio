// All editor features run in the browser. No code is evaluated here.
const src=$('source'), step='    ', past=[], future=[];
let prior=null, passTab=false;
function snapshot(){
 return {text:src.value,a:src.selectionStart,b:src.selectionEnd,dir:src.selectionDirection,
         top:src.scrollTop,left:src.scrollLeft}
}
function lineStart(text,i){return text.slice(0,i).lastIndexOf('\n')+1}
function position(){
 const p=(src.selectionDirection==='backward'?src.selectionStart:src.selectionEnd)||0;
 const row=src.value.slice(0,p).split('\n').length;
 const col=src.value.slice(lineStart(src.value,p),p).replace(/\t/g,step).length+1;
 $('pos').textContent='Z '+row+' · Sp '+col;
 $('gutter').scrollTop=src.scrollTop;
}
function renderCode(){
 const n=new TextEncoder().encode(src.value).length;
 $('bytes').textContent=n+' / 4096 B';
 $('bytes').className=n>4096?'bad':'';
 $('gutter').textContent=Array.from({length:src.value.split('\n').length},(_,i)=>i+1).join('\n');
 $('codeUndo').disabled=!past.length;$('codeRedo').disabled=!future.length;
 position()
}
function record(s){
 if(s&&s.text!==src.value){
   if(past.length===120)past.shift();
   past.push(s);future.length=0
 }
 prior=null;renderCode()
}
function restore(from,to){
 if(!from.length)return;
 const s=from.pop();to.push(snapshot());src.value=s.text;
 src.focus({preventScroll:true});src.setSelectionRange(s.a,s.b,s.dir);
 src.scrollTop=s.top;src.scrollLeft=s.left;prior=null;renderCode()
}
function replaceCode(start,end,part,a,b=a,dir='none'){
 const old=snapshot();src.focus({preventScroll:true});
 src.setRangeText(part,start,end,'end');
 src.setSelectionRange(a,b,dir);
 src.scrollTop=old.top;src.scrollLeft=old.left;
 const line=src.value.slice(0,dir==='backward'?a:b).split('\n').length-1;
 const top=line*22+12;
 if(top<src.scrollTop)src.scrollTop=Math.max(0,top-12);
 else if(top+22>src.scrollTop+src.clientHeight)src.scrollTop=top+34-src.clientHeight;
 record(old)
}
function changeLines(action){
 const {text,a,b,dir}=snapshot(),selected=b>a;
 const start=lineStart(text,a);
 const last=selected&&text[b-1]==='\n'?b-1:b;
 let end=text.indexOf('\n',last);if(end<0)end=text.length;
 const block=text.slice(start,end),lines=block.split('\n');
 if(action==='duplicate'){
   const extra='\n'+block;
   const shift=extra.length;
   replaceCode(end,end,extra,Math.min(end+shift,a+shift),Math.min(end+shift,b+shift),dir);
   return
 }
 if(action==='up'||action==='down'){
   if(action==='up'){
     if(!start)return;
     const prev=lineStart(text,start-1),delta=start-prev;
     replaceCode(prev,end,block+'\n'+text.slice(prev,start-1),a-delta,b-delta,dir);
   }else{
     if(end===text.length)return;
     let next=text.indexOf('\n',end+1);if(next<0)next=text.length;
     const delta=next-end;
     replaceCode(start,next,text.slice(end+1,next)+'\n'+block,a+delta,Math.min(text.length,b+delta),dir)
   }
   return
 }
 const nonempty=lines.filter(x=>x.trim());
 const uncomment=nonempty.length>0&&nonempty.every(x=>/^[ \t]*#/.test(x));
 let newA=a,newB=b,offset=start;
 const updated=lines.map((line,i)=>{
   let idx=0,remove=0,insert='';
   if(action==='indent')insert=step;
   if(action==='outdent')remove=(line.match(/^(?: {1,4}|\t)/)||[''])[0].length;
   if(action==='comment'&&(line.trim()||lines.length===1)){
     idx=line.match(/^[ \t]*/)[0].length;
     if(uncomment)remove=line.slice(idx).startsWith('# ')?2:1;
     else insert='# '
   }
   const at=offset+idx;
   const delta=p=>p<at?0:insert.length-Math.min(remove,p-at);
   if(!(selected&&a===start))newA+=delta(a);
   newB+=delta(b);offset+=line.length+1;
   return line.slice(0,idx)+insert+line.slice(idx+remove)
 }).join('\n');
 if(updated!==block)replaceCode(start,end,updated,newA,newB,dir)
}
function autoIndent(){
 const {text,a,b}=snapshot(),left=text.slice(lineStart(text,a),a);
 let pad=left.match(/^[ \t]*/)[0];
 // Ignore hashes and colons inside quoted strings on this line.
 const code=left.replace(/"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'/g,'x').split('#')[0].trimEnd();
 if(/[:([{]$/.test(code))pad+=step;
 const end=a+1+pad.length;
 replaceCode(a,b,'\n'+pad,end)
}
function action(name){
 if(name==='undo')return restore(past,future);
 if(name==='redo')return restore(future,past);
 changeLines(name)
}
src.onbeforeinput=e=>{
 if(e.inputType==='historyUndo'||e.inputType==='historyRedo'){
   if(e.cancelable){e.preventDefault();action(e.inputType==='historyUndo'?'undo':'redo');return}
 }
 prior=snapshot()
};
src.oninput=()=>record(prior);
src.onscroll=src.onkeyup=src.onclick=src.onselect=position;
src.onkeydown=e=>{
 if(e.isComposing)return;
 const k=e.key,mod=e.ctrlKey||e.metaKey,lower=k.toLowerCase();
 if(k==='Escape'){passTab=true;return}
 if(passTab&&(k==='Shift'||k==='Control'))return;
 if(passTab&&k==='Tab'){passTab=false;return}
 passTab=false;
 const {text,a,b}=snapshot();
 if(k==='Tab'&&!mod&&!e.altKey){
   e.preventDefault();
   if(e.shiftKey||a!==b)return changeLines(e.shiftKey?'outdent':'indent');
   const count=4-(a-lineStart(text,a))%4;
   return replaceCode(a,b,step.slice(0,count),a+count)
 }
 if(e.altKey&&!mod&&(k==='ArrowUp'||k==='ArrowDown')){
   e.preventDefault();return changeLines(k==='ArrowUp'?'up':'down')
 }
 if(mod&&!e.altKey){
   let cmd=lower==='z'?(e.shiftKey?'redo':'undo'):lower==='y'?'redo':
     lower==='d'?'duplicate':(k==='/'||e.code==='Slash'||lower==='ö')?'comment':null;
   if(cmd){e.preventDefault();return action(cmd)}
   if(lower==='s'){e.preventDefault();return $('download').click()}
 }
 if(k==='Enter'&&!mod&&!e.altKey){e.preventDefault();return autoIndent()}
 if(k==='Backspace'&&!mod&&!e.altKey&&a===b){
   const pad=text.slice(lineStart(text,a),a);
   if(/^ +$/.test(pad)){
     const cut=pad.length%4||4;
     e.preventDefault();return replaceCode(a-cut,a,'',a-cut)
   }
 }
};
for(const btn of document.querySelectorAll('[data-edit]')){
 btn.onmousedown=e=>e.preventDefault();
 btn.onclick=()=>action(btn.dataset.edit)
}
$('py').onchange=async()=>{
 const file=$('py').files[0];if(!file)return;
 if(file.size>65536){message('Datei größer als 64 KiB. Der Pico akzeptiert bis zu 4096 Bytes.',true);return}
 const text=(await file.text()).replace(/\r\n?/g,'\n');
 replaceCode(0,src.value.length,text,0);$('py').value=''
};
$('download').onclick=()=>{
 const link=document.createElement('a');
 link.href=URL.createObjectURL(new Blob([src.value],{type:'text/x-python;charset=utf-8'}));
 link.download='draw.py';link.click();setTimeout(()=>URL.revokeObjectURL(link.href),1000)
};
