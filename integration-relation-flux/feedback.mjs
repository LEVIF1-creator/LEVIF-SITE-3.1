import {randomBytes} from 'node:crypto';

const maxPhoto = 2_000_000;
const maxBody = maxPhoto + 30_000;
const fields = new Set(['comment','email','photo','product','website']);
const images = new Set(['image/jpeg','image/png','image/webp']);

class InputError extends Error {
  constructor(status, text){ super(text); this.status=status; }
}
const json = (status, data, extra={})=>new Response(JSON.stringify(data),{status,headers:{
  'content-type':'application/json; charset=utf-8','cache-control':'private, no-store',
  'x-content-type-options':'nosniff','referrer-policy':'no-referrer',...extra
}});
const error=(status,message,extra)=>json(status,{ok:false,error:message},extra);

function previewOrigin(origin) {
  try {
    const u=new URL(origin);
    return u.protocol==='https:' && !u.port && u.origin===origin && /^[a-z0-9][a-z0-9-]*\.vercel\.app$/.test(u.hostname);
  } catch { return false; }
}

async function parseBounded(req) {
  const size=req.headers.get('content-length');
  if (size!==null && (!/^\d{1,8}$/.test(size)||Number(size)>maxBody))throw new InputError(413,'Envoi trop volumineux.');
  const ct=req.headers.get('content-type')||'';
  if(ct.length>256||!/^multipart\/form-data\s*;\s*boundary=(?:"[0-9A-Za-z'()+_,./:=? -]{1,70}"|[0-9A-Za-z'()+_,./:=?-]{1,70})$/i.test(ct))
    throw new InputError(415,'Envoi de formulaire requis.');
  const reader=req.body?.getReader();
  if(!reader)throw new InputError(400,'Formulaire vide.');
  const chunks=[];let total=0;
  while(true){
    const {value,done}=await reader.read();
    if(done)break;
    total+=value.byteLength;
    if(total>maxBody){ await reader.cancel().catch(()=>{});throw new InputError(413,'Envoi trop volumineux.'); }
    chunks.push(Buffer.from(value));
  }
  try{
    return await new Response(Buffer.concat(chunks,total),{headers:{'content-type':ct}}).formData();
  }catch{throw new InputError(400,'Formulaire illisible.');}
}

function dimensions(w,h){
  return w>0&&h>0&&w<=12000&&h<=12000&&w*h<=30_000_000;
}
function jpeg(b){
  if(b.length<18||b[0]!==255||b[1]!==216||b[b.length-2]!==255||b[b.length-1]!==217)return false;
  let p=2, sizes=false;
  while(p+3<b.length){
    if(b[p++]!==255)return false;
    while(b[p]===255)p++;
    const marker=b[p++];
    if(p+2>b.length)return false;
    const size=b.readUInt16BE(p),end=p+size;
    if(size<2||end>b.length-2)return false;
    if([0xc0,0xc1,0xc2,0xc3,0xc5,0xc6,0xc7,0xc9,0xca,0xcb,0xcd,0xce,0xcf].includes(marker)){
      if(sizes||size<8||!dimensions(b.readUInt16BE(p+5),b.readUInt16BE(p+3)))return false;
      sizes=true;
    }
    if(marker===0xda)return sizes&&size>=6&&end<b.length-2;
    p=end;
  }
  return false;
}
function png(b){
  if(b.length<45||!b.subarray(0,8).equals(Buffer.from('89504e470d0a1a0a','hex'))||
    b.readUInt32BE(8)!==13||b.toString('ascii',12,16)!=='IHDR'||
    !dimensions(b.readUInt32BE(16),b.readUInt32BE(20)))return false;
  let data=false, p=8;
  while(p+12<=b.length){
    const len=b.readUInt32BE(p), type=b.toString('ascii',p+4,p+8);
    if(p+12+len>b.length)return false;
    if(type==='IDAT'&&len>0)data=true;
    if(type==='IEND')return data&&len===0&&p+12===b.length&&b.readUInt32BE(p+8)===0xae426082;
    p+=12+len;
  }
  return false;
}
function webp(b){
  if(b.length<25||b.toString('ascii',0,4)!=='RIFF'||b.readUInt32LE(4)!==b.length-8||b.toString('ascii',8,12)!=='WEBP')return false;
  let picture=false,p=12;
  while(p+8<=b.length){
    const type=b.toString('ascii',p,p+4),len=b.readUInt32LE(p+4),q=p+8;
    if(q+len+(len%2)>b.length||type==='ANIM'||type==='ANMF')return false;
    if(type==='VP8X'){
      if(len!==10||!dimensions(1+b.readUIntLE(q+4,3),1+b.readUIntLE(q+7,3)))return false;
    }
    if(type==='VP8 '||type==='VP8L'){
      if(picture)return false;
      if(type==='VP8 '&&(len<10||!b.subarray(q+3,q+6).equals(Buffer.from('9d012a','hex'))||
         !dimensions(b.readUInt16LE(q+6)&0x3fff,b.readUInt16LE(q+8)&0x3fff)))return false;
      if(type==='VP8L'){
        if(len<5||b[q]!==0x2f)return false;
        const sizes=b.readUInt32LE(q+1);
        if(!dimensions(1+(sizes&0x3fff),1+((sizes>>>14)&0x3fff)))return false;
      }
      picture=true;
    }
    p=q+len+(len%2);
  }
  return picture&&p===b.length;
}
function matchesImage(b,t){
  return t==='image/jpeg'?jpeg(b):t==='image/png'?png(b):t==='image/webp'?webp(b):false;
}
function singleText(form,k,limit){
  const value=form.get(k);
  if(value===null)return '';
  if(typeof value!=='string')throw new InputError(400,'Format de champ invalide.');
  const raw=value.trim();
  if([...raw].length>limit || /[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]/.test(raw))throw new InputError(400,'Longueur ou format de champ invalide.');
  return raw;
}
async function validated(form){
  const seen=new Set();
  for(const [k] of form){
    if(!fields.has(k)||seen.has(k))throw new InputError(400,'Champ inconnu ou répété.');
    seen.add(k);
  }
  if(singleText(form,'website',60))throw new InputError(400,'Formulaire refusé.');
  const comment=singleText(form,'comment',2000);
  if([...comment].length<20)throw new InputError(400,'Écris un commentaire d’au moins 20 caractères.');
  const email=singleText(form,'email',254);
  if(email&&!/^[^\s<>,;@]+@[^\s<>,;@]+\.[^\s<>,;@]+$/.test(email))throw new InputError(400,'Adresse e-mail invalide.');
  const product=singleText(form,'product',64);
  if(product&&!/^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(product))throw new InputError(400,'Référence de produit invalide.');
  const photo=form.get('photo');
  let attachment;
  if(photo!==null){
    if(typeof photo==='string')throw new InputError(400,'Image invalide.');
    if(photo.size>maxPhoto)throw new InputError(413,'Image trop volumineuse (2 Mo maximum).');
    if(photo.size>0){
      const type=photo.type;
      if(!images.has(type))throw new InputError(415,'Choisis une image JPEG, PNG ou WebP.');
      const bytes=Buffer.from(await photo.arrayBuffer());
      if(!matchesImage(bytes,type))throw new InputError(415,'Le contenu du fichier ne correspond pas à une image acceptée.');
      attachment={type,data:bytes.toString('base64')};
    }else if(photo.name)throw new InputError(400,'L’image choisie est vide.');
  }
  return {comment,...(email&&{email}),...(product&&{product}),...(attachment&&{attachment})};
}

export function createFeedback({enabled=false,environment,branch,origin,storage,clock=()=>new Date()}={}){
  const configured=enabled===true&&environment==='preview'&&branch==='recette-relation-flux'&&previewOrigin(origin)&&typeof storage?.write==='function';
  return async function feedback(req){
    if(!configured)return error(503,'Les retours en ligne ne sont pas ouverts.');
    if(req.method!=='POST')return error(405,'Méthode non autorisée.',{allow:'POST'});
    if(new URL(req.url).origin!==origin||req.headers.get('origin')!==origin||
      (req.headers.has('sec-fetch-site')&&req.headers.get('sec-fetch-site')!=='same-origin'))
      return error(403,'Origine non autorisée.');
    try{
      const data=await validated(await parseBounded(req));
      const reference='FLX-'+randomBytes(12).toString('hex').toUpperCase();
      await storage.write(reference,{version:1,receivedAt:clock().toISOString(),...data});
      return json(201,{ok:true,reference});
    }catch(e){
      if(e instanceof InputError)return error(e.status,e.message);
      return error(503,'Impossible d’enregistrer le retour. Réessaie plus tard.');
    }
  };
}
