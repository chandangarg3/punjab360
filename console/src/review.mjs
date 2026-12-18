import {verifyAuthenticationResponse,generateAuthenticationOptions} from '@simplewebauthn/server';
import {bytes,challenge,check,consume,decode,encode,hash,now,sql,throttle,Denied} from './common.mjs';
import {session} from './auth.mjs';
import {publicImage} from '../public/photos.mjs';
import {photo,validateImage,transferImage} from './photos.mjs';
import {assess,complete} from '../public/rules.mjs';

const owner=98130776, repo=1483152942;
const command='\n<!-- tpi-approve:';
const cueMarker=/\n<!-- tpi-cues:([\w-]{1,4900}) -->\n/;
const norm=s=>s.replace(/\r\n/g,'\n');
const hex=async s=>Array.from(decode(await hash(s)),b=>b.toString(16).padStart(2,'0')).join('');
const canonical=v=>JSON.stringify(v,(_,x)=>x && typeof x==='object' && !Array.isArray(x)?
  Object.fromEntries(Object.keys(x).sort().map(k=>[k,x[k]])):x);
const pack=v=>encode(bytes(canonical(v)));
const unpack=s=>JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(decode(s)));
const time=s=>Date.parse(s)/1000;
const clean=(s,max)=>typeof s==='string' && s.length<=max && !/[\u0000-\u001f<>]|@\w/.test(s);
const bot=i=>!i.pull_request && i.state==='open' && i.title?.startsWith('[Review] ') &&
  i.user?.id===41898282 && i.user.login==='github-actions[bot]' && i.assignees?.length===1 &&
  i.assignees[0].id===owner && Number.isSafeInteger(i.number);
const paths=['www.tribuneindia.com','punjabi.abplive.com'];
const labels=['The Tribune Punjab','ABP Sanjha'];
function source(line,n){
  const m=line.match(/^- \[([^·]+) · (\d{4}-\d\d-\d\d)\]\((https:\/\/[a-z.]+\/[A-Za-z0-9/_-]+)\)$/);
  check(m && m[1]===labels[n] && new URL(m[3]).hostname===paths[n] && Number.isFinite(time(m[2])));
  return {name:m[1],date:m[2],url:m[3]};
}
export async function parse(issue) {
  check(bot(issue) && typeof issue.body==='string' && issue.body.length<25000);
  const body=norm(issue.body);
  const [front,approval,...extras]=body.split(command);
  check(!extras.length);
  const head=front.match(/^\*\*The Punjab Index\*\* · Chief Editor · Tier ([BC]) · (Politics|Economy|Statistics|Elections)\n\n([^\n]+)\n\n([^\n]+)(?:\n([^\n]+))?\n\n### English\n([^\n]+)\n\n([^\n]+)\n\n### ਪੰਜਾਬੀ\n([^\n]+)\n\n([^\n]+)\n\n### Decision\n/);
  const marker=front.match(/<!-- tpi-review:([a-f0-9]{24}):([a-f0-9]{32}) -->(?:\n<!-- tpi-edit:([\w-]+) -->)?$/);
  check(head && marker && !front.includes('Reply by email') && !front.includes('Approve both editions'));
  const extra=marker[3]?unpack(marker[3]):{};
  const encoded=head[4].match(/^<!-- tpi-context:([\w-]+) -->$/);
  const context=encoded?unpack(encoded[1]):null;
  if(context)check(head[1]==='C' && !head[5] && context.topic===head[2].toLowerCase() &&
    context.key===marker[1] && context.stamp===marker[2] && /^\d{4}-\d\d-\d\d$/.test(context.date) &&
    ['new','draft','pull','correct'].includes(context.action) && Array.isArray(context.sources) &&
    context.sources.every(s=>clean(s.name,200) && typeof s.url==='string' && /^https:\/\/[^\s<>\\]+$/.test(s.url)));
  const hints=front.match(cueMarker);
  const cues=hints?unpack(hints[1]):{flags:[],runs:[]};
  check(Array.isArray(cues.flags) && Array.isArray(cues.runs) && cues.runs.length<=176 &&
    cues.runs.every(v=>typeof v==='string' && /^[a-f0-9]{16}$/.test(v)));
  const tips=[];
  if(!hints && !context)tips.push('Earlier card. Check name spellings, figures and wording directly against each report.');
  if(cues.flags.includes('name'))tips.push('Similar names in the reports. Verify identity and spelling.');
  if(cues.flags.includes('figures'))tips.push('The source headlines give different figures in the same units. Check scope and dates.');
  const mode=approval?'queued':extra.mode||(/- \[x\] Hold /i.test(front)?'held':'pending');
  check(['pending','saved','held','queued'].includes(mode) && !/- \[x\] Reject /i.test(front));
  const created=time(issue.created_at);
  check(Number.isFinite(created) && created<=now());
  const card={issue:issue.number,revision:await hex(body),key:marker[1],stamp:marker[2],
    tier:head[1],topic:head[2].toLowerCase(),reason:head[3],created,expires:created+172800,
    context,sources:context?.sources??[source(head[4],0),source(head[5],1)],title:[head[6],head[8]],summary:[head[7],head[9]],
    image:extra.image||null,correction:extra.correction||['',''],supporting:extra.supporting||'',
    primary:extra.primary||'',privatePerson:extra.privatePerson===true,mode,operation:extra.op,
    tips,runs:cues.runs,note:'',reasonHeld:''};
  check(clean(card.primary,550) && clean(card.supporting,550) && Array.isArray(card.correction) &&
    card.correction.length===2 && [...card.title,...card.summary,...card.correction].every(v=>clean(v,1400)));
  if(card.primary)check(/^https:\/\/[^\s<>\\]+$/.test(card.primary));
  return card;
}
export function publication(c) {
  const sources=[...c.sources];
  if(c.primary)sources.push({name:'Primary record',url:c.primary});
  if(c.supporting)sources.push({name:'Supporting record',url:c.supporting});
  const correction=['pull','correct'].includes(c.context?.action);
  return {id:'editor-'+c.key,kind:'approved',category:c.topic,date:c.context?.date||c.sources.map(s=>s.date).sort().at(-1),
    ...(c.image?{image:publicImage(c.image)}:{}),
    ...(correction?{correction:{date:c.context.date,text:c.correction}}:{}),
    title:c.title,summary:c.summary,sources};
}
function draftBody(issue,card,mode,op) {
  const prefix=norm(issue.body).split('### English\n')[0];
  const hints=norm(issue.body).match(cueMarker)?.[0]||'\n';
  const meta=pack({mode,op,primary:card.primary,privatePerson:card.privatePerson,
    supporting:card.supporting,correction:card.correction,image:card.image});
  return prefix+'### English\n'+card.title[0]+'\n\n'+card.summary[0]+'\n\n### ਪੰਜਾਬੀ\n'+card.title[1]+'\n\n'+
    card.summary[1]+'\n\n### Decision\nChief Editor console only.\n'+hints+'<!-- tpi-review:'+card.key+':'+card.stamp+
    ' -->\n<!-- tpi-edit:'+meta+' -->';
}
async function seal(env,claims) {
  const text=pack(claims);
  const key=await crypto.subtle.importKey('pkcs8',decode(env.CONSOLE_SIGNING_KEY),'Ed25519',false,['sign']);
  return text+'.'+encode(await crypto.subtle.sign('Ed25519',key,bytes(text)));
}
function client(env,fetcher) {
  check(env.GH_ISSUES && /^[\w.-]+\/[\w.-]+$/.test(env.GH_REPOSITORY),503,'unavailable');
  return async (path,patch,method=patch?'PATCH':'GET')=>{
    try{
      const r=await fetcher('https://api.github.com/repos/'+env.GH_REPOSITORY+path,{
        method,redirect:'manual',cache:'no-store',signal:AbortSignal.timeout(5500),
        headers:{'User-Agent':'index-console',Authorization:'Bearer '+env.GH_ISSUES,
          Accept:'application/vnd.github+json','Content-Type':'application/json'},body:patch?JSON.stringify(patch):undefined});
      check(r.ok && !r.redirected,503,'unavailable');
      return await r.json();
    }catch{throw new Denied(503,'unavailable')}
  };
}
async function restricted(api) {
  const [info,people]=await Promise.all([api(''),api('/collaborators?per_page=2')]);
  check(info.private===true && info.id===repo && info.owner.id===owner && info.subscribers_count<=1 &&
        people.length===1 && people[0].id===owner,403,'access');
}
async function deviceControl(api,env,generation) {
  const n=Number(env.DEVICE_ISSUE);
  check(n>0 && Number.isSafeInteger(n),503,'unavailable');
  const path='/issues/'+n;
  const control=await api(path);
  check(control.state==='open' && !control.pull_request && control.user.id===owner &&
    control.title==='[Console device]' && control.number===n,403,'device');
  const proof=await seal(env,{type:'device',repo,issue:n,generation});
  const marker='<!-- tpi-device:'+proof+' -->';
  if(control.body==='Register this device') {
    const saved=await api(path,{body:marker});
    check(saved.body===marker && saved.state==='open',403,'device');
  } else check(control.body===marker,403,'device');
}
async function queue(api){
  const cards=[];
  let skipped=0;
  for(let page=1;page<=10;page++){
    const list=await api('/issues?state=open&sort=created&direction=desc&per_page=50&page='+page);
    check(Array.isArray(list),503,'unavailable');
    for(const i of list) {
      if(!bot(i) || time(i.created_at)+172800<=now())continue;
      try{
        const c=await parse(i);
        cards.push({issue:c.issue,mode:c.mode,hash:c.revision,tier:assess(c).tier,title:c.title[0],sources:c.sources,
          expires:c.expires,created:c.created});
      }catch{skipped++}
    }
    if(list.length<50 || time(list.at(-1).created_at)+172800<=now())break;
    check(page<10,503,'unavailable');
  }
  cards.sort((a,b)=>b.tier.localeCompare(a.tier)||a.created-b.created);
  return {cards,skipped,at:now()};
}
async function load(issue,db){
  const c=await parse(issue);
  check(c.expires>now(),410,'expired');
  const notes=await sql(db,'SELECT note,reason FROM review_notes WHERE issue=?',c.issue).first();
  if(notes){c.note=notes.note;c.reasonHeld=notes.reason}
  return c;
}
async function assertion(row,proof,nonce,env) {
  check(proof?.authenticatorAttachment==='platform' && proof.id===row.credential,403,'device');
  const cd=unpack(proof.response.clientDataJSON);
  check(!cd.crossOrigin && !cd.topOrigin,403,'origin');
  const result=await verifyAuthenticationResponse({response:proof,expectedChallenge:nonce,expectedOrigin:env.ORIGIN,
    expectedRPID:new URL(env.ORIGIN).hostname,requireUserVerification:true,
    credential:{id:row.credential,publicKey:decode(row.public_key),counter:row.counter,transports:['internal']}});
  const info=result.authenticationInfo;
  check(result.verified && info.userVerified && info.credentialDeviceType==='singleDevice' && !info.credentialBackedUp,403,'device');
  check(await sql(env.DB,'UPDATE device SET counter=? WHERE session_hash=? AND counter=? AND revoked IS NULL RETURNING id',
    info.newCounter,row.session_hash,row.counter).first(),403,'device');
}
function edited(c,b) {
  const plain=v=>Array.isArray(v) && v.length===2 && v.every(x=>clean(x,1400) && x.trim()===x && x.length);
  check(plain(b.title) && plain(b.summary) && clean(b.primary,550) && (!b.primary || /^https:\/\/[^\s<>\\]+$/.test(b.primary)),422);
  const correction=b.correction??['',''],supporting=b.supporting??'';
  check(Array.isArray(correction) && correction.length===2 && correction.every(s=>clean(s,360)) &&
    clean(supporting,550) && (!supporting || (!c.sources.length && /^https:\/\/[^\s<>\\]+$/.test(supporting))),422);
  return {...c,title:b.title,summary:b.summary,primary:b.primary,privatePerson:b.privatePerson===true,correction,supporting,image:b.image||null};
}
async function record(db,c,b,event,digest) {
  await db.batch([
    sql(db,'INSERT OR IGNORE INTO review_log(operation,at,issue,content_hash,event) VALUES(?,?,?,?,?)',
        b.op,now(),c.issue,digest,event),
    sql(db,'INSERT INTO review_notes VALUES(?,?,?) ON CONFLICT(issue) DO UPDATE SET note=excluded.note,reason=excluded.reason',
        c.issue,b.note,b.reasonHeld)
  ]);
}
export async function snapshot(api){
  const pages=new Map();
  let at=0,total=0;
  for(let page=1;page<=8;page++){
    const items=await api('/issues?state=open&sort=updated&direction=desc&per_page=50&page='+page);
    check(Array.isArray(items),503,'unavailable');
    for(const item of items){
      if(item.pull_request || item.user?.id!==41898282 || item.user.login!=='github-actions[bot]' ||
         item.state!=='open' || !/^\[Console snapshot\](?: \d+)?$/.test(item.title))continue;
      const s=JSON.parse(item.body);
      if(s.at<at)continue;
      if(s.at>at){pages.clear();at=s.at;total=s.pages}
      check(Number.isSafeInteger(at) && at>0 && at<=now()+30 && s.pages===total && total<=30 &&
        Number.isSafeInteger(s.page) && s.page>=1 && s.page<=total && !pages.has(s.page) &&
        ['leads','published','events'].every(k=>Array.isArray(s[k])),503,'unavailable');
      pages.set(s.page,s);
    }
    if((total && pages.size===total)||items.length<50)break;
  }
  check(total && pages.size===total,503,'unavailable');
  const result={...pages.get(1)};
  for(const k of ['leads','published','events'])result[k]=Array.from({length:total},(_,i)=>pages.get(i+1)[k]).flat();
  return result;
}
function controlsOf(s){
  const {pause,polls,exit_windows}=s;
  check(typeof pause==='boolean' && Array.isArray(polls) && Array.isArray(exit_windows),503,'unavailable');
  return {pause,polls,exit_windows};
}
function validateSettings(data){
  const date=t=>typeof t==='string' && /^\d{4}-\d\d-\d\dT\d\d:\d\d:00\+05:30$/.test(t) &&
    Number.isFinite(Date.parse(t)) && new Date(Date.parse(t)+19800000).toISOString().slice(0,19)===t.slice(0,19);
  check(data && Object.keys(data).length===3 && typeof data.pause==='boolean' &&
    Array.isArray(data.polls) && data.polls.length<=40 && data.polls.every(date) &&
    Array.isArray(data.exit_windows) && data.exit_windows.length<=40 &&
    data.exit_windows.every(a=>Array.isArray(a) && a.length===2 && a.every(date) && a[0]<a[1]),422);
}
export async function pullInbox(env,fetcher=fetch) {
  const api=client(env,fetcher);
  await restricted(api);
  const [index,inbox]=await Promise.all([snapshot(api),queue(api)]);
  return {cards:inbox.cards,events:index.events,scanFailed:index.scanFailed===true || now()-index.at>4*3600};
}
async function commandRequest(req,path,b,env,id,api){
  const db=env.DB,n=Number(env.REQUEST_ISSUE);
  check(Number.isSafeInteger(n)&&n>0&&n!==Number(env.DEVICE_ISSUE),503,'unavailable');
  const {action,topic,target,hash:digest,op}=b;
  check(['draft','new','correct','pull','remove','settings'].includes(action)&&/^[\w-]{32,64}$/.test(op) &&
    typeof target==='string' && clean(target,180) && typeof digest==='string' &&
    (action==='settings'?topic==='controls':['politics','economy','statistics','elections'].includes(topic)),422);
  const settings=action==='settings'?b.settings:null;
  const row=await session(req,db,id);
  check(row,401,'session');
  const binding=await hash(canonical([row.session_hash,n,op,action,target,digest,topic,settings]));
  const url='/issues/'+n;
  const item=await api(url);
  check(item.number===n && item.state==='open' && item.user.id===owner && !item.pull_request &&
    item.title==='[Console requests]',403,'device');
  const remember=async()=>{
    await sql(db,'INSERT OR IGNORE INTO desk_requests VALUES(?,?,?,?,?)',op,now(),action,target,digest).run();
    return {queued:true};
  };
  const old=await sql(db,'SELECT * FROM desk_requests WHERE operation=?',op).first();
  if(old){check(old.action===action && old.digest===digest && old.target===target,409);return {queued:true}}
  if(item.body==='Processed '+op)return remember();
  if(item.body!=='Ready' && !/^Processed [\w-]{32,64}$/.test(item.body)){
    const marker=item.body.match(/^<!-- tpi-request:([\w-]+)\.([\w-]+) -->$/);
    check(marker,409,'pending');
    const prev=unpack(marker[1]);
    check(await seal(env,prev)===marker[1]+'.'+marker[2],409);
    if(prev.op===op && prev.until>now())return remember();
    check(prev.until<=now(),409,'pending');
  }
  const s=await snapshot(api);
  if(action==='settings'){
    validateSettings(settings);
    check(!target && digest===await hex(canonical(controlsOf(s))),409);
    check(digest!==await hex(canonical(settings)),422);
  }else if(action==='new')check(!target && !digest,422);
  else{
    const record=(action==='draft'?s.leads:s.published).find(r=>r.id===target);
    check(record && record.hash===digest && record.topic===topic,409);
  }
  if(path==='/api/prepare'){
    const nonce=await challenge(db,id,'editorial',binding);
    return {options:await generateAuthenticationOptions({rpID:new URL(env.ORIGIN).hostname,challenge:decode(nonce),
      allowCredentials:[{id:row.credential,transports:['internal']}],userVerification:'required',timeout:90000})};
  }
  await consume(db,id,b.challenge,'editorial',binding);
  await assertion(row,b.proof,b.challenge,env);
  const generation=await hex(row.generation);
  await deviceControl(api,env,generation);
  const lock=randomLock();
  check(await sql(db,'INSERT INTO review_writes VALUES(?,?,?) ON CONFLICT(issue) DO UPDATE SET operation=excluded.operation,until_time=excluded.until_time WHERE until_time<=? RETURNING issue',
    n,lock,now()+45,now()).first(),409,'pending');
  try{
    const fresh=await api(url);
    check(fresh.body===item.body && fresh.updated_at===item.updated_at && fresh.state==='open' &&
      fresh.title===item.title && fresh.user.id===owner,409);
    check((await session(req,db,id))?.session_hash===row.session_hash,401,'session');
    const at=now(),packet=await seal(env,{type:'request',repo,issue:n,op,at,until:at+900,generation,action,target,hash:digest,topic,settings});
    const body='<!-- tpi-request:'+packet+' -->';
    const saved=await api(url,{body});
    check(saved.number===n && saved.body===body,409);
    return await remember();
  }finally{
    await sql(db,'DELETE FROM review_writes WHERE issue=? AND operation=?',n,lock).run();
  }
}
export async function review(req,path,body,env,id,fetcher) {
  const db=env.DB;
  const api=client(env,fetcher);
  await throttle(db,'review',35,60);
  await restricted(api);
  if(path==='/api/prepare'||path==='/api/submit')return commandRequest(req,path,body,env,id,api);
  if(path==='/api/settings'){
    const s=await snapshot(api),settings=controlsOf(s);
    return {...settings,at:s.at,hash:await hex(canonical(settings))};
  }
  if(path==='/api/leads'||path==='/api/published'){
    const {at,leads,published}=await snapshot(api);
    return {at,rows:path==='/api/leads'?leads:published};
  }
  if(path==='/api/queue')return queue(api);
  const n=body.issue;
  check(Number.isSafeInteger(n) && n>0);
  const url='/issues/'+n;
  if(path==='/api/card')return {card:await load(await api(url),db)};
  if(path==='/api/photo'){await load(await api(url),db);return photo(db,body)}
  const {op,action}=body;
  check(typeof op==='string' && /^[\w-]{32,64}$/.test(op) &&
    ['saved','held','rejected','queued'].includes(action) && typeof body.note==='string' &&
    body.note.length<=1500 && clean(body.reasonHeld,240),422);
  check(action!=='held'||body.reasonHeld.trim().length,422);
  const lock=randomLock();
  check(await sql(db,'INSERT INTO review_writes VALUES(?,?,?) ON CONFLICT(issue) DO UPDATE SET operation=excluded.operation,until_time=excluded.until_time WHERE until_time<=? RETURNING issue',
    n,lock,now()+45,now()).first(),409);
  try {
    const existing=await sql(db,'SELECT event FROM review_log WHERE issue=? AND operation=?',n,op).first();
    if(existing)return {event:existing.event,replayed:true};
    const issue=await api(url);
    const rejected=issue.title?.startsWith('[Rejected] ');
    const c=await load(rejected?{...issue,title:'[Review] retry'}:issue,db);
    const digest=async card=>hex(canonical(publication(card)));
    if(c.operation===op && (c.mode===action || rejected && action==='rejected')){
      await record(db,c,body,action,await digest(c));
      return {event:action,replayed:true};
    }
    check(!rejected && c.revision===body.revision,409);
    const row=await session(req,db,id);
    check(row,401,'session');
    const next=action==='saved'?edited(c,body):c;
    if(action==='saved'||action==='queued')await validateImage(db,n,next.image);
    let content=draftBody(issue,next,action==='rejected'?'held':action,op);
    if(action==='queued'){
      check(c.mode==='saved' && complete(c,body),422);
      const binding=await hash(canonical([row.session_hash,n,c.revision,op,body.checks,body.confirm,body.read]));
      if(path==='/api/confirm'){
        const nonce=await challenge(db,id,'publication',binding);
        return {options:await generateAuthenticationOptions({rpID:new URL(env.ORIGIN).hostname,challenge:decode(nonce),
          allowCredentials:[{id:row.credential,transports:['internal']}],userVerification:'required',timeout:90000})};
      }
      await consume(db,id,body.challenge,'publication',binding);
      await assertion(row,body.proof,body.challenge,env);
      const generation=await hex(row.generation);
      await deviceControl(api,env,generation);
      const tier=assess(c).tier;
      const photos=await transferImage(api,db,c);
      const claims={type:'approve',photos,repo,issue:n,key:c.key,stamp:c.stamp,op,generation,tier,
        revision:c.revision,body:await hex(content),content:await digest(c),checked:body.checks,
        read:body.read===true,typed:body.confirm==='PUBLISH',at:now(),until:Math.min(now()+900,c.expires)};
      content+=command+await seal(env,claims)+' -->';
    }
    const fresh=await api(url);
    check(bot(fresh) && fresh.number===n && fresh.title===issue.title && fresh.body===issue.body &&
      ((action==='queued' && c.image) || fresh.updated_at===issue.updated_at) && now()<c.expires,409);
    check((await session(req,db,id))?.session_hash===row.session_hash,401,'session');
    const result=await api(url,{body:content,...(action==='rejected'?{title:'[Rejected] '+c.key}:{})});
    check(result.number===n && norm(result.body)===content,409);
    await record(db,next,body,action,await digest(next));
    return {event:action};
  }finally{
    await sql(db,'DELETE FROM review_writes WHERE issue=? AND operation=?',n,lock).run();
  }
}
function randomLock(){return crypto.randomUUID()}
