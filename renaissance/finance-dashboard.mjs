import {paymentSummary} from './payment-core.mjs';
export function dashboard(projects){
 if(!Array.isArray(projects))throw new Error('Invalid projects');
 const branches=['CariCkat','FLUX','YOSSI','BEB'],keys=['total','credits','due','received','balance','overpayment','refunded'],empty=()=>Object.fromEntries(keys.map(k=>[k,0])),totals=empty(),byBranch=Object.fromEntries(branches.map(b=>[b,empty()])),seen=new Set();
 const rows=projects.map(p=>{if(!p||typeof p.id!=='string'||!p.id.trim()||seen.has(p.id)||!branches.includes(p.branch))throw new Error('Invalid project');seen.add(p.id);const s=paymentSummary(p.total,p.events);for(const k of keys){totals[k]+=s[k];byBranch[p.branch][k]+=s[k];if(!Number.isSafeInteger(totals[k]))throw new Error('Overflow')}return {id:p.id,branch:p.branch,...s}});
 return {totals,byBranch,rows};
}
