// Pure entitlement policy. Server adapters must authenticate Stripe and the buyer.
export function authorizeExport({session,offer,ownerId,authenticatedOwnerId}={}){
 if(!ownerId || ownerId!==authenticatedOwnerId) return {ok:false,reason:"owner"};
 if(!offer || offer.enabled!==true || offer.deliveryVerified!==true || !offer.priceId || !offer.linkId || !Number.isSafeInteger(offer.priceCents) || offer.priceCents<=0) return {ok:false,reason:"offer"};
 if(!session || session.livemode!==true || session.mode!=="payment" || session.status!=="complete" || session.payment_status!=="paid" || session.refunded!==false || session.disputed!==false) return {ok:false,reason:"payment"};
 if(session.payment_link!==offer.linkId || session.currency!=="eur" || session.amount_total!==offer.priceCents || session.ownerId!==ownerId) return {ok:false,reason:"mismatch"};
 if(!Array.isArray(session.items)||session.items.length!==1||session.items[0].priceId!==offer.priceId||session.items[0].quantity!==1) return {ok:false,reason:"items"};
 return {ok:true,sku:offer.sku};
}
