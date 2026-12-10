const fs=require('node:fs');
const catalogue=JSON.parse(fs.readFileSync(process.argv[2],'utf8'));
const registry=JSON.parse(fs.readFileSync(process.argv[3],'utf8'));
const known=new Set(catalogue.items.map(x=>x.sku));
const used=new Set();
for(const [sku,entry] of Object.entries(registry)){
 if(!known.has(sku)) throw Error('Unknown SKU: '+sku);
 if(!entry || !/^price_/.test(entry.price_id||'') || !/^plink_/.test(entry.link_id||'')) throw Error('Missing Stripe identifiers: '+sku);
 const u=new URL(entry.url);
 if(u.origin!=='https://buy.stripe.com'||!/^\/[A-Za-z0-9_-]+\/?$/.test(u.pathname)||u.pathname.startsWith('/test_')||u.search||u.hash) throw Error('Invalid live link: '+sku);
 if(used.has(u.href)||used.has(entry.link_id)) throw Error('Duplicate link: '+sku);
 used.add(u.href);used.add(entry.link_id);
}
console.log(Object.keys(registry).length+' structurally valid links / '+known.size+' SKUs. Live API verification and delivery qualification still required.');
