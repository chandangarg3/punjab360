// RFC 8291 single-record Web Push encryption and RFC 8292 VAPID using Web Crypto.
import {importJWK,SignJWT} from 'jose';
import {bytes,check,decode,encode,now} from './common.mjs';

const curve={name:'ECDH',namedCurve:'P-256'};
const join=(...parts)=>Uint8Array.from(parts.flatMap(part=>Array.from(part)));
const rng=length=>crypto.getRandomValues(new Uint8Array(length));
const endpoints=new Set(['fcm.googleapis.com','updates.push.services.mozilla.com','web.push.apple.com']);
export const messages=Object.freeze(['New card','New sensitive card','Re-check failed','Scan failing','Card expiring']);

function fixed(s,n){
  check(typeof s==='string' && s.length===Math.ceil(n*8/6),422);
  const b=decode(s);
  check(b.length===n && encode(b)===s,422);
  return b;
}
export async function validateSubscription(sub) {
  const endpoint=sub?.endpoint;
  check(typeof endpoint==='string' && /^https:\/\/[a-z0-9.]+\/[A-Za-z0-9/_=:.-]{12,2048}$/.test(endpoint),422);
  const u=new URL(endpoint);
  check(endpoints.has(u.hostname) && u.href===endpoint,422);
  const ua=fixed(sub.keys?.p256dh,65),auth=fixed(sub.keys?.auth,16);
  check(ua[0]===4,422);
  const key=await crypto.subtle.importKey('raw',ua,curve,false,[]);
  return {endpoint,ua,auth,key};
}
export function setup(env){
  try {
    const pub=fixed(env.VAPID_PUBLIC,65);
    fixed(env.VAPID_PRIVATE,32);
    fixed(env.PUSH_KEY,32);
    const sub=new URL(env.VAPID_SUBJECT);
    return pub[0]===4 && sub.protocol==='https:' && sub.href===sub.origin+'/';
  }catch{return false}
}
const aes=(key,uses)=>crypto.subtle.importKey('raw',key,'AES-GCM',false,uses);
export async function sealSubscription(env,binding,sub){
  check(setup(env),503,'unavailable');
  const {endpoint,ua,auth}=await validateSubscription(sub);
  const key=await aes(fixed(env.PUSH_KEY,32),['encrypt']), iv=rng(12);
  const payload=bytes(JSON.stringify({endpoint,keys:{p256dh:encode(ua),auth:encode(auth)}}));
  const encrypted=await crypto.subtle.encrypt({name:'AES-GCM',iv,additionalData:bytes(binding)},key,payload);
  return encode(join(iv,new Uint8Array(encrypted)));
}
async function openSubscription(env,{binding,sealed}){
  const key=await aes(fixed(env.PUSH_KEY,32),['decrypt']), data=decode(sealed);
  const plain=await crypto.subtle.decrypt(
    {name:'AES-GCM',iv:data.slice(0,12),additionalData:bytes(binding)},key,data.slice(12));
  return validateSubscription(JSON.parse(new TextDecoder().decode(plain)));
}
async function hkdf(secret,salt,info,bits){
  const base=await crypto.subtle.importKey('raw',secret,'HKDF',false,['deriveBits']);
  return new Uint8Array(await crypto.subtle.deriveBits({name:'HKDF',hash:'SHA-256',salt,info},base,bits));
}
async function encrypt({ua,auth,key},text) {
  const pair=await crypto.subtle.generateKey(curve,true,['deriveBits']);
  const pub=new Uint8Array(await crypto.subtle.exportKey('raw',pair.publicKey));
  const shared=await crypto.subtle.deriveBits({name:'ECDH',public:key},pair.privateKey,256);
  const ikm=await hkdf(shared,auth,join(bytes('WebPush: info\0'),ua,pub),256);
  const salt=rng(16);
  const cek=await aes(await hkdf(ikm,salt,bytes('Content-Encoding: aes128gcm\0'),128),['encrypt']);
  const iv=await hkdf(ikm,salt,bytes('Content-Encoding: nonce\0'),96);
  // A fixed size also hides which of the approved alerts was sent.
  const record=new Uint8Array(32);
  record.set(bytes(text));record[bytes(text).length]=2;
  const encrypted=await crypto.subtle.encrypt({name:'AES-GCM',iv},cek,record);
  return join(salt,[0,0,16,0,65],pub,new Uint8Array(encrypted));
}
export async function sendPush(env,destination,message,fetcher) {
  check(messages.includes(message) && setup(env),503,'unavailable');
  const sub=await openSubscription(env,destination);
  const pub=decode(env.VAPID_PUBLIC);
  const key=await importJWK({kty:'EC',crv:'P-256',x:encode(pub.slice(1,33)),y:encode(pub.slice(33)),
    d:env.VAPID_PRIVATE},'ES256');
  const jwt=await new SignJWT({sub:env.VAPID_SUBJECT,aud:new URL(sub.endpoint).origin,exp:now()+3600})
    .setProtectedHeader({typ:'JWT',alg:'ES256'}).sign(key);
  const body=await encrypt(sub,message);
  const response=await fetcher(sub.endpoint,{method:'POST',redirect:'manual',signal:AbortSignal.timeout(6000),
    headers:{Authorization:'vapid t='+jwt+', k='+env.VAPID_PUBLIC,'Content-Encoding':'aes128gcm',
      'Content-Type':'application/octet-stream',TTL:'900'},body});
  await response.body?.cancel();
  return response.status;
}
