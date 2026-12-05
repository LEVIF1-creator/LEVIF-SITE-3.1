import {createHash} from 'node:crypto';
import {application,FROM} from './delivery.mjs';

export function setup(env=process.env, http=fetch) {
  const account=env.DELIVERY_STRIPE_ACCOUNT || '';
  const base=(input, pattern)=>{try {const u=new URL(input); return u.protocol==='https:'&&pattern.test(u.hostname)&&
    !u.port&&!u.username&&!u.password&&u.pathname==='/'&&!u.search&&!u.hash?u.origin:'';}catch{return '';}};
  const blob=base(env.DELIVERY_BLOB_ORIGIN,/^[a-z0-9-]+\.private\.blob\.vercel-storage\.com$/i);
  const redis=base(env.UPSTASH_REDIS_REST_URL,/^[a-z0-9-]+\.upstash\.io$/i);
  const origin=base(env.DELIVERY_SITE_ORIGIN,/^[a-z0-9-]+\.vercel\.app$/i);
  const config={enabled:env.VERCEL_ENV==='preview' && env.DELIVERY_TEST_ENABLED==='yes' && blob && redis && origin &&
      /^whsec_[a-zA-Z0-9_]{12,}$/.test(env.DELIVERY_WEBHOOK_SECRET||'') && /^rk_test_[a-zA-Z0-9]{12,}$/.test(env.DELIVERY_STRIPE_KEY||'') &&
      !!env.BLOB_READ_WRITE_TOKEN && !!env.UPSTASH_REDIS_REST_TOKEN && /^re_[a-zA-Z0-9_]{12,}$/.test(env.DELIVERY_RESEND_API_KEY||'') ? true : false,
    account, origin, testTo:env.DELIVERY_TEST_TO, secret:env.DELIVERY_WEBHOOK_SECRET,
    entry:{path:'pilot/levif-recette.zip',price:env.DELIVERY_PRICE_ID,link:env.DELIVERY_PAYMENT_LINK_ID,
      sha256:env.DELIVERY_ZIP_SHA256,amount:Number(env.DELIVERY_PRICE_CENTS)}};
  let bound=false;
  async function stripeGet(path) {
    const headers={authorization:'Bearer '+env.DELIVERY_STRIPE_KEY,'stripe-version':'2026-11-18.endive'};
    async function read(p){const r=await http('https://api.stripe.com/v1/'+p,{headers,redirect:'error',signal:AbortSignal.timeout(6000)});
      if(!r.ok)throw Error('Stripe unavailable');return r.json();}
    if(!bound){
      const a=await read('account');if(a.id!==account)throw Error('Wrong Stripe sandbox');bound=true;
    }
    return read(path);
  }
  async function redisCommand(...args){
    const r=await http(redis,{method:'POST',headers:{authorization:'Bearer '+env.UPSTASH_REDIS_REST_TOKEN,'content-type':'application/json'},
      body:JSON.stringify(args),redirect:'error',signal:AbortSignal.timeout(5000)});
    if(!r.ok)throw Error('State unavailable');
    const data=await r.json();if(data.error)throw Error('State unavailable');return data.result;
  }
  const state={
    async get(k){const r=await redisCommand('GET',k);return r==null?null:JSON.parse(r);},
    async put(k,v,ttl){if(await redisCommand('SET',k,JSON.stringify(v),...(ttl?['EX',ttl]:[]))!=='OK')throw Error('Write failed');},
    async reserve(k,v){return await redisCommand('SET',k,JSON.stringify(v),'NX')==='OK';}
  };
  return application({config,state,
    stripe:{session:sid=>stripeGet('checkout/sessions/'+sid+'?expand%5B%5D=line_items'),
      payment:pid=>stripeGet('payment_intents/'+pid+'?expand%5B%5D=latest_charge')},
    storage:{async read(path){
      const r=await http(blob+'/'+path,{headers:{authorization:'Bearer '+env.BLOB_READ_WRITE_TOKEN},redirect:'error',signal:AbortSignal.timeout(6000)});
      if(!r.ok||!r.body)throw Error('ZIP unavailable');
      const reader=r.body.getReader(), chunks=[];let size=0;
      // This Vercel pilot serves only a small archive. Larger packs need private
      // storage with a Vercel-authorized short download URL, not this proxy.
      while(true){const {done,value}=await reader.read();if(done)break;
        size+=value.length;if(size>3*1024*1024){await reader.cancel();throw Error('ZIP above pilot size');}
        chunks.push(Buffer.from(value));}
      const bytes=Buffer.concat(chunks);
      if(bytes.length<22||bytes.readUInt32LE(0)!==0x04034b50)throw Error('Not a ZIP');
      return {bytes,digest:createHash('sha256').update(bytes).digest('hex')};
    }},
    mailer:{async send(message, paymentId){
      if(message.from!==FROM || message.to!==config.testTo || !/^pi_[a-zA-Z0-9_]{2,125}$/.test(paymentId))
        throw Error('Wrong mail scope');
      const r=await http('https://api.resend.com/emails',{
        method:'POST',redirect:'error',signal:AbortSignal.timeout(8000),
        headers:{authorization:'Bearer '+env.DELIVERY_RESEND_API_KEY,'content-type':'application/json',
          'idempotency-key':'levif-delivery-test/'+account+'/'+paymentId},
        body:JSON.stringify({from:message.from,to:[message.to],reply_to:message.replyTo,subject:message.subject,text:message.text})
      });
      if(!r.ok)throw Error('Mail not accepted');
      const reply=await r.json();
      if(typeof reply.id!=='string'||!/^[a-zA-Z0-9_-]{9,100}$/.test(reply.id))throw Error('Mail status unavailable');
    }},log:msg=>console.warn(msg)});
}
