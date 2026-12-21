// Operator-side transfer only. No public API, no automatic cloud activation.
import {createHash} from 'node:crypto';
import {readFile,lstat,realpath,mkdir,writeFile,link,unlink} from 'node:fs/promises';
import {resolve,join} from 'node:path';
import {spawnSync} from 'node:child_process';
import {fileURLToPath,pathToFileURL} from 'node:url';
const MAX=100_000_000;
const sha=b=>createHash('sha256').update(b).digest('hex');
const validKey=x=>typeof x==='string'&&/^[a-f0-9]{64}$/.test(x);
export function credentials(env){
  const store=env.FLUX_BLOB_STORE_ID?.replace(/^store_/,'');
  const token=env.FLUX_BLOB_TRANSFER_TOKEN;
  // Static SDK tokens identify their store. Unknown formats fail closed.
  if(!store||!/^[A-Za-z0-9]+$/.test(store)||typeof token!=='string'||!token.startsWith('vercel_blob_rw_'+store+'_')||token.length<=('vercel_blob_rw_'+store+'_').length)
    throw Error('dedicated private store credential required');
  return {store,token};
}
function verifyMeta(meta,store,key){
  const url=new URL(meta.url);
  if(url.protocol!=='https:'||url.hostname!==store.toLowerCase()+'.private.blob.vercel-storage.com'||url.username||url.password||url.port||url.search||url.hash||url.pathname!=='/'+key||meta.pathname!==key)
    throw Error('unexpected private object');
}
async function remoteDigest(result,store,key,size){
  if(result.statusCode!==200||!result.stream)throw Error('invalid remote response');
  verifyMeta(result.blob,store,key);
  const h=createHash('sha256');let n=0;
  for await(const chunk of result.stream){
    n+=chunk.byteLength;
    if(n>size||n>MAX)throw Error('remote size mismatch');
    h.update(chunk);
  }
  if(n!==size)throw Error('remote size mismatch');
  return h.digest('hex');
}
export async function verifyStored(item,store,token,blob){
  if(!validKey(item.sha256)||item.object_key!=='objects/'+item.sha256+'.zip'||!Number.isSafeInteger(item.bytes)||item.bytes<=0||item.bytes>MAX)throw Error('invalid object');
  const key='flux-titan/'+item.object_key;
  const remote=await blob.get(key,{access:'private',token,useCache:false});
  if(!remote||await remoteDigest(remote,store,key,item.bytes)!==item.sha256)throw Error('remote archive unverified');
  return key;
}
export async function transferOne(item,bytes,store,token,blob){
  if(!validKey(item.sha256)||item.object_key!=='objects/'+item.sha256+'.zip'||item.status!=='ready'||!Buffer.isBuffer(bytes)||bytes.length!==item.bytes||bytes.length>MAX||sha(bytes)!==item.sha256)throw Error('local archive changed');
  const key='flux-titan/'+item.object_key;
  const opts={access:'private',token,useCache:false};
  let remote=await blob.get(key,opts);
  if(remote){
    if(await remoteDigest(remote,store,key,bytes.length)!==item.sha256)throw Error('remote conflict');
    return 'already_verified';
  }
  try{
    const meta=await blob.put(key,bytes,{access:'private',token,addRandomSuffix:false,allowOverwrite:false,contentType:'application/zip',multipart:bytes.length>5_000_000});
    verifyMeta(meta,store,key);
  }catch{
    // A concurrent writer or interrupted upload may have succeeded. Never overwrite.
    remote=await blob.get(key,opts);
    if(!remote||await remoteDigest(remote,store,key,bytes.length)!==item.sha256)throw Error('upload unverified');
    return 'already_verified';
  }
  remote=await blob.get(key,opts);
  if(!remote||await remoteDigest(remote,store,key,bytes.length)!==item.sha256)throw Error('upload unverified');
  return 'uploaded_verified';
}
async function safeFile(path){
  const s=await lstat(path);
  if(!s.isFile()||s.isSymbolicLink()||await realpath(path)!==path||s.size>MAX)throw Error('invalid local file');
  return readFile(path);
}
export function selectBatch(items,done,maxItems,maxBytes){
  const seen=new Set(),selected=[];let total=0;
  for(const x of items){
    if(x.status!=='ready'||!validKey(x.sha256)||seen.has(x.sha256)||done.has(x.sha256))continue;
    seen.add(x.sha256);
    if(!Number.isSafeInteger(x.bytes)||x.bytes<=0||x.bytes>MAX||x.bytes>maxBytes-total)continue;
    if(selected.length>=maxItems)break;
    selected.push(x);total+=x.bytes;
  }
  return selected;
}
async function main(){
  const args=process.argv.slice(2);
  if(![1,2].includes(args.length)||(args.length===2&&args[1]!=='--apply'))throw Error('usage: node transfer_blobs.mjs TITAN-DATA [--apply]');
  const state=resolve(args[0]);
  const python=process.env.FLUX_PYTHON_EXECUTABLE||(process.platform==='win32'?'py':'python3');
  const pyArgs=process.platform==='win32'&&!process.env.FLUX_PYTHON_EXECUTABLE?['-3.12']:[];
  const proc=spawnSync(python,[...pyArgs,fileURLToPath(new URL('./plan_blob_transfer.py',import.meta.url)),state],{encoding:'utf8',timeout:300000,maxBuffer:32_000_000,windowsHide:true});
  if(proc.status!==0)throw Error('local plan refused');
  const plan=JSON.parse(proc.stdout);
  const apply=args[1]==='--apply';
  const report={schema:1,applied:apply,counts:plan.counts,commercial_release:false,payment_activation:false,items:[]};
  if(!apply){console.log(JSON.stringify(report));return;}
  if(process.env.FLUX_BLOB_TRANSFER_ENABLED!=='true')throw Error('transfer not authorized');
  const {store,token}=credentials(process.env);
  const maxItems=Number(process.env.FLUX_BLOB_MAX_ITEMS||'10'),maxBytes=Number(process.env.FLUX_BLOB_MAX_BYTES||'100000000');
  if(!Number.isSafeInteger(maxItems)||maxItems<1||maxItems>50||!Number.isSafeInteger(maxBytes)||maxBytes<1||maxBytes>500_000_000)throw Error('invalid transfer budget');
  const receipts=join(state,'blob-transfer-receipts');
  await mkdir(receipts,{recursive:true});
  if(await realpath(receipts)!==receipts)throw Error('redirected receipts');
  const dir=join(receipts,store);
  await mkdir(dir,{recursive:true});
  if(await realpath(dir)!==dir)throw Error('redirected store receipts');
  const done=new Set();
  for(const item of plan.items){
    if(item.status!=='ready')continue;
    try{
      const r=JSON.parse(await safeFile(join(dir,item.sha256+'.json')));
      if(r.schema===1&&r.store===store&&r.sha256===item.sha256&&r.bytes===item.bytes&&r.verified===true)done.add(item.sha256);
      else throw Error('invalid receipt');
    }catch(e){if(e.code!=='ENOENT')throw e;}
  }
  const selected=selectBatch(plan.items,done,maxItems,maxBytes);
  report.previously_verified=done.size;
  report.selected=selected.length;
  const blob=selected.length?await import('@vercel/blob'):null;
  for(const item of selected){
    try{
      const bytes=await safeFile(join(state,'commerce-staging',item.object_key));
      const status=await transferOne(item,bytes,store,token,blob);
      const path=join(dir,item.sha256+'.json');
      const temp=path+'.'+process.pid+'.tmp';
      try{
        await writeFile(temp,JSON.stringify({schema:1,store,sha256:item.sha256,bytes:item.bytes,verified:true,verified_at:new Date().toISOString()}),{flag:'wx',mode:0o600});
        try{await link(temp,path);}catch(e){if(e.code!=='EEXIST')throw e;}
      }finally{await unlink(temp).catch(()=>{});}
      report.items.push({sha256:item.sha256,status});
    }catch{
      report.items.push({sha256:item.sha256,status:'deferred_or_conflict'});
      // Stop after a failed transfer to avoid repeated costs and preserve originals.
      process.exitCode=1;break;
    }
  }
  console.log(JSON.stringify(report));
}
if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href)main().catch(()=>{console.error('Private transfer refused or deferred. No payment activated.');process.exitCode=1;});
