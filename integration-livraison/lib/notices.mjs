import {createHmac,timingSafeEqual} from 'node:crypto';
const max=262144;
export const ack=(status,text)=>new Response(text,{status,headers:{'cache-control':'no-store','content-type':'text/plain; charset=utf-8'}});
const accepts=new Set(['checkout.session.completed','checkout.session.async_payment_succeeded']);
export async function readNotice(req,key,clock){
  const header=req.headers.get('stripe-signature')||'';
  if(header.length>2048)return null;
  const bits=header.split(',').map(p=>p.trim());
  const stamp=bits.filter(x=>/^t=[0-9]{1,12}$/.test(x)).map(x=>x.slice(2));
  if(stamp.length!==1||bits.filter(x=>x.startsWith('t=')).length!==1||Math.abs(clock()-Number(stamp[0]))>300)return null;
  const reader=req.body?.getReader();
  if(!reader)return null;
  const chunks=[];let size=0;
  while(true){const {done,value}=await reader.read();if(done)break;size+=value.length;
    if(size>max){await reader.cancel();return null;}chunks.push(Buffer.from(value));}
  const raw=Buffer.concat(chunks);
  const mac=createHmac('sha256',key).update(stamp[0]+'.').update(raw).digest();
  if(!bits.some(x=>/^v1=[a-f0-9]{64}$/.test(x)&&timingSafeEqual(mac,Buffer.from(x.slice(3),'hex'))))return null;
  try{return JSON.parse(raw.toString('utf8'));}catch{return null;}
}
export const isPaymentNotice=event=>accepts.has(event.type);
