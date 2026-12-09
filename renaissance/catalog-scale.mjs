// Catalog shard index; input contains verified catalog metadata, never customer data.
export function buildIndex(products){
 const ids=new Set(),byTrade=new Map();
 for(const p of products){
 if(!p||typeof p.id!=='string'||!p.id.trim()||ids.has(p.id)||!Array.isArray(p.trades)||!p.trades.length||p.trades.some(t=>typeof t!=='string'||!t.trim()))throw Error('Invalid catalog entry');
 ids.add(p.id);
 for(const t of new Set(p.trades)){if(!byTrade.has(t))byTrade.set(t,[]);byTrade.get(t).push(p.id)}
 }
 return {count:ids.size,trades:byTrade};
}
export function checkoutReady(p){
 return !!p&&p.status==='READY'&&p.deliverablesVerified===true&&p.taxVerified===true&&p.termsVerified===true&&typeof p.stripePriceId==='string'&&/^price_[A-Za-z0-9]+$/.test(p.stripePriceId)&&Number.isSafeInteger(p.priceCents)&&p.priceCents>0;
}
