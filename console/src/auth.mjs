import { generateRegistrationOptions,generateAuthenticationOptions,
  verifyRegistrationResponse,verifyAuthenticationResponse } from '@simplewebauthn/server';
import { challenge, consume, sql, now, random, check, decode, encode, hash, bytes, throttle, audit } from './common.mjs';

const cookieName='__Host-editor';
const day=86400;
const cookie=(value,age)=>cookieName+'='+value+'; Path=/; Secure; HttpOnly; SameSite=Strict; Max-Age='+age;
const credentialFor=row=>({id:row.credential,publicKey:decode(row.public_key),counter:row.counter,transports:['internal']});
const slot=(db)=>sql(db,'SELECT * FROM device WHERE id=1').first();
const installKey=value=>crypto.subtle.importKey('spki',decode(value),{name:'ECDSA',namedCurve:'P-256'},false,['verify']);

export async function session(req, db, id) {
  const token=req.headers.get('cookie')?.split(/; */).find(s=>s.startsWith(cookieName+'='))?.slice(cookieName.length+1);
  if (!token || token.length!==43) return null;
  const row=await slot(db);
  if (!row || row.revoked!==null || row.access_id!==id || row.session_hash!==await hash(token)) return null;
  if (row.opened+30*day<=now() || row.last_seen+7*day<=now()) {
    const cleared=await sql(db,'UPDATE device SET session_hash=NULL WHERE session_hash=? RETURNING id',row.session_hash).first();
    if(cleared) await audit(db,'expired','expired');
    return null;
  }
  return row;
}
export async function begin(req, env, id) {
  const db=env.DB;
  const active=await session(req,db,id);
  if (active) return {step:'resume',nonce:await challenge(db,id,'signed',active.session_hash)};
  const row=await slot(db);
  if(row) check(row.access_id===id && row.revoked===null,403,'device');
  const step=row?'unlock':'enrol';
  if (!row) {
    const remains=Date.parse(env.ENROL_UNTIL)/1000-now();
    check(remains>0 && remains<=900 && decode(env.PASSWORD_SALT).length>=16 &&
          env.ENROLMENT_SHA256 && env.CONSOLE_USER && env.PASSWORD_MAC && env.PEPPER,423,'device');
  }
  return {step,salt:row?undefined:env.PASSWORD_SALT,nonce:await challenge(db,id,'options',step)};
}

async function checkPassword(body,env) {
  // The browser derives the full salted PBKDF2 output. Treat it as a password.
  const proof=decode(body.proof);
  check(proof.length===32 && decode(env.PEPPER).length>=32);
  const key=await crypto.subtle.importKey('raw',decode(env.PEPPER),{name:'HMAC',hash:'SHA-256'},false,['verify']);
  const ok=await crypto.subtle.verify('HMAC',key,decode(env.PASSWORD_MAC),proof);
  check(ok && body.user===env.CONSOLE_USER && typeof body.activation==='string' &&
    body.activation.length>=32 && await hash(body.activation)===env.ENROLMENT_SHA256);
}

export async function options(env,id,body) {
  const db=env.DB;
  await throttle(db,'options',5,300);
  const row=await slot(db);
  const kind=row?'unlock':'enrol';
  await consume(db,id,body.nonce,'options',kind);
  const rpID=new URL(env.ORIGIN).hostname;
  await installKey(body.installation);
  if (row) {
    check(row.access_id===id && row.revoked===null && row.installation===body.installation,403,'device');
  } else {
    const remaining=Date.parse(env.ENROL_UNTIL)/1000-now();
    check(remaining>0 && remaining<=900,423,'device');
    await checkPassword(body,env);
  }
  const binding=await hash(JSON.stringify([body.installation,row?.generation??env.ENROLMENT_SHA256]));
  const nonce=await challenge(db,id,kind,binding);
  const settings={rpID,challenge:decode(nonce),timeout:90000};
  const publicKey=row ?
    await generateAuthenticationOptions({...settings,userVerification:'required',
      allowCredentials:[{id:row.credential,transports:['internal']}]}) :
    await generateRegistrationOptions({...settings,rpName:'The Punjab Index',userName:'Chief Editor',
      userID:decode(id),attestationType:'none',supportedAlgorithmIDs:[-7],
      authenticatorSelection:{authenticatorAttachment:'platform',residentKey:'discouraged',userVerification:'required'}});
  return {publicKey,step:kind};
}
export async function finish(env,id,body) {
  const db=env.DB, row=await slot(db);
  const kind=row?'unlock':'enrol';
  const {installation,response,nonce}=body;
  const binding=await hash(JSON.stringify([installation,row?.generation??env.ENROLMENT_SHA256]));
  await consume(db,id,nonce,kind,binding);
  const install=await installKey(installation);
  check(await crypto.subtle.verify({name:'ECDSA',hash:'SHA-256'},install,decode(body.signature),bytes(nonce)));
  check(response.authenticatorAttachment==='platform',403,'device');
  const client=JSON.parse(new TextDecoder().decode(decode(response.response.clientDataJSON)));
  check(!client.crossOrigin && !client.topOrigin,403,'origin');
  const opts={response,expectedChallenge:nonce,expectedOrigin:env.ORIGIN,
    expectedRPID:new URL(env.ORIGIN).hostname,requireUserVerification:true};
  if(!row) {
    check(Date.parse(env.ENROL_UNTIL)/1000>now(),423,'device');
    const result=await verifyRegistrationResponse({...opts,supportedAlgorithmIDs:[-7]});
    const info=result.registrationInfo;
    check(result.verified && info.userVerified,403,'device');
    check(info.credentialDeviceType==='singleDevice' && !info.credentialBackedUp,403,'synced');
    const cred=info.credential;
    const created=await sql(db,`INSERT INTO device(id,generation,access_id,credential,public_key,counter,installation,enrolled)
      VALUES(1,?,?,?,?,?,?,?) ON CONFLICT(id) DO NOTHING RETURNING id`,
      random(),id,cred.id,encode(cred.publicKey),cred.counter,installation,now()).first();
    check(created,409,'device');
    // Attestation alone never creates a session. Require a signed assertion.
    return {enrolled:true};
  }
  check(row.access_id===id && row.installation===installation && row.credential===response.id &&
        row.revoked===null,403,'device');
  const result=await verifyAuthenticationResponse({...opts,credential:credentialFor(row)});
  const info=result.authenticationInfo;
  check(result.verified && info.userVerified && info.credentialDeviceType==='singleDevice' &&
        !info.credentialBackedUp,403,'device');
  const token=random(),time=now();
  const ok=await sql(db,`UPDATE device SET counter=?,session_hash=?,opened=?,last_seen=?
    WHERE generation=? AND revoked IS NULL AND counter=? AND session_hash IS ? RETURNING id`,
    info.newCounter,await hash(token),time,time,row.generation,row.counter,row.session_hash).first();
  check(ok,409,'device');
  return {cookie:cookie(token,30*day)};
}
export async function signed(req,env,id,raw,body,path) {
  const db=env.DB;
  const row=await session(req,db,id);
  check(row,401,'session');
  await consume(db,id,body.nonce,'signed',row.session_hash);
  const message=JSON.stringify([env.ORIGIN,'POST',path,await hash(raw)]);
  const key=await installKey(row.installation);
  check(await crypto.subtle.verify({name:'ECDSA',hash:'SHA-256'},key,
      decode(req.headers.get('X-Device-Proof')),bytes(message)),403,'device');
  const exit=path==='/api/logout';
  const done=await sql(db,`UPDATE device SET last_seen=?,session_hash=?
    WHERE session_hash=? AND revoked IS NULL RETURNING id`,
    now(),exit?null:row.session_hash,row.session_hash).first();
  check(done,401,'session');
  if (exit) {
    await audit(db,'logout','manual');
    return cookie('',0);
  }
}
