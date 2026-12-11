const fs=require('node:fs');
const crypto=require('node:crypto');
const [catalogue,registry]=process.argv.slice(2);
const apply=process.argv.includes('--apply');
const items=JSON.parse(fs.readFileSync(catalogue)).items;
const state=fs.existsSync(registry)?JSON.parse(fs.readFileSync(registry)):{};
const key=process.env.STRIPE_SECRET_KEY;
const limit=Number(process.env.STRIPE_BATCH_SIZE||10);
if(!Number.isInteger(limit)||limit<1||limit>100)throw Error('Invalid batch size');
if(apply&&!/^(rk|sk)_live_/.test(key||''))throw Error('Missing live Stripe credential');
const pending=items.filter(x=>!state[x.sku]).slice(0,limit);
function save(){fs.writeFileSync(registry+'.tmp',JSON.stringify(state,null,2));fs.renameSync(registry+'.tmp',registry)}
async function api(method,path,body,idempotency){
 const headers={Authorization:'Bearer '+key};
 if(body)headers['Content-Type']='application/x-www-form-urlencoded';
 if(idempotency)headers['Idempotency-Key']=idempotency;
 const r=await fetch('https://api.stripe.com/v1/'+path,{method,headers,body:body?new URLSearchParams(body):undefined,signal:AbortSignal.timeout(30000)});
 const j=await r.json();
 if(r.status===404&&method==='GET')return null;
 if(!r.ok)throw Error('Stripe '+r.status+' '+(j.error?.code||j.error?.type||'error'));
 return j;
}
async function main(){
 for(const x of pending){
 const raw=String(x.price).trim().replace(/\s*€\s*$/,'').replace(',','.');
 if(!/^\d+(\.\d{1,2})?$/.test(raw))throw Error('Invalid price '+x.sku);
 const cents=Math.round(Number(raw)*100);
 if(!apply){console.log('DRY RUN',x.sku,cents);continue}
 // Stage only; no public payment link is opened by this script.
 const id='levif_'+x.sku.replace(/[^a-zA-Z0-9_-]/g,'_');
 const token=crypto.createHash('sha256').update(x.sku+':'+cents).digest('hex');
 let p=await api('GET','products/'+encodeURIComponent(id));
 if(!p)p=await api('POST','products',{id,name:(x.group.startsWith('yossi')?'YOSSY — ':'FLUX — ')+x.name+(x.variant?' — '+x.variant:''),active:'false','metadata[sku]':x.sku,'default_price_data[currency]':'eur','default_price_data[unit_amount]':String(cents)},'levif-product-'+token);
 if(p.metadata?.sku!==x.sku||p.active!==false||!p.default_price)throw Error('Product mismatch '+x.sku);
 const price=await api('GET','prices/'+p.default_price);
 if(price.currency!=='eur'||price.unit_amount!==cents)throw Error('Price mismatch '+x.sku);
 state[x.sku]={product_id:p.id,price_id:price.id,status:'staged',link_id:null,url:null};save();
 console.log('STAGED',x.sku);
 }
}
main().catch(e=>{console.error(e.message);process.exitCode=1});
