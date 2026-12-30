// Small store-only ZIP. Never extract paths or run uploaded code.
const enc=new TextEncoder(), dec=new TextDecoder('utf-8',{fatal:true});
const bytes=s=>enc.encode(s), decode=s=>Uint8Array.from(atob(s),x=>x.charCodeAt(0));
const hex=a=>Array.from(new Uint8Array(a),v=>v.toString(16).padStart(2,'0')).join('');
const randomKey=(n=32)=>hex(crypto.getRandomValues(new Uint8Array(n)));
async function digest(s){return hex(await crypto.subtle.digest('SHA-256',bytes(s)))}
async function verifier(password,salt){
 const k=await crypto.subtle.importKey('raw',bytes(password),'PBKDF2',false,['deriveBits']);
 const value=await crypto.subtle.deriveBits({name:'PBKDF2',salt:bytes(salt),iterations:600000,hash:'SHA-256'},k,256);
 return digest(hex(value));
}
function crc(data){
 let n=-1;
 for(const v of data){n^=v; for(let b=0;b<8;b++)n=(n>>>1)^((n&1)?0xedb88320:0)}
 return (n^-1)>>>0;
}
function header(...fields){
 const buf=new Uint8Array(fields.reduce((n,f)=>n+(Array.isArray(f)?4:2),0));
 const d=new DataView(buf.buffer);let i=0;
 for(const f of fields) if(Array.isArray(f)){d.setUint32(i,f[0],true);i+=4}else{d.setUint16(i,f,true);i+=2}
 return buf;
}
function archive(files){
 const dir=[],parts=[],now=new Date(),date=(now.getFullYear()-1980)*512+(now.getMonth()+1)*32+now.getDate(),time=now.getHours()*2048+now.getMinutes()*32+(now.getSeconds()>>1);
 let start=0,len=0;
 for(const [path,content] of Object.entries(files)){
  const name=bytes(path),d=typeof content==='string'?bytes(content):content;
  const meta=[20,2048,0,time,date,[crc(d)],[d.length],[d.length],name.length,0];
  const local=header([0x04034b50],...meta),central=header([0x02014b50],0x314,...meta,0,0,0,[0x81800000],[start]);
  parts.push(local,name,d);dir.push(central,name);
  start+=local.length+name.length+d.length;len+=central.length+name.length;
 }
 const n=dir.length/2;
 return new Blob([...parts,...dir,header([0x06054b50],0,0,n,n,[len],[start],0)],{type:'application/zip'});
}
function readZip(buf){
 const view=new DataView(buf),u32=i=>view.getUint32(i,true),u16=i=>view.getUint16(i,true);
 for(let i=0;i+30<=buf.byteLength && u32(i)===0x04034b50;){
  const n=u16(i+26),a=i+30+n+u16(i+28),size=u32(i+18);
  if(u16(i+8)!==0||u16(i+6)&9||a+size>buf.byteLength)break;
  if(dec.decode(new Uint8Array(buf,i+30,n))==='Privat/device.json'&&size<16384){
   const data=new Uint8Array(buf,a,size);
   if(crc(data)===u32(i+14))return JSON.parse(dec.decode(data));
   break;
  }
  i=a+size;
 }
 throw Error('Bitte das unveränderte ZIP aus dem Assistenten oder Privat/device.json verwenden.');
}
async function gzip(data){
 const output=new Blob([data]).stream().pipeThrough(new CompressionStream('gzip'));
 return new Uint8Array(await new Response(output).arrayBuffer());
}

