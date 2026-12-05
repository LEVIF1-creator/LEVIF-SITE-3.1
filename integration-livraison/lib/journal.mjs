import {put,head,list} from '@vercel/blob';
export function createJournal(token,origin,sdk={put,head,list}){
  const ttlDays=7;
  const bound=(row,path)=>{
    try{return row?.pathname===path&&new URL(row.url).origin===origin;}catch{return false;}
  };
  return {
    async write(path){
      try{
        const r=await sdk.put(path,'{}',{access:'private',token,ttlDays,addRandomSuffix:false,allowOverwrite:false,
          contentType:'application/json',cacheControlMaxAge:60,abortSignal:AbortSignal.timeout(6000)});
        if(!bound(r,path))throw Error('Journal hors périmètre');
      }catch(error){
        // Safe replay only when the exact immutable object is visible.
        try{const r=await sdk.head(path,{token,abortSignal:AbortSignal.timeout(6000)});if(bound(r,path)&&r.size===2)return;}catch{}
        throw error;
      }
    },
    async recent(prefix){
      const r=await sdk.list({prefix,limit:20,token,abortSignal:AbortSignal.timeout(6000)});
      return r.blobs.filter(x=>x.pathname.startsWith(prefix)&&bound(x,x.pathname))
        .sort((a,b)=>+new Date(b.uploadedAt)-+new Date(a.uploadedAt)).map(x=>x.pathname);
    }
  };
}
