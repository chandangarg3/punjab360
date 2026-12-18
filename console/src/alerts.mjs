import {check,hash,now,random,sql,throttle} from './common.mjs';
import {session} from './auth.mjs';
import {setup,sealSubscription,sendPush} from './webpush.mjs';

const kinds=new Set(['created','expired','published','rechecked','recheck_failed','corrected','withdrawn',
  'image','pause','push_on','push_off','push_sent','push_failed','scan_failed','expiring']);
const notes=new Set(['on','off','sensitive','routine','passed','failed','desk','console','retry','removed','accepted','expiring']);
const alias=new Map([['recheck_pass','rechecked'],['recheck_fail','recheck_failed']]);
const labels=new Map([['created','New card'],['recheck_failed','Re-check failed'],
  ['scan_failed','Scan failing'],['expiring','Card expiring']]);
const message=(name,note)=>name==='created' && note==='sensitive'?'New sensitive card':labels.get(name)||'';
const selectDevice='SELECT p.*,d.generation FROM push_device p JOIN device d ON p.id=d.id WHERE d.revoked IS NULL';
const eligible=c=>Number.isSafeInteger(c.issue) && c.issue>0 && ['B','C'].includes(c.tier) &&
  Number.isSafeInteger(c.created) && Number.isSafeInteger(c.expires) && c.expires>c.created;

async function eventValues(row){
  const event=alias.get(row.event)||row.event;
  const note=notes.has(row.note)?row.note:'desk';
  const card=String(row.card??'');
  check(kinds.has(event) && (!card||/^[a-zA-Z0-9][\w-]{0,95}$/.test(card)),422);
  const digest=/^[a-f0-9]{64}$/.test(row.hash)?row.hash:'';
  check(Number.isSafeInteger(row.at) && row.at>0 && row.at<=now()+300,422);
  // Collapse repeated polling, even when both the queue and the receipt report creation.
  const key=card && ['created','expiring','expired'].includes(event)?card:row.id;
  check((typeof key==='string'||typeof key==='number') && String(key).length>0 && String(key).length<=256,422);
  const dedup=event+'|'+(/^(?:[a-f0-9]{64}|[0-9]{1,16})$/.test(key)?key:await hash(String(key)));
  return [dedup,row.at,event,card,digest,note,message(event,note)];
}

const insert='INSERT OR IGNORE INTO signals(dedup,at,event,card,digest,note,message) ';
async function eventQuery(db,row){
  return sql(db,insert+'VALUES(?,?,?,?,?,?,?)',...await eventValues(row));
}
export async function recordEvent(db,row){
  return (await eventQuery(db,row)).run();
}
async function writeEvents(db,rows){
  // One statement per page, including when the desk returns a full journal.
  // Excluding previously seen keys avoids rewriting stale receipts on every poll.
  for(let offset=0;offset<rows.length;offset+=180){
    const batch=await Promise.all(rows.slice(offset,offset+180).map(r=>eventValues(r).catch(()=>null)));
    if(!batch.some(Boolean))continue;
    const fields=Array.from({length:7},(_,i)=>"json_extract(r.value,'$["+i+"]')").join(',');
    await sql(db,insert+'SELECT '+fields+' FROM json_each(?) r WHERE NOT EXISTS '+
      "(SELECT 1 FROM signals WHERE dedup=json_extract(r.value,'$[0]'))",JSON.stringify(batch.filter(Boolean))).run();
  }
}

async function deliver(env,fetcher){
  const db=env.DB,t=now();
  const dest=await sql(db,selectDevice).first();
  if(!dest || dest.binding!==await hash(dest.generation))return;
  // One short notification per run. Collapse new cards of the same priority.
  const rows=(await sql(db,'SELECT d.signal,d.attempts,s.at,s.message FROM deliveries d JOIN signals s ON s.seq=d.signal '+
    "WHERE d.lease<=? ORDER BY CASE s.message WHEN 'Re-check failed' THEN 1 WHEN 'New sensitive card' THEN 2 ELSE 3 END,d.signal LIMIT 25",t).all()).results;
  if(!rows.length)return;
  const current=rows.filter(r=>r.at>t-86400 && r.attempts<4);
  const stale=rows.filter(r=>!current.includes(r));
  const remove=list=>sql(db,'DELETE FROM deliveries WHERE signal IN (SELECT value FROM json_each(?))',
    JSON.stringify(list.map(r=>r.signal)));
  if(stale.length)await remove(stale).run();
  const first=current[0];
  if(!first)return;
  const locked=await sql(db,'UPDATE deliveries SET lease=?,attempts=attempts+1 WHERE signal=? AND lease<=? RETURNING signal',
    t+300,first.signal,t).first();
  if(!locked)return;
  let code=0;
  try {
    code=await sendPush(env,dest,first.message,async (url,options)=>{
      // The device may have been revoked while the payload was being encrypted.
      const live=await sql(db,selectDevice).first();
      check(live?.sealed===dest.sealed && live.generation===dest.generation);
      return fetcher(url,options);
    });
  }catch{ /* Never expose a push URL, response, token or key in logs. */ }
  const ok=code>=200 && code<300, gone=code===404 || code===410;
  const changes=[await eventQuery(db,{id:random(),at:t,event:ok?'push_sent':'push_failed',
    note:ok?'accepted':gone?'removed':first.attempts>=3?'failed':'retry'})];
  if(gone)changes.push(sql(db,'DELETE FROM push_device WHERE sealed=?',dest.sealed));
  if(ok)changes.push(remove(current.filter(r=>r.message===first.message)));
  await db.batch(changes);
}

// Called from the private Worker timer. Collection of status is separate from any editorial change.
export async function notify(env,snapshot,fetcher=fetch){
  const db=env.DB,t=now();
  const old=await sql(db,'SELECT failed_since FROM poll_status WHERE id=1').first();
  const failed=snapshot.scanFailed===false?0:old?.failed_since||(snapshot.scanFailed===true?t:0);
  const events=[];
  if(failed)events.push({id:'failure-'+failed,at:failed,event:'scan_failed',note:'failed'});
  const waiting=[];
  for(const c of snapshot.cards||[]){
    if(!eligible(c))continue;
    if(c.expires<=t){
      if(c.mode!=='queued')events.push({event:'expired',at:c.expires,card:c.issue});
      continue;
    }
    if(c.mode==='queued')continue;
    waiting.push(c.issue);
    events.push({event:'created',at:c.created,card:c.issue,hash:c.hash,note:c.tier==='C'?'sensitive':'routine'});
    if(c.expires-t<=6*3600)events.push({event:'expiring',at:t,card:c.issue,note:'expiring'});
  }
  await writeEvents(db,events.concat(snapshot.events||[]));
  // Stop pending reminders after a decision, expiry or recovery.
  if(Array.isArray(snapshot.cards)){
    await sql(db,"DELETE FROM deliveries WHERE EXISTS (SELECT 1 FROM signals WHERE seq=deliveries.signal "+
      "AND event IN ('created','expiring') AND CAST(card AS INTEGER) NOT IN (SELECT value FROM json_each(?)))",JSON.stringify(waiting)).run();
  }
  if(!failed)await sql(db,"DELETE FROM deliveries WHERE EXISTS (SELECT 1 FROM signals WHERE seq=deliveries.signal AND event='scan_failed')").run();
  await sql(db,'INSERT INTO poll_status VALUES(1,?,?) ON CONFLICT(id) DO UPDATE SET at=excluded.at,failed_since=excluded.failed_since',t,failed).run();
  await deliver(env,fetcher);
}

async function history(db,b){
  const q=String(b.query||'').trim().toLowerCase();
  const [at,pos]=b.before||[Number.MAX_SAFE_INTEGER,Number.MAX_SAFE_INTEGER];
  check(q.length<=80 && Number.isSafeInteger(at) && Number.isSafeInteger(pos),422);
  const limit=b.action==='log'?40:500;
  const rows=(await sql(db,"SELECT * FROM audit_entries WHERE (at,position)<(?,?) AND "+
    "instr(lower(event||' '||card||' '||note||' '||digest),?)>0 ORDER BY at DESC,position DESC LIMIT ?",
    at,pos,q,limit+1).all()).results;
  const entries=rows.slice(0,limit),last=entries.at(-1);
  return {entries,before:rows.length>limit?[last.at,last.position]:null};
}

export async function alerts(req,b,env,id){
  const db=env.DB,row=await session(req,db,id);
  check(row,401,'session');
  const binding=await hash(row.generation);
  if(b.action==='inbox'){
    const active=await sql(db,'SELECT 1 AS active FROM push_device WHERE binding=?',binding).first();
    const poll=await sql(db,'SELECT at FROM poll_status WHERE id=1').first();
    const entries=(await sql(db,"SELECT at,message,card FROM signals WHERE message!='' ORDER BY at DESC,seq DESC LIMIT 50").all()).results;
    return {entries,at:poll?.at??null,enabled:!!active,key:setup(env)?env.VAPID_PUBLIC:null};
  }
  if(b.action==='export'||b.action==='log')return history(db,b);
  check(b.action==='subscribe'||b.action==='unsubscribe',422);
  await throttle(db,'push-settings',6,300);
  const on=b.action==='subscribe';
  const sealed=on?await sealSubscription(env,binding,b.subscription):null;
  const actions=[sql(db,'DELETE FROM push_device WHERE binding=?',binding)];
  if(on)actions.push(sql(db,'INSERT INTO push_device SELECT 1,?,?,? FROM device WHERE revoked IS NULL AND generation=? AND session_hash=?',
     binding,sealed,now(),row.generation,row.session_hash));
  actions.push(await eventQuery(db,{id:random(),at:now(),event:on?'push_on':'push_off',note:on?'on':'off'}));
  await db.batch(actions);
  if(on)check(await sql(db,'SELECT 1 FROM push_device WHERE sealed=?',sealed).first(),403,'device');
  return {enabled:on};
}
