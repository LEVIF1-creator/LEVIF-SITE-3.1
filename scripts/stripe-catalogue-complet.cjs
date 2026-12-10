// Generate full commercial staging inventory; no Stripe calls or checkout activation.
const fs=require('node:fs');
const systems=JSON.parse(fs.readFileSync('flux/metiers/systems.json','utf8'));
const base=JSON.parse(fs.readFileSync('docs/stripe-catalogue-preparation.json','utf8'));
const items=base.items.slice();
for(const [code,rows] of Object.entries(systems)) rows.forEach((row,i)=>{
 for(const variant of ['python','make']) items.push({sku:'flux-'+code.toLowerCase()+'-'+String(i+1).padStart(2,'0')+'-'+variant,group:'flux/metiers',code,variant,name:row.title,description:row.benefit,price:'49 €',price_status:'proposé',stripe_product:null,stripe_price:null,stripe_link:null,qualification:'pending'});
});
for(const [id,name] of [['clip-chaud','Clip à chaud'],['stock-programme','Stock programmé'],['serie-shorts','Série Shorts'],['campagne-express','Campagne express'],['stories-factory','STORIES FACTORY']]) items.push({sku:'yossy-'+id,group:'yossi/workflows',name,price:'49 €',price_status:'proposé',qualification:'pending',stripe_product:null,stripe_price:null,stripe_link:null});
if(new Set(items.map(x=>x.sku)).size!==items.length) throw Error('Duplicate SKU');
fs.writeFileSync(process.argv[2]||'stripe-catalogue-complet.json',JSON.stringify({...base,items},null,2),{flag:'wx'});
console.log(items.length+' unique SKUs');
