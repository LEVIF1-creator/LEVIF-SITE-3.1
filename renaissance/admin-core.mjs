// Internal estimates only. No invoice issuance or personal data persistence.
export function estimate({hours,rateCents,materialsCents=0,expensesCents=0,marginBps=0,taxBps=0,depositBps=0}){
 for(const [k,v] of Object.entries({hours,rateCents,materialsCents,expensesCents,marginBps,taxBps,depositBps})) if(!Number.isFinite(v)||v<0||(k!=='hours'&&!Number.isSafeInteger(v))) throw new Error('Invalid '+k);
 if(marginBps>=10000||taxBps>10000||depositBps>10000) throw new Error('Invalid percentage');
 const labor=Math.round(hours*rateCents),cost=labor+materialsCents+expensesCents;
 const net=Math.ceil(cost*10000/(10000-marginBps)),tax=Math.round(net*taxBps/10000),total=net+tax,deposit=Math.round(total*depositBps/10000);
 if(![labor,cost,net,tax,total,deposit].every(Number.isSafeInteger)) throw new Error('Amount overflow');
 return {labor,cost,net,tax,total,deposit,balance:total-deposit,margin:net-cost};
}
export const projectTransitions=Object.freeze({draft:['quoted'],quoted:['accepted','declined'],accepted:['in_progress','cancelled'],in_progress:['review','cancelled'],review:['in_progress','delivered'],delivered:['closed'],closed:[],declined:[],cancelled:[]});
export function canTransition(from,to){return Object.hasOwn(projectTransitions,from)&&projectTransitions[from].includes(to)}
