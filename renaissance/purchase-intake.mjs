// Stripe event intake. verifyEvent must validate the signature against the raw body.
export function createPurchaseIntake({verifyEvent,resolvePurchase,storeAtomic}){
 return async function intake({rawBody,signature}){
  let event;
  try{event=await verifyEvent(rawBody,signature);}catch{return {status:400};}
  if(!event?.id||event.livemode!==true)return {status:400};
  if(!["checkout.session.completed","checkout.session.async_payment_succeeded"].includes(event.type))return {status:200,ignored:true};
  try{
   const purchase=await resolvePurchase(event.data?.object?.id);
   if(!purchase?.ownerId||!purchase.sku||purchase.session?.livemode!==true||purchase.session?.payment_status!=="paid"||purchase.session?.status!=="complete")return {status:200,ignored:true};
   // Adapter must enforce unique event ID and checkout session ID in one transaction.
   await storeAtomic({eventId:event.id,sessionId:event.data.object.id,purchase});
   return {status:200};
  }catch{return {status:503};}
 };
}
