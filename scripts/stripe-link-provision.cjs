const fs=require('node:fs');
const crypto=require('node:crypto');
const [registry,qualification]=process.argv.slice(2);
const apply=process.argv.includes('--apply');
const state=JSON.parse(fs.readFileSync(registry));
const approved=JSON.parse(fs.readFileSync(qualification));
if(!Array.isArray(approved)||approved.some(x=>typeof x!=='string'))throw Error('Expected approved SKU array');
const key=process.env.STRIPE_SECRET_KEY;
if(apply&&!/^(rk|sk)_live_/.test(key||''))throw Error('Missing live credential');
const limit=Number(process.env.STRIPE_BATCH_SIZE||10);
if(!Number.isInteger(limit)||limit<1||limit>100)throw Error('Invalid batch size');
function save(){fs.writeFileSync(registry+'.tmp',JSON.stringify(state,null,2));fs.renameSync(registry+'.tmp',registry)}
async function api(method,path,body,token){
 const headers={Authorization:'Bearer '+key};
 if(body)headers['Content-Type']='application/x-www-form-urlencoded';
 if(token)headers['Idempotency-Key']=token;
 const r=await fetch('https://api.stripe.com/v1/'+path,{method,headers,body:body?new URLSearchParams(body):undefined,signal:AbortSignal.timeout(30000)});
 const j=await r.json();if(!r.ok)throw Error('Stripe '+r.status+' '+(j.error?.code||j.error?.type||'error'));return j;
}
async function main(){
 for(const sku of [...new Set(approved)].filter(s=>state[s]&&state[s].status!=='link_staged').slice(0,limit)){
 const x=state[sku];if(!apply){console.log('DRY RUN',sku);continue}
 const price=await api('GET','prices/'+encodeURIComponent(x.price_id));
 if(price.product!==x.product_id||!price.active||price.currency!=='eur')throw Error('Price mismatch '+sku);
 const product=await api('GET','products/'+encodeURIComponent(x.product_id));
 if(product.metadata?.sku!==sku)throw Error('Product mismatch '+sku);
 // Only independently qualified SKUs may have their product activated.
 if(!product.active)await api('POST','products/'+encodeURIComponent(x.product_id),{active:'true'});
 const token=crypto.createHash('sha256').update(sku+':'+x.price_id).digest('hex');
 if(!x.link_id){
 // Recover a previously created link even after the idempotency retention window.
 let cursor;const matches=[];
 do{
 const page=await api('GET','payment_links?limit=100'+(cursor?'&starting_after='+encodeURIComponent(cursor):''));
 for(const link of page.data)if(link.metadata?.levif_sku===sku)matches.push(link);
 cursor=page.has_more?page.data.at(-1)?.id:null;
 }while(cursor);
 if(matches.length>1)throw Error('Duplicate links '+sku);
 const link=matches[0]||await api('POST','payment_links',{'line_items[0][price]':x.price_id,'line_items[0][quantity]':'1','automatic_tax[enabled]':'false','metadata[levif_sku]':sku},'levif-link-'+token);
 x.link_id=link.id;x.url=link.url;x.status='link_pending_disable';save();
 }
 const link=await api('POST','payment_links/'+encodeURIComponent(x.link_id),{active:'false'});
 if(link.active!==false||link.metadata?.levif_sku!==sku)throw Error('Link mismatch '+sku);
 x.url=link.url;x.status='link_staged';save();console.log('LINK STAGED',sku);
 }
}
main().catch(e=>{console.error(e.message);process.exitCode=1});
