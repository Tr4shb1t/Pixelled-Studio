/* Run with node tests/theme.cjs. Executes the built JS with a minimal DOM stub. */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const html = fs.readFileSync(path.join(__dirname,'../web/studio.html'),'utf8');
const scripts = Array.from(html.matchAll(/<script>([\s\S]*?)<\/script>/g), m=>m[1]);
const noop = ()=>{};
function el(){
  return {
    value:'',selectionStart:0,selectionEnd:0,selectionDirection:'none',
    clientHeight:370,scrollTop:0,scrollLeft:0,focus:noop,click:noop,
    setSelectionRange(a,b=a,dir='none'){
      assert.ok(0<=a && a<=b && b<=this.value.length);
      this.selectionStart=a;this.selectionEnd=b;this.selectionDirection=dir
    },
    setRangeText(value,a,b){this.value=this.value.slice(0,a)+value+this.value.slice(b)},
    close:noop,showModal:noop,children:[],style:{},dataset:{},classList:{add:noop,remove:noop,toggle:noop},
    getContext:()=>({beginPath:noop,fill:noop,arc:noop,clearRect:noop}),
    setAttribute(k,v){this[k]=v},append(x){this.children.push(x)}
  };
}
function start(saved, blocked=false, fetch=null){
  const elements={}, root=el(), media={matches:false,addEventListener(k,f){this.change=f}};
  for(const match of html.matchAll(/id="(\w+)"/g))elements[match[1]]=el();
  for(const [k,v] of Object.entries({mode:'text',text:'PIXEL',font:'classic',level:'12',color:'#ff6633',ms:'70'}))
    elements[k].value=v;
  root.dataset.admin=fetch?'1':'0';
  elements.source.value=html.match(/<textarea id="source"[^>]*>([\s\S]*?)<\/textarea>/)[1];
  const storage=new Map([['pixelled.studio.theme',saved]]);
  const context=vm.createContext({
    window:{matchMedia:()=>media}, location:{protocol:fetch?'http:':'file:'},fetch,AbortController,setInterval:noop, TextEncoder,clearInterval,clearTimeout,setTimeout,
    document:{documentElement:root,getElementById:k=>elements[k],createElement:el,querySelectorAll:()=>[]},
    localStorage:{
      getItem(k){if(blocked)throw Error('disabled');return storage.get(k)},
      setItem(k,v){if(blocked)throw Error('disabled');storage.set(k,v)}
    }
  });
  scripts.forEach(script=>vm.runInContext(script,context));
  return {
    elements,media,theme:()=>root.dataset.theme,read:()=>storage.get('pixelled.studio.theme'),
    eval:code=>vm.runInContext(code,context),
    choose(v){elements.theme.value=v; elements.theme.onchange()}
  };
}
const t=start();
assert.equal(t.theme(),'dark');
const original=t.eval("pixels.join('')");
assert.equal(original.length,3072);
t.elements.wipe.onclick();
t.choose('light');
assert.equal(t.theme(),'light');
assert.equal(t.eval('pixels.every(p=>p==="000000")'),true);
t.elements.undo.onclick();
assert.equal(t.eval("pixels.join('')"),original);
assert.equal(start(t.read()).theme(),'light');
t.choose('system');
assert.equal(t.theme(),'light');
t.media.matches=true;
t.media.change();
assert.equal(t.theme(),'dark');
t.choose('light');
t.media.change();
assert.equal(t.theme(),'light');
t.eval("selectTab('text')");
t.elements.text.value='Hällö';
t.elements.font.value='mini';
const frame=t.eval("textData().out.join('')");
t.choose('dark');
assert.equal(t.eval("textData().out.join('')"),frame);
assert.equal(t.elements.level.value,'12');
assert.equal(t.elements.color.value,'#ff6633');
assert.equal(start('invalid').theme(),'dark');
const offline=start(null,true);
offline.choose('light');
assert.equal(offline.theme(),'light');
console.log('OK: dark, light, system changes, saved preference, blocked storage, undo and pixel data');
assert.equal(t.elements.level.max,'12');
t.elements.ceiling.value='255';
t.elements.limitForm.onsubmit({preventDefault:noop});
assert.equal(t.elements.level.max,'255');
assert.equal(t.elements.level.value,'12');
t.elements.level.value='72';
t.elements.level.oninput();
t.elements.ceiling.value='32';
t.elements.limitForm.onsubmit({preventDefault:noop});
assert.equal(t.elements.level.value,'32');
assert.equal(t.eval("textData().out.join('')"),frame);
console.log('OK: manual limit, current slider value, unchanged scene');
t.eval("selectTab('code')");
const ed=t.elements.source;
assert.match(ed.value,/def draw/);
function key(key,opts={},handled=true){
  let prevented=false;
  ed.onkeydown({key,...opts,preventDefault(){prevented=true}});
  assert.equal(prevented,handled);
}
function input(s,a=s.length,b=a,dir='none'){
  ed.onbeforeinput({inputType:'insertText'});
  ed.value=s;ed.setSelectionRange(a,b,dir);ed.oninput()
}
const ctrl={ctrlKey:true},shift={shiftKey:true},alt={altKey:true};
input('if x:  # OK');key('Enter');key('Tab');assert.equal(ed.value,'if x:  # OK\n        ');
key('Backspace');assert.equal(ed.value,'if x:  # OK\n    ');
input('  a');key('Tab');assert.equal(ed.value,'  a ');
input("    x = '#:'");key('Enter');assert.equal(ed.value,"    x = '#:'\n    ");
input('  x = [');key('Enter');assert.equal(ed.value,'  x = [\n      ');
input('a\nb\nc',0,4,'backward');
key('Tab');assert.equal(ed.value,'    a\n    b\nc');
assert.equal(ed.selectionDirection,'backward');assert.equal(ed.selectionEnd,12);
key('Tab',shift);assert.equal(ed.value,'a\nb\nc');
key('ö',ctrl);assert.equal(ed.value,'# a\n# b\nc');key('/',{metaKey:true});assert.equal(ed.value,'a\nb\nc');
key('ArrowDown',alt);assert.equal(ed.value,'c\na\nb');
key('ArrowUp',alt);assert.equal(ed.value,'a\nb\nc');
key('d',ctrl);assert.equal(ed.value,'a\nb\na\nb\nc');
key('z',ctrl);assert.equal(ed.value,'a\nb\nc');key('y',ctrl);assert.equal(ed.value,'a\nb\na\nb\nc');
key('Escape',{},false);key('Tab',{},false);
input('\tfoo\n   b',1,9);key('Tab',shift);assert.equal(ed.value,'foo\nb');
input('ä'.repeat(2049));assert.equal(t.elements.bytes.className,'bad');
assert.equal(t.elements.bytes.textContent,'4098 / 4096 B');
console.log('OK: editor shortcuts, selection, auto-indent, history and UTF-8 bytes');
async function checkAdmin(){
  const mcp={enabled:false,tools:['panel_status'],key_id:''};
  const page=start(null,false,async (path,options)=>{
    let reply={mcp,limit:12,brightness:7,applied:7,mcp_url:'http://127.0.0.1/mcp',free:12345};
    if(path==='/admin/mcp'){
      const change=JSON.parse(options.body);
      assert.deepEqual(change,{enabled:true,tools:['panel_status'],rotate:false});
      mcp.enabled=true;mcp.key_id='abcdef'
    }else if(path==='/local/mcp-key')reply={token:'dummy'};
    else if(path==='/local/mcp-test')reply={protocol:'2025-11-25',names:mcp.tools};
    else assert.equal(path,'/api/status');
    return {ok:true,json:async()=>reply}
  });
  await new Promise(setImmediate);
  const el=page.elements;
  page.eval("selectTab('mcp')");
  assert.equal(el.mcpState.textContent,'Aus');assert.equal(el.mcpTest.disabled,true);
  el.mcpEnabled.checked=true;el.mcpEnabled.onchange();await el.mcpSave.onclick();
  assert.equal(el.mcpState.textContent,'Aktiv');assert.equal(el.mcpTest.disabled,false);
  await el.mcpTest.onclick();assert.match(el.mcpNotice.textContent,/panel_status/);
  await el.mcpAccess.onclick();assert.deepEqual(JSON.parse(el.connectionJSON.value),
     {pixelled:{url:'http://127.0.0.1/mcp',headers:{Authorization:'Bearer dummy'}}});
  page.eval("selectTab('code')");assert.equal(el.connectionJSON.value,'');
  console.log('OK: admin controls, status-only setup, connection test and Strata configuration')
}
checkAdmin().catch(e=>{console.error(e);process.exitCode=1});
