import {createFeedback} from './feedback.mjs';

export function privateBlobStorage(token,origin,load=()=>import('@vercel/blob')) {
  if(typeof token!=='string'||!/^vercel_blob_rw_[A-Za-z0-9_]{12,}$/.test(token))return undefined;
  try {
    const u=new URL(origin);
    const store=token.split('_')[3]?.toLowerCase();
    if(!store||u.origin!==origin||u.protocol!=='https:'||u.port||
      u.hostname!==store+'.private.blob.vercel-storage.com')return undefined;
  }catch{ return undefined; }
  return {async write(ref,entry) {
    if(!/^FLX-[A-F0-9]{24}$/.test(ref))throw new Error('Invalid internal reference');
    const {put}=await load();
    const pathname='feedback-preview/'+ref+'.json';
    const out=await put(pathname,JSON.stringify(entry),{access:'private',token,ttlDays:30,
      contentType:'application/json',allowOverwrite:false,addRandomSuffix:false,cacheControlMaxAge:60,
      abortSignal:AbortSignal.timeout(6000)});
    if(out.pathname!==pathname||new URL(out.url).origin!==origin)throw new Error('Unexpected storage destination');
  }};
}

export function setupFeedback(env=process.env){
  return createFeedback({
    enabled:env.FLUX_FEEDBACK_ENABLED==='yes',environment:env.VERCEL_ENV,
    branch:env.VERCEL_GIT_COMMIT_REF,origin:env.FLUX_FEEDBACK_PREVIEW_ORIGIN,
    storage:privateBlobStorage(env.FLUX_FEEDBACK_BLOB_TOKEN,env.FLUX_FEEDBACK_BLOB_ORIGIN)
  });
}

export default {fetch:setupFeedback()};
