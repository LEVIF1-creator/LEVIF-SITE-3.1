export function qualifyLead(input){
 if(!input||typeof input!=='object'||Array.isArray(input))throw new Error('Invalid lead');
 const {source,external_id,branch,status}=input;
 if(typeof source!=='string'||!source.trim()||source.length>100||typeof external_id!=='string'||!external_id.trim()||external_id.length>200)throw new Error('Invalid identifier');
 if(!['CariCkat','FLUX','YOSSI','BEB'].includes(branch)||status!=='A_VALIDER')throw new Error('Invalid branch or status');
 return {source:source.trim(),external_id:external_id.trim(),branch,status,key:JSON.stringify([source.trim(),external_id.trim()])};
}
export function importLeads(rows,existingKeys=[]){
 if(!Array.isArray(rows)||!Array.isArray(existingKeys))throw new Error('Invalid batch');
 const seen=new Set(existingKeys),accepted=[],rejected=[];
 rows.forEach((row,index)=>{try{const lead=qualifyLead(row);if(seen.has(lead.key))throw new Error('Duplicate');seen.add(lead.key);accepted.push(lead)}catch(e){rejected.push({index,reason:e.message})}});
 return {accepted,rejected};
}
