import { authorizeExport } from "./export-entitlement.mjs";

// Dependency-injected server handler; adapters must use trusted server storage and Stripe.
export function createExportHandler({authenticate,loadOffer,loadPurchase,renderExport}){
 return async function handle(request){
  if(request.method!=="POST") return {status:405};
  try{
   const buyer=await authenticate(request);
   if(!buyer?.id) return {status:401};
   const sku=request.body?.sku;
   if(typeof sku!=="string"||!/^FLUX-SITE-\d{3}$/.test(sku)) return {status:400};
   const offer=await loadOffer(sku);
   const purchase=await loadPurchase(buyer.id,sku);
   const decision=authorizeExport({session:purchase?.session,offer,ownerId:purchase?.ownerId,authenticatedOwnerId:buyer.id});
   if(!decision.ok) return {status:403};
   const html=await renderExport({sku,ownerId:buyer.id,customization:request.body?.customization});
   if(typeof html!=="string"||!html.length) return {status:503};
   return {status:200,headers:{"Content-Type":"text/html; charset=utf-8","Content-Disposition":'attachment; filename="'+sku+'.html"',"Cache-Control":"private, no-store","X-Content-Type-Options":"nosniff"},body:html};
  }catch{return {status:503};}
 };
}
