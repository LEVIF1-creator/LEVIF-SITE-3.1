// Simulation ledger, not statutory accounting or invoice issuance.
export function paymentSummary(total,events=[]){
 if(!Number.isSafeInteger(total)||total<0||!Array.isArray(events))throw new Error('Invalid ledger');
 const seen=new Set();let credits=0,paid=0,refunded=0;
 for(const e of events){
 if(!e||typeof e.id!=='string'||!e.id.trim()||seen.has(e.id)||!Number.isSafeInteger(e.amount)||e.amount<=0)throw new Error('Invalid or duplicate event');
 seen.add(e.id);
 if(e.type==='credit')credits+=e.amount;
 else if(e.type==='payment')paid+=e.amount;
 else if(e.type==='refund')refunded+=e.amount;
 else throw new Error('Unknown event');
 if(![credits,paid,refunded].every(Number.isSafeInteger)||credits>total||refunded>paid)throw new Error('Inconsistent ledger');
 }
 const due=total-credits,received=paid-refunded,balance=due-received;
 return {total,credits,due,paid,refunded,received,balance:Math.max(0,balance),overpayment:Math.max(0,-balance),status:balance<0?'OVERPAID':balance===0?'SETTLED':received===0?'UNPAID':'PARTIAL'};
}
