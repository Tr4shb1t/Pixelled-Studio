// Parse a tiny expression grammar. Never execute user source in JS.
function ledProgram(source){
 const ops=[],vars=new Map([['frame',['frame']],['m.width',[W]],['m.height',[H]]]);
 let ms=100,body=false,end=false,n=0,total=0;
 function bad(t){throw Error('Zeile '+n+' · '+t)}
 function expr(s){
  const tokens=s.match(/m\.(?:width|height)|[A-Za-z_]\w*|\d+|\/\/|[^\s]/g)||[];
  let i=0;
  function parse(min=1){
   let a=tokens[i++],r;
   if(a==='-' )r=parse(3).concat('neg');
   else if(a==='('||a==='abs'){
    if(a==='abs'&&tokens[i++]!=='(')bad('abs(…) erwartet');
    r=parse();if(tokens[i++]!==')')bad('Klammer fehlt');
    if(a==='abs')r=r.concat('abs')
   }else if(vars.has(a))r=vars.get(a);
   else if(/^\d+$/.test(a)&&Number(a)<=32767)r=[Number(a)];
   else bad('Unbekannter Ausdruck '+(a||''));
   for(;;){
    const op=tokens[i],rank=['+','-'].includes(op)?1:['*','//','%'].includes(op)?2:0;
    if(rank<min)break;i++;r=r.concat(parse(rank+1),op);
    if(r.length>32)bad('Ausdruck zu lang')
   }
   return r
  }
  const r=parse();if(i!==tokens.length)bad('Ausdruck prüfen');return r
 }
 function split(s){
  let depth=0,q='',a=[],j=0;
  for(let i=0;i<s.length;i++){
   const c=s[i];if(q){if(c===q)q='';continue}
   if(c==='"'||c==="'")q=c;
   if(c==='(')depth++;if(c===')')depth--;
   if(c===','&&!depth){a.push(s.slice(j,i).trim());j=i+1}
  }
  if(depth||q)bad('Klammern oder Anführungszeichen prüfen');
  a.push(s.slice(j).trim());return a
 }
 for(const raw of source.split('\n')){
  n++;const l=raw.trim();if(!l||l.startsWith('#'))continue;
  if(!body&&/^def draw\(\s*m,\s*frame,\s*state\s*\):$/.test(l)){body=true;continue}
  if(!body||end||!/^(    |\t)\S/.test(raw))bad('def draw(m, frame, state): und eine Einrückung erwartet');
  let a=l.match(/^return\s+(\d+)$/);
  if(a){ms=Number(a[1]);end=true;if(ms<16||ms>2000)bad('16 bis 2000 ms erlaubt');continue}
  a=l.match(/^([a-zA-Z]\w*)\s*=\s*(.+)$/);
  if(a&&!['m','frame','abs','state'].includes(a[1])){vars.set(a[1],expr(a[2]));continue}
  a=l.match(/^m\.(set_pixel|set_pixel_line|set_pixel_circle|rect|set_text)\((.*)\)$/);
  if(!a)bad('Nur LED-Anweisungen erlaubt. Hilfe unter LED-Modus.');
  const name=({set_pixel:'dot',set_pixel_line:'line',set_pixel_circle:'circle',set_text:'text',rect:'rect'})[a[1]];
  const args=split(a[2]);let txt=null,fill=0;
  if(['circle','rect'].includes(name)&&/^fill\s*=\s*(True|False)$/.test(args.at(-1)))fill=Number(args.pop().endsWith('True'));
  const col=args.pop();if(!/^\(.*\)$/.test(col))bad('Farbe als (R, G, B) angeben');
  const rgb=split(col.slice(1,-1));if(rgb.length!==3)bad('Drei Farbwerte nötig');
  if(name==='text'){const t=args.pop()||'';if(!/^(['"])(.{1,32})\1$/.test(t))bad('Text mit 1–32 Zeichen erwartet');txt=t.slice(1,-1)}
  if(args.length!==({dot:2,text:2,line:4,rect:4,circle:3})[name])bad('Anzahl der Argumente prüfen');
  if(name==='circle'||name==='rect')args.push(String(fill));
  const parts=args.concat(rgb).map(expr);
  total+=parts.reduce((s,p)=>s+p.length,0);ops.push([name,txt,...parts]);
  if(total>320||ops.length>32||ops.filter(a=>a[0]!=='dot').length>6)bad('Maximal 32 Befehle, 6 Formen und 320 Rechenschritte')
 }
 if(!ops.length)bad('Zeichenbefehl fehlt');
 const payload=JSON.stringify({mode:'led',ms,ops});
 if(new TextEncoder().encode(payload).length>4096)bad('Programm zu groß');
 return payload
}
if(!admin){
 $('codeTitle').textContent='LED-Modus';
 $('accessHelp').innerHTML='<p>Ein Befehl pro Zeile. Verwende <code>frame</code>, <code>m.width</code>, <code>m.height</code>, Variablen, + − * // % und abs(). Das Bild wird automatisch gelöscht und gesendet.</p><p><code>m.set_pixel(x, y, (r,g,b))</code><br>Auch set_pixel_line, set_pixel_circle, rect und set_text mit Mini-Schrift. Kreis und Rechteck erlauben fill=True. Pro Bild bis zu 32 Befehle, davon 6 Formen. return 16 bis 2000 für die Bilddauer in ms. 16 entspricht maximal 60 FPS. Keine Importe, Schleifen oder Zugriffe auf das Gerät.</p>';
 $('run').textContent='LED-Programm senden';
}
