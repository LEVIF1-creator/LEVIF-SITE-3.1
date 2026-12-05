import {createHash} from 'node:crypto';
import {direct} from './direct.mjs';
export function setupDirect(env=process.env,http=fetch){
  const base=(input,rx)=>{try {const u=new URL(input);return u.protocol==='https:'&&rx.test(u.hostname)&&!u.port&&!u.username&&!u.password&&u.pathname==='/'&&!u.search&&!u.hash?u.origin:'';}catch{return '';}};
  const blob=base(env.DELIVERY_BLOB_ORIGIN,/^[a-z0-9-]+\.private\.blob\.vercel-storage\.com$/i);
  const origin=base(env.DELIVERY_SITE_ORIGIN,/^[a-z0-9-]+\.vercel\.app$/i);
  const key=env.DELIVERY_STRIPE_KEY||'';
  const config={enabled:env.VERCEL_ENV==='preview'&&env.DELIVERY_TEST_ENABLED==='yes'&&!!blob&&!!origin&&
    /^rk_test_[A-Za-z0-9]{12,}$/.test(key)&&!!env.BLOB_READ_WRITE_TOKEN,
    account:env.DELIVERY_STRIPE_ACCOUNT,origin,price:env.DELIVERY_PRICE_ID,link:env.DELIVERY_PAYMENT_LINK_ID,
    sha256:env.DELIVERY_ZIP_SHA256,amount:Number(env.DELIVERY_PRICE_CENTS),
    cookieKey:createHash('sha256').update('LEVIF direct return only\0').update(key).digest('hex')};
  let bound=false;
  async function stripeGet(path){
    const headers={authorization:'Bearer '+key,'stripe-version':'2026-11-18.endive'};
    async function read(p){const r=await http('https://api.stripe.com/v1/'+p,{headers,redirect:'error',signal:AbortSignal.timeout(6000)});
      if(!r.ok)throw Error('Stripe unavailable');return r.json();}
    if(!bound){const a=await read('account');if(a.id!==config.account)throw Error('Compte inattendu');bound=true;}
    return read(path);
  }
  return direct({config,stripe:{link:p=>stripeGet('payment_links/'+p),
    session:s=>stripeGet('checkout/sessions/'+s+'?expand%5B%5D=line_items'),
    payment:p=>stripeGet('payment_intents/'+p+'?expand%5B%5D=latest_charge')},storage:{async read(){
      const r=await http(blob+'/pilot/levif-recette.zip',{headers:{authorization:'Bearer '+env.BLOB_READ_WRITE_TOKEN},redirect:'error',signal:AbortSignal.timeout(6000)});
      if(!r.ok||!r.body)throw Error('ZIP unavailable');
      const reader=r.body.getReader(), chunks=[];let size=0;
      while(true){const {done,value}=await reader.read();if(done)break;size+=value.length;
        if(size>3*1024*1024){await reader.cancel();throw Error('ZIP above pilot size');} chunks.push(Buffer.from(value));}
      const bytes=Buffer.concat(chunks);
      if(bytes.length<22||bytes.readUInt32LE(0)!==0x04034b50)throw Error('Not a ZIP');
      return {bytes,digest:createHash('sha256').update(bytes).digest('hex')};
  }}});
}
