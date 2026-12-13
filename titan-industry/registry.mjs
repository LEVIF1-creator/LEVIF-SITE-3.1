export const normalize = s=>s.normalize("NFKD").replace(/\p{M}/gu,"").toLowerCase().replace(/[^a-z0-9]+/g," ").trim();
export class Registry {
 constructor(baseline) {
  this.keys=new Map(); this.codes=new Set();
  for(const x of baseline.jobs) this.add("job",x.code,x.name);
  for(const x of baseline.sites) this.add("web",x.slug,x.name);
 }
 add(kind,code,name) {
  if(!["job","web"].includes(kind)||typeof code!=="string"||!code.trim()||typeof name!=="string"||!normalize(name)) throw Error("Invalid record");
  const key=kind+":"+normalize(name), id=kind+":"+code.trim().toLowerCase();
  if(this.keys.has(key)||this.codes.has(id)) throw Error("Duplicate: "+id);
  this.keys.set(key,id);this.codes.add(id);return id;
 }
 plan(kind,code,name,variants) {
  if(!Array.isArray(variants)||!variants.length||variants.some(v=>typeof v!=="string"||!normalize(v))||new Set(variants.map(normalize)).size!==variants.length) throw Error("Invalid variants");
  const id=this.add(kind,code,name);
  return variants.map(v=>({id:id+":"+normalize(v).replace(/ /g,"-"),name,variant:v,status:"planned"}));
 }
}
