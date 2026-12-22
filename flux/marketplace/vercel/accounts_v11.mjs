// Internal V11 test account adapter. No live email, public route or production account.
import {createHash,randomBytes} from 'node:crypto';
import {claimTestOrder,downloadTestOrder,prepareEncryptedTestDownload} from './delivery_v10.mjs';
const hash=x=>createHash('sha256').update(x).digest('hex');
const random=()=>randomBytes(32).toString('base64url');
const validToken=x=>typeof x==='string'&&/^[A-Za-z0-9_-]{43}$/.test(x);
const nowSec=()=>Math.floor(Date.now()/1000);
const fail=()=>{throw Error('account refused');};
function normalize(x){
  if(typeof x!=='string'||x.length>254||!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(x.trim()))fail();
  return x.trim().toLowerCase();
}
// The trusted server adapter must deliver the token to the verified mailbox, never to the requester.
// A per-address limit is not a substitute for provider-wide/IP rate limits at the future HTTP boundary.
export async function requestTestLogin(db,{email,sendVerification,now=nowSec()}){
  const address=normalize(email),token=random(),key=hash(token);
  await db.query('BEGIN');
  try{
    const {rows:[limit]}=await db.query(`INSERT INTO flux_market.test_login_limits(email,window_start,attempts)
      VALUES($1,$2,1) ON CONFLICT(email) DO UPDATE SET
      attempts=CASE WHEN test_login_limits.window_start<=$2-900 THEN 1 ELSE test_login_limits.attempts+1 END,
      window_start=CASE WHEN test_login_limits.window_start<=$2-900 THEN $2 ELSE test_login_limits.window_start END
      WHERE test_login_limits.window_start<=$2-900 OR test_login_limits.attempts<3 RETURNING attempts`,[address,now]);
    if(!limit){await db.query('COMMIT');return {status:'accepted'};}
    await db.query('DELETE FROM flux_market.test_login_challenges WHERE expires<=$1',[now]);
    await db.query('INSERT INTO flux_market.test_login_challenges(token_hash,email,expires) VALUES($1,$2,$3)',[key,address,now+900]);
    await db.query('COMMIT');
  }catch(e){await db.query('ROLLBACK');throw e;}
  try{await sendVerification({email:address,token});}
  catch{await db.query('DELETE FROM flux_market.test_login_challenges WHERE token_hash=$1',[key]);}
  return {status:'accepted'};
}
export async function consumeTestLogin(db,{token,now=nowSec()}){
  if(!validToken(token))fail();
  const session=random();
  await db.query('BEGIN');
  try{
    const {rows:[challenge]}=await db.query('DELETE FROM flux_market.test_login_challenges WHERE token_hash=$1 AND expires>$2 RETURNING email',[hash(token),now]);
    if(!challenge)fail();
    const {rows:[customer]}=await db.query('INSERT INTO flux_market.test_customers(id,email,verified_at) VALUES($1,$2,$3) ON CONFLICT(email) DO UPDATE SET verified_at=EXCLUDED.verified_at RETURNING id',[random(),challenge.email,now]);
    await db.query('DELETE FROM flux_market.test_customer_sessions WHERE expires<=$1',[now]);
    await db.query('INSERT INTO flux_market.test_customer_sessions(token_hash,customer_id,expires) VALUES($1,$2,$3)',[hash(session),customer.id,now+86400]);
    await db.query('COMMIT');
    return session;
  }catch(e){await db.query('ROLLBACK');throw e;}
}
export async function authenticatedTestEmail(db,session,now=nowSec()){
  if(!validToken(session))fail();
  const {rows:[r]}=await db.query('SELECT c.email FROM flux_market.test_customer_sessions s JOIN flux_market.test_customers c ON c.id=s.customer_id WHERE s.token_hash=$1 AND s.expires>$2',[hash(session),now]);
  if(!r)fail();
  return r.email;
}
export async function logoutTest(db,session){
  if(validToken(session))await db.query('DELETE FROM flux_market.test_customer_sessions WHERE token_hash=$1',[hash(session)]);
}
export async function claimWithTestSession(db,{session,id,orderSecret,now=nowSec()}){
  const authenticatedEmail=await authenticatedTestEmail(db,session,now);
  return claimTestOrder(db,{id,authenticatedEmail,orderSecret});
}
export async function downloadWithTestSession(db,{session,id,orderSecret,token,readPrivate,now=nowSec()}){
  const authenticatedEmail=await authenticatedTestEmail(db,session,now);
  const result=await downloadTestOrder(db,{id,authenticatedEmail,orderSecret,token,readPrivate});
  if(await authenticatedTestEmail(db,session,now)!==authenticatedEmail)fail();
  return result;
}


export async function prepareEncryptedWithTestSession(db,{session,id,orderSecret,token,resolveEncrypted,master,verifyPayment,now=nowSec()}){
  const authenticatedEmail=await authenticatedTestEmail(db,session,now);
  let result;
  try{
    result=await prepareEncryptedTestDownload(db,{id,authenticatedEmail,orderSecret,token,resolveEncrypted,master,verifyPayment});
    if(await authenticatedTestEmail(db,session,now)!==authenticatedEmail)fail();
    return result;
  }catch(e){await result?.dispose();throw e;}
}
