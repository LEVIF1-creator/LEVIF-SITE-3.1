export function commercialDraft(q,{scope,validityDays,delivery,terms}){
 if(!q||q.status!=='DRAFT'||!Array.isArray(q.items)||!q.items.length)throw new Error('Invalid quote');
 for(const v of [scope,delivery,terms])if(typeof v!=='string'||!v.trim()||v.length>4000)throw new Error('Invalid commercial terms');
 if(!Number.isInteger(validityDays)||validityDays<1||validityDays>365)throw new Error('Invalid validity');
 const items=q.items.map(i=>{if(typeof i.label!=='string'||!Number.isSafeInteger(i.net)||i.net<0)throw new Error('Invalid item');return {description:i.label,net:i.net}});
 const net=items.reduce((s,i)=>s+i.net,0);
 if(![net,q.tax,q.total,q.deposit,q.balance].every(v=>Number.isSafeInteger(v)&&v>=0)||net!==q.net||net+q.tax!==q.total||q.deposit+q.balance!==q.total)throw new Error('Inconsistent totals');
 return {documentType:'QUOTE_PREVIEW',status:'NON_CONTRACTUEL',branch:q.branch,service:q.service,tier:q.tier,scope:scope.trim(),validityDays,delivery:delivery.trim(),terms:terms.trim(),items,net,tax:q.tax,total:q.total,deposit:q.deposit,balance:q.balance};
}
