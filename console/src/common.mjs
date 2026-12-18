export class Denied extends Error {
  constructor(status=403, code='verification') {
    super('Request denied');
    this.status=status;
    this.code=code;
  }
}
export function check(ok, status, code) {
  if (!ok) throw new Denied(status,code);
}
export const bytes=s=>new TextEncoder().encode(s);
export const encode=b=>btoa(String.fromCharCode(...new Uint8Array(b))).replaceAll('+','-').replaceAll('/','_').replace(/=+$/,'');
export function decode(s) {
  check(typeof s==='string' && /^[A-Za-z0-9_-]+$/.test(s));
  return Uint8Array.from(atob(s.replaceAll('-','+').replaceAll('_','/')), c=>c.charCodeAt(0));
}
export const random=()=>encode(crypto.getRandomValues(new Uint8Array(32)));
export const hash=async s=>encode(await crypto.subtle.digest('SHA-256',bytes(s)));
export const sql=(db,q,...args)=>args.length ? db.prepare(q).bind(...args) : db.prepare(q);
export const now=()=>Math.floor(Date.now()/1000);
export const audit=(db,event,note)=>sql(db,'INSERT INTO activity(at,event,note) VALUES(?,?,?)',now(),event,note).run();
export async function throttle(db, bucket, limit, seconds) {
  const time=now();
  const row=await sql(db,`INSERT INTO rate VALUES(?,1,?) ON CONFLICT(bucket) DO UPDATE SET
    hits=CASE WHEN until_time<=? THEN 1 ELSE hits+1 END,
    until_time=CASE WHEN until_time<=? THEN excluded.until_time ELSE until_time END RETURNING hits`,
    bucket,time+seconds,time,time).first();
  check(row?.hits<=limit,429,'limit');
}
export async function challenge(db,id,purpose,binding) {
  const nonce=random();
  const t=now();
  await db.batch([
    sql(db,'DELETE FROM challenges WHERE expires<=?',t),
    sql(db,'INSERT INTO challenges VALUES(?,?,?,?,?)',nonce,id,purpose,binding,t+120)
  ]);
  return nonce;
}
export async function consume(db,id,nonce,purpose,binding) {
  check(typeof nonce==='string' && nonce.length===43);
  const row=await sql(db,`DELETE FROM challenges WHERE nonce=? AND principal=? AND purpose=? AND binding=? AND expires>? RETURNING nonce`,
    nonce,id,purpose,binding,now()).first();
  check(row);
}
