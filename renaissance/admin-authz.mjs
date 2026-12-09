// Server-only authorization policy. Identity must come from a verified server session.
const grants=Object.freeze({owner:['read','write','finance','export'],operator:['read','write'],accountant:['read','finance','export'],viewer:['read']});
export function authorize(session,action,branch,now=Date.now()){
 if(!session||session.verified!==true||typeof session.subject!=='string'||!session.subject.trim()||!Number.isSafeInteger(session.expiresAt)||session.expiresAt<=now)return false;
 if(!['CariCkat','FLUX','YOSSI','BEB'].includes(branch)||!Object.hasOwn(grants,session.role)||!grants[session.role].includes(action))return false;
 return Array.isArray(session.branches)&&session.branches.includes(branch);
}
