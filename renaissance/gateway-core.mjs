// Server-side only. Inject a distributed rate limiter before production.
export function createGateway({webhook,origin,limit,send=fetch}){
 if(!webhook||!origin||typeof limit!=='function')throw new Error('Missing server configuration');
 const target=new URL(webhook);if(target.protocol!=='https:'||!/^hook\.[a-z0-9.-]+\.make\.com$|^hook\.make\.com$/.test(target.hostname))throw new Error('Invalid webhook host');
 const reply=(status,message)=>new Response(JSON.stringify({message}),{status,headers:{'Content-Type':'application/json','Cache-Control':'no-store'}});
 return async(req,clientKey)=>{
 if(req.method!=='POST')return reply(405,'Method not allowed');
 if(req.headers.get('origin')!==origin)return reply(403,'Forbidden');
 if(!clientKey||!await limit(clientKey))return reply(429,'Too many requests');
 if(!/^application\/json(?:;|$)/i.test(req.headers.get('content-type')||''))return reply(415,'Unsupported media type');
 let raw='',size=0;try{const reader=req.body.getReader(),decoder=new TextDecoder();while(true){const {done,value}=await reader.read();if(done)break;size+=value.byteLength;if(size>16384){await reader.cancel();return reply(413,'Request too large')}raw+=decoder.decode(value,{stream:true})}raw+=decoder.decode()}catch{return reply(400,'Invalid body')}
 let input;try{input=JSON.parse(raw)}catch{return reply(400,'Invalid JSON')}
 if(!input||typeof input!=='object'||Array.isArray(input))return reply(400,'Invalid payload');
 const fields={nom:150,email:254,profil_demande:200,clarte_idee:200,ambiance:500,format:200,description:6000};const data={};
 for(const [key,max] of Object.entries(fields)){const v=input[key];if(v==null&&!['nom','email','description'].includes(key)){data[key]=null;continue}if(typeof v!=='string'||v.length>max)return reply(400,'Invalid field');data[key]=v.trim()}
 if(!data.nom||!data.description||!/^\S+@[^\s@]+\.[^\s@]+$/.test(data.email))return reply(400,'Required fields invalid');
 data.page='commande.html';data.source='site Carickat';
 try{const res=await send(target.href,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data),redirect:'error',signal:AbortSignal.timeout(10000)});return res.ok?reply(200,'Accepted'):reply(502,'Delivery unconfirmed')}catch{return reply(502,'Delivery unconfirmed')}
 };
}
