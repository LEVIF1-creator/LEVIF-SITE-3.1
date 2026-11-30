import {estimate} from './admin-core.mjs';
export const catalog=Object.freeze({
 CariCkat:Object.freeze(['Portrait','Caricature','Mascotte','Enseigne','Fresque','Illustration','Vitrine','Relief LED']),
 FLUX:Object.freeze(['Site web','Automatisation Python','Automatisation Make','Installation','Personnalisation','Maintenance']),
 YOSSI:Object.freeze(['Identité visuelle','Animation','Production audiovisuelle'])
});
export function prepareQuote({branch,service,tier,lines,taxBps,depositBps}){
 if(!Object.hasOwn(catalog,branch)||!catalog[branch].includes(service)||!['Essentiel','Signature','Prestige'].includes(tier))throw new Error('Invalid offer');
 if(!Array.isArray(lines)||!lines.length||lines.length>100||!Number.isSafeInteger(taxBps)||!Number.isSafeInteger(depositBps))throw new Error('Invalid quote');
 const items=lines.map(l=>{if(typeof l.label!=='string'||!l.label.trim()||l.label.length>200)throw new Error('Invalid label');return {label:l.label.trim(),...estimate({...l,taxBps:0,depositBps:0})}});
 const net=items.reduce((a,l)=>a+l.net,0);
 if(!Number.isSafeInteger(net)||taxBps<0||taxBps>10000||depositBps<0||depositBps>10000)throw new Error('Invalid totals');
 const tax=Math.round(net*taxBps/10000),total=net+tax,deposit=Math.round(total*depositBps/10000);
 if(![tax,total,deposit].every(Number.isSafeInteger))throw new Error('Overflow');
 return {status:'DRAFT',branch,service,tier,items,net,tax,total,deposit,balance:total-deposit};
}
