import {createHash} from 'node:crypto';
import {direct} from './direct.mjs';
import {createJournal} from './journal.mjs';
import {maxBundle,parseBundle} from './bundle.mjs';

// The bundle itself is private to the store. Only its immutable digest is in source.
export const bundleHash='8ae8c10bd7f8f88890af171dae69f1f0ed7510e3b4b6f66c148e46508b964e31';
// Version relevée sur un événement Checkout réel de ce compte de recette.
export const stripeReadVersion='2026-02-25.clover';
export const bundlePath='/catalogue-direct-v1.levifpack';
export function setupDirect(env=process.env,http=fetch,hash=bundleHash,count=146){
  const base=(input,rx)=>{try {const u=new URL(input);return u.protocol==='https:'&&rx.test(u.hostname)&&!u.port&&!u.username&&!u.password&&u.pathname==='/'&&!u.search&&!u.hash?u.origin:'';}catch{return '';}};
  const blob=base(env.DELIVERY_BLOB_ORIGIN,/^[a-z0-9-]+\.private\.blob\.vercel-storage\.com$/i);
  const origin=base(env.DELIVERY_SITE_ORIGIN,/^[a-z0-9-]+\.vercel\.app$/i);
  const key=env.DELIVERY_STRIPE_KEY||'';
  const config={enabled:env.VERCEL_ENV==='preview'&&env.DELIVERY_TEST_ENABLED==='yes'&&!!blob&&!!origin&&
    /^rk_test_[A-Za-z0-9]{12,}$/.test(key)&&!!env.BLOB_READ_WRITE_TOKEN,
    account:env.DELIVERY_STRIPE_ACCOUNT,origin,webhookSecret:env.DELIVERY_WEBHOOK_SECRET,
    cookieKey:createHash('sha256').update('LEVIF direct return only\0').update(key).digest('hex')};
  let bound=false,pending;
  async function stripeGet(path){
    const headers={authorization:'Bearer '+key,'stripe-version':stripeReadVersion};
    async function read(p){const r=await http('https://api.stripe.com/v1/'+p,{headers,redirect:'error',signal:AbortSignal.timeout(6000)});
      if(!r.ok)throw Error('Stripe unavailable');return r.json();}
    if(!bound){const a=await read('account');if(a.id!==config.account)throw Error('Compte inattendu');bound=true;}
    return read(path);
  }
  async function fetchBundle(){
    const r=await http(blob+bundlePath,{headers:{authorization:'Bearer '+env.BLOB_READ_WRITE_TOKEN},redirect:'error',signal:AbortSignal.timeout(9000)});
    if(!r.ok||!r.body)throw Error('Coffre indisponible');
    const reader=r.body.getReader(), chunks=[];let size=0;
    while(true){const {done,value}=await reader.read();if(done)break;size+=value.length;
      if(size>maxBundle){await reader.cancel();throw Error('Coffre trop grand');} chunks.push(Buffer.from(value));}
    return parseBundle(Buffer.concat(chunks),hash,count);
  }
  const catalogue=()=>pending??=(fetchBundle().catch(err=>{pending=undefined;throw err;}));
  return direct({config,catalogue,journal:createJournal(env.BLOB_READ_WRITE_TOKEN,blob),stripe:{link:p=>stripeGet('payment_links/'+p),
    session:s=>stripeGet('checkout/sessions/'+s+'?expand%5B%5D=line_items'),
    payment:p=>stripeGet('payment_intents/'+p+'?expand%5B%5D=latest_charge')}});
}
