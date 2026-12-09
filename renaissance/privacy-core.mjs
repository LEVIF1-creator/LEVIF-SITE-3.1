// Proposed server-side privacy workflow; no automatic deletion.
export function retentionReview(records,now,policy){
 if(!Array.isArray(records)||!Number.isSafeInteger(now)||!policy)throw Error('Invalid input');
 return records.map(r=>{
 if(!r||typeof r.id!=='string'||!r.id.trim()||!Number.isSafeInteger(r.lastActivity)||r.lastActivity<0||r.lastActivity>now||!Object.hasOwn(policy,r.category))throw Error('Invalid record');
 const days=policy[r.category];if(!Number.isSafeInteger(days)||days<1||days>36500)throw Error('Invalid policy');
 return {id:r.id,status:r.legalHold===true?'HOLD':r.legalHold!==false?'REVIEW_REQUIRED':now-r.lastActivity>=days*86400000?'REVIEW_EXPIRY':'KEEP'};
 });
}
