import {createHash} from 'node:crypto';
export const maxBundle=8*1024*1024;
const sha=bytes=>createHash('sha256').update(bytes).digest('hex');
const skuRx=/^(flux|yossi)-(outil|site)-[a-z0-9-]{1,100}$/;
export function parseBundle(buf,hash,count=146){
  if(!Buffer.isBuffer(buf)||buf.length<13||buf.length>maxBundle||
     buf.toString('ascii',0,8)!=='LEVIFPK1'||sha(buf)!==hash) throw Error('Coffre invalide');
  const end=buf.readUInt32BE(8)+12;
  if(end>buf.length||end>128*1024)throw Error('Index invalide');
  const rows=JSON.parse(buf.toString('utf8',12,end));
  if(!Array.isArray(rows)||rows.length!==count)throw Error('Inventaire invalide');
  const skus=new Map(), links=new Map(), prices=new Set();
  let pos=end;
  for(const entry of rows){
    if(!entry||!skuRx.test(entry.sku)||entry.sku==='flux-outil-f29'||skus.has(entry.sku)||
      !/^price_[A-Za-z0-9_]{5,128}$/.test(entry.price)||prices.has(entry.price)||
      !/^plink_[A-Za-z0-9_]{5,128}$/.test(entry.link)||links.has(entry.link)||
      !Number.isSafeInteger(entry.amount)||entry.amount<1||typeof entry.provisional!=='boolean'||
      !Number.isSafeInteger(entry.offset)||entry.offset!==pos-end||!Number.isSafeInteger(entry.length)||
      entry.length<22||entry.length>3*1024*1024||pos+entry.length>buf.length||
      !/^[a-f0-9]{64}$/.test(entry.sha256)||buf.readUInt32LE(pos)!==0x04034b50) throw Error('Référence invalide');
    const safe=Object.freeze({...entry});
    skus.set(safe.sku,safe);links.set(safe.link,safe);prices.add(safe.price);pos+=safe.length;
  }
  if(pos!==buf.length)throw Error('Octets non indexés');
  return {
    sku:key=>skus.get(key),
    link:key=>links.get(key),
    read(entry){
      const p=skus.get(entry?.sku);
      if(!p||p!==entry)throw Error('Référence inconnue');
      const start=end+p.offset, bytes=buf.subarray(start,start+p.length);
      if(sha(bytes)!==p.sha256)throw Error('ZIP altéré');
      return {bytes,digest:p.sha256};
    }
  };
}
