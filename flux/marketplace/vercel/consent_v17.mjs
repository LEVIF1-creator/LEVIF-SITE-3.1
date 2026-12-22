// Internal V17 test-only server adapter. No public routes or mail delivery.
// The injected verification adapters MUST independently verify retained evidence
// against the trusted evidence stores; they must never echo a browser assertion.
import {createHash} from 'node:crypto';
import {authenticatedTestEmail} from './accounts_v11.mjs';
import {previewOrigin} from './preview_guard_v22.mjs';
const hash=x=>createHash('sha256').update(x).digest('hex');
const SHA=/^[a-f0-9]{64}$/;
const sid=x=>typeof x==='string'&&/^cs_test_[A-Za-z0-9]{1,200}$/.test(x);
const policy=x=>typeof x==='string'&&/^[A-Za-z0-9_.-]{1,64}$/.test(x);
const ref=x=>typeof x==='string'&&/^[A-Za-z0-9_.:-]{1,128}$/.test(x);
const digest=x=>typeof x==='string'&&SHA.test(x);
const instant=x=>Number.isSafeInteger(x)&&x>0;
const prod=()=>process.env.NODE_ENV==='production'||process.env.VERCEL_ENV==='production'||Boolean(process.env.VERCEL);
const fail=()=>{throw Error('test consent refused')};
const sec=()=>Math.floor(Date.now()/1000);
async function lookupConsent(db,{id,email,policyVersion,policySha256,n}){
  if(!sid(id)||typeof email!=='string'||!policy(policyVersion)||!digest(policySha256)||!instant(n))return null;
  const {rows:[r]}=await db.query(`SELECT c.session_id AS "orderId",u.email,c.policy_version AS "policyVersion",
     c.accepted_at::text AS "acceptedAt",c.expires_at::text AS "expiresAt",false AS revoked
     FROM flux_market.test_download_consents c JOIN flux_market.test_customers u ON u.id=c.customer_id
     JOIN flux_market.orders a ON a.session_id=c.session_id AND a.email=u.email
     JOIN flux_market.test_order_receipts t ON t.session_id=a.session_id
     WHERE c.session_id=$1 AND u.email=$2 AND c.policy_version=$3 AND c.policy_sha256=$4
       AND c.revoked_at IS NULL AND NOT a.revoked AND c.confirmed_at<=$5 AND c.expires_at>$5`,
     [id,email,policyVersion,policySha256,n]);
  if(!r)return null;
  return {...r,acceptedAt:Number(r.acceptedAt),expiresAt:Number(r.expiresAt)};
}
// Preview uses only the durable read path. Local V17 acceptance/revocation
// APIs remain disabled on Vercel. No proof is synthesized by this reader.
export function createPreviewConsentReader({env=process.env,db,policyVersion,policySha256,now=sec}){
 previewOrigin(env);if(!db||typeof db.query!=='function'||!policy(policyVersion)||!digest(policySha256)||typeof now!=='function')fail();
 return async ({id,email,policyVersion:requested})=>{
  previewOrigin(env);if(requested!==policyVersion)return null;
  return lookupConsent(db,{id,email,policyVersion,policySha256,n:now()});
 };
}
export function createTestConsentStore({mode,db,policyVersion,policySha256,verifyAcceptance,verifyConfirmation,expiresAfterSeconds,now=sec}){
 if(mode!=='test'||prod()||!db||typeof db.query!=='function'||!policy(policyVersion)||!digest(policySha256)||
 typeof verifyAcceptance!=='function'||typeof verifyConfirmation!=='function'||!Number.isSafeInteger(expiresAfterSeconds)||
 expiresAfterSeconds<60||expiresAfterSeconds>365*86400||typeof now!=='function')fail();
 function guard(){if(prod())fail();const n=now();if(!instant(n))fail();return n;}
 const identity=(e,id,email)=>e?.orderId===id&&e.email===email&&e.policyVersion===policyVersion&&e.policySha256===policySha256;
 async function readConsent({id,email,policyVersion:requested}){
  const n=guard();if(requested!==policyVersion)return null;
  return lookupConsent(db,{id,email,policyVersion,policySha256,n});
 }
 // Acceptance and confirmation must be independently verified by the server.
 // 'acceptanceProof' and 'confirmationProof' are opaque references, never boolean fields.
 async function recordConsent({session,id,acceptanceProof,confirmationProof}){
  const started=guard();if(!sid(id)||!ref(acceptanceProof)||!ref(confirmationProof))fail();
  const email=await authenticatedTestEmail(db,session,started);
  const scope=Object.freeze({orderId:id,email,policyVersion,policySha256});
  const a=await verifyAcceptance(Object.freeze({proofRef:acceptanceProof,...scope}));
  const n=guard();
  if(!identity(a,id,email)||a.acceptanceRef!==acceptanceProof||!digest(a.acceptanceSha256)||
    !instant(a.acceptedAt)||a.acceptedAt>n||a.explicitAcceptance!==true||
    a.immediatePerformanceAt!==a.acceptedAt||a.lossAcknowledgedAt!==a.acceptedAt)fail();
  const c=await verifyConfirmation(Object.freeze({proofRef:confirmationProof,...scope,acceptanceRef:a.acceptanceRef,acceptanceSha256:a.acceptanceSha256}));
  const current=guard(),expiresAt=a.acceptedAt+expiresAfterSeconds;
  if(!identity(c,id,email)||c.confirmationRef!==confirmationProof||!digest(c.confirmationSha256)||
    c.acceptanceRef!==a.acceptanceRef||c.acceptanceSha256!==a.acceptanceSha256||
    c.durableDeliveryVerified!==true||!instant(c.confirmedAt)||c.confirmedAt<a.acceptedAt||c.confirmedAt>current||
    !instant(expiresAt)||expiresAt<=current||c.confirmedAt>=expiresAt)fail();
  // Atomic insertion checks that the current authenticated session, test order,
  // receipt and customer email still match. No automatic consent or replacement.
  const values=[id,email,policyVersion,policySha256,a.acceptanceRef,a.acceptanceSha256,a.acceptedAt,
   c.confirmationRef,c.confirmationSha256,c.confirmedAt,expiresAt,hash(session),current];
  const {rows:[r]}=await db.query(`INSERT INTO flux_market.test_download_consents(session_id,customer_id,policy_version,policy_sha256,
    acceptance_ref,acceptance_sha256,accepted_at,immediate_performance_at,loss_acknowledged_at,
    confirmation_ref,confirmation_sha256,confirmed_at,expires_at)
    SELECT a.session_id,u.id,$3,$4,$5,$6,$7,$7,$7,$8,$9,$10,$11
    FROM flux_market.orders a JOIN flux_market.test_order_receipts t USING(session_id)
    JOIN flux_market.test_customers u ON u.email=a.email
    JOIN flux_market.test_customer_sessions s ON s.customer_id=u.id
    WHERE a.session_id=$1 AND a.email=$2 AND NOT a.revoked AND s.token_hash=$12 AND s.expires>$13
    ON CONFLICT(session_id,policy_version) DO NOTHING RETURNING session_id`,values);
  if(!r){
    // Identical retries only; changed proof, expired or revoked records fail closed.
    const {rows:[same]}=await db.query(`SELECT c.session_id
      FROM flux_market.test_download_consents c JOIN flux_market.test_customers u ON u.id=c.customer_id
      JOIN flux_market.orders a ON a.session_id=c.session_id AND a.email=u.email
      JOIN flux_market.test_customer_sessions s ON s.customer_id=u.id
      WHERE c.session_id=$1 AND u.email=$2 AND c.policy_version=$3 AND c.policy_sha256=$4
      AND c.acceptance_ref=$5 AND c.acceptance_sha256=$6 AND c.accepted_at=$7 AND c.confirmation_ref=$8
      AND c.confirmation_sha256=$9 AND c.confirmed_at=$10 AND c.expires_at=$11 AND s.token_hash=$12
      AND s.expires>$13 AND c.revoked_at IS NULL AND NOT a.revoked AND c.expires_at>$13`,values);
    if(!same)fail();
  }
  return {status:r?'recorded_test':'already_recorded_test'};
 }
 async function revokeConsent({session,id}){
  const n=guard();if(!sid(id))fail();
  const email=await authenticatedTestEmail(db,session,n),current=guard();
  // Preserve the evidence; never erase or reset the revocation.
  const {rows:[r]}=await db.query(`UPDATE flux_market.test_download_consents c SET revoked_at=$4
   FROM flux_market.test_customers u,flux_market.test_customer_sessions s,flux_market.orders a
   WHERE c.session_id=$1 AND c.customer_id=u.id AND u.email=$2 AND c.policy_version=$3 AND c.revoked_at IS NULL
   AND a.session_id=c.session_id AND a.email=u.email AND s.customer_id=u.id AND s.token_hash=$5 AND s.expires>$4
   RETURNING c.session_id`,[id,email,policyVersion,current,hash(session)]);
  return {status:r?'revoked_test':'not_changed'};
 }
 return {recordConsent,readConsent,revokeConsent};
}

