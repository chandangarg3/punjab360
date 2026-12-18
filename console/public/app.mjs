import {alertDesk} from './alerts.mjs';
import {controlPanel} from './controls.mjs';
import {reviewDesk} from './review.mjs';
import {storyDesk,verifyDevice} from './stories.mjs';
const $=id=>document.getElementById(id);
const text=(id,value)=>$(id).textContent=value;
const bytes=s=>new TextEncoder().encode(s);
const encode=b=>btoa(String.fromCharCode(...new Uint8Array(b))).replaceAll('+','-').replaceAll('/','_').replace(/=+$/,'');
const decode=s=>Uint8Array.from(atob(s.replaceAll('-','+').replaceAll('_','/')),c=>c.charCodeAt(0));
const sign=async s=>encode(await crypto.subtle.sign({name:'ECDSA',hash:'SHA-256'},keys.privateKey,bytes(s)));
const date=value=>value?new Intl.DateTimeFormat('en-IN',{timeZone:'Asia/Kolkata',day:'numeric',month:'short',year:'numeric',
  hour:'2-digit',minute:'2-digit',hourCycle:'h23'}).format(new Date(value)):'Unavailable';
let keys,stage,busy=false,view='home',before,epoch=0;

async function keyPair(create) {
  const db=await new Promise((ok,fail)=>{
    const req=indexedDB.open('index-device',1);
    req.onupgradeneeded=()=>req.result.createObjectStore('device');
    req.onsuccess=()=>ok(req.result);
    req.onerror=()=>fail(new Error('device'));
  });
  try {
    const read=()=>new Promise((ok,fail)=>{
      const req=db.transaction('device').objectStore('device').get('binding');
      req.onsuccess=()=>ok(req.result);
      req.onerror=()=>fail(new Error('device'));
    });
    const existing=await read();
    if(existing)return existing;
    if(!create)throw new Error('device');
    const generated=await crypto.subtle.generateKey({name:'ECDSA',namedCurve:'P-256'},false,['sign','verify']);
    await new Promise((ok,fail)=>{
      const tx=db.transaction('device','readwrite');
      tx.oncomplete=ok;
      tx.onabort=()=>fail(new Error('device'));
      tx.objectStore('device').add(generated,'binding');
    });
    return await read();
  } finally { db.close(); }
}

async function api(action,data={},signed=false) {
  const version=epoch;
  const path='/api/'+action, body=JSON.stringify(data);
  const headers={'Content-Type':'application/json','X-Console':'1'};
  if(signed) {
    const digest=encode(await crypto.subtle.digest('SHA-256',bytes(body)));
    headers['X-Device-Proof']=await sign(JSON.stringify([location.origin,'POST',path,digest]));
  }
  const r=await fetch(path,{method:'POST',headers,body,cache:'no-store',redirect:'error',credentials:'same-origin',
    signal:AbortSignal.timeout(['decision','photo'].includes(action)?55000:15000)});
  if(version!==epoch)throw new Error('expired');
  if (!r.headers.get('content-type')?.includes('application/json'))throw new Error('access');
  const out=await r.json();
  if(!r.ok)throw new Error(out.error==='pending'?'pending':({409:'revision',410:'expired',422:'invalid'})[r.status]||out.error||'denied');
  return out;
}
async function request(action,data={},start=null) {
  const proof=start||await api('start');
  if(proof.step!=='resume')throw new Error('session');
  return api(action,{...data,nonce:proof.nonce},true);
}
function clearPrivate() {
  epoch++;
  review.clear();
  stories.clear();notices.clear();controls.clear();text('waiting','');
  $('desk').hidden=$('entry').hidden=$('retry').hidden=true;
  $('events').replaceChildren();
  for(const name of ['condition','asof','attempt','success','health','primary','failures','edition','pause'])text(name,'');
  $('login').reset();
  stage=keys=before=null;
}
async function safely(fn) {
  if(busy)return;
  busy=true;
  const version=epoch;
  const buttons=Array.from(document.querySelectorAll('button,input,textarea,select')).filter(b=>!b.disabled);
  buttons.forEach(b=>b.disabled=true);
  try {
    text('message','');
    await fn();
  } catch(e) {
    if(epoch!==version)return;
    clearPrivate();
    const messages={access:'Access expired. Reload to sign in again.',device:'This installation is unavailable. Use the enrolled device or start private recovery.',
      synced:'This passkey can sync to other devices. No phone was registered. Choose a device-only passkey if your phone offers one.',
      session:'Session expired. Unlock this device again.',verification:'Verification failed. Check your sign-in details and device.',
      limit:'Too many attempts. Wait a few minutes before retrying.',origin:'Open the console directly on the registered device.'};
    text('message',messages[e.message]||'Connection or verification unavailable. Reconnect and try again.');
    $('retry').hidden=false;
  } finally {busy=false;buttons.forEach(b=>b.disabled=false);review.refresh()}
}
function act(fn){
  return safely(async()=>{
    try{await fn()}catch(e){
        const error={revision:'This record changed. Refresh and check the latest version before saving again.',
          pending:'An earlier request is still processing. Refresh before retrying.',
        expired:'This card expired. Return to the queue.',invalid:'Check the copy, evidence and checklist.',
        unavailable:'Review service unavailable. Retry when connected.',limit:'Too many requests. Try again shortly.',
          NotAllowedError:'Device confirmation cancelled.',TypeError:'Connection interrupted. Retry to check your save.',
          AbortError:'Request interrupted. Retry to check your save.',TimeoutError:'No response yet. Retry to check your save.'};
      const msg=error[e.message]||error[e.name];
      if(!msg)throw e;
      text('message',msg);$('message').scrollIntoView({block:'nearest'});
    }
  });
}
const confirmDevice=options=>verifyDevice(options,encode,decode);
const review=reviewDesk({request,date,encode,act,confirmDevice});
const stories=storyDesk({request,date,encode,act,confirmDevice});
const notices=alertDesk({request,date,act,decode});
const controls=controlPanel({stories,act});
async function begin() {
  if (!window.PublicKeyCredential || !window.isSecureContext || !crypto.subtle)throw new Error('device');
  const result=await api('start');
  keys=await keyPair(result.step==='enrol');
  if(result.step==='resume')return display('home',result);
  stage=result;
  const first=result.step==='enrol';
  text('entryTitle',first?'Enrol this phone':'Welcome back');
  text('guidance',first?'Install the app first. Only this installation can open the private desk. Use a device-bound credential.':
    'Verify with this phone to open the private desk.');
  $('fields').hidden=!first;
  for(const el of $('fields').querySelectorAll('input'))el.required=first;
  text('enter',first?'Register this device':'Unlock this device');
  $('entry').hidden=false;
}
async function login() {
  const first=stage.step==='enrol';
  const installation=encode(await crypto.subtle.exportKey('spki',keys.publicKey));
  // A phone may spend more than two minutes in a password manager.
  const fresh=await api('start');
  if(fresh.step!==stage.step || fresh.salt!==stage.salt)throw new Error('session');
  const input={nonce:fresh.nonce,installation};
  if(first){
    const key=await crypto.subtle.importKey('raw',bytes($('password').value),'PBKDF2',false,['deriveBits']);
    input.proof=encode(await crypto.subtle.deriveBits({name:'PBKDF2',hash:'SHA-256',
      iterations:600000,salt:decode(stage.salt)},key,256));
    input.user=$('user').value;
    input.activation=$('activation').value;
    $('login').reset();
  }
  const {publicKey,step}=await api('options',input);
  if(step!==stage.step)throw new Error('device');
  const nonce=publicKey.challenge;
  publicKey.challenge=decode(nonce);
  if(first)publicKey.user.id=decode(publicKey.user.id);
  for(const c of publicKey.allowCredentials||[])c.id=decode(c.id);
  const c=first?await navigator.credentials.create({publicKey}):await navigator.credentials.get({publicKey});
  const response={id:c.id,type:c.type,rawId:encode(c.rawId),authenticatorAttachment:c.authenticatorAttachment,
    clientExtensionResults:c.getClientExtensionResults(),response:{}};
  for(const f of ['clientDataJSON','attestationObject','authenticatorData','signature','userHandle']){
    if(c.response[f])response.response[f]=encode(c.response[f]);
  }
  const result=await api('finish',{nonce,installation,response,signature:await sign(nonce)});
  if(result.enrolled){
    await begin();
    text('message','Device registered. Verify once to finish signing in.');
  } else await display('home');
}
function overview(data) {
  const w=data.waiting;
  text('waiting',w?w.sensitive+' sensitive · '+w.other+' routine · '+w.soon+' expiring soon'+(w.skipped?' · Some cards unavailable':''):'Queue status unavailable.');
  const {live,edition,jobs}=data;
  const stale=live && (!live.checked || data.at-Date.parse(live.checked)/1000>3*3600);
  const gaps=[live,edition,jobs].some(x=>!x) || !live.attempt || !jobs.primarySuccess || !edition.checked;
  text('condition',gaps?'Some status checks are unavailable':stale?'Official check is overdue':
    live.healthy<live.total || edition.healthy<edition.total || jobs.failures?'Checks need attention':'No failures reported');
  text('asof','Retrieved '+date(data.at*1000));
  text('attempt',date(live?.attempt));
  text('success',date(live?.checked));
  text('health',live?live.healthy+' of '+live.total:'Unavailable');
  text('primary',date(jobs?.primarySuccess));
  text('failures',jobs?.failures??'Unavailable');
  text('edition',date(edition?.checked));
  text('pause',data.pauseAtBuild===null?'PAUSE setting unavailable':
    'PAUSE was '+(data.pauseAtBuild?'on':'off')+' in this build. Live setting unverified.');
  if(data.controls)text('pause','PAUSE '+(data.controls.pause?'on':'off')+' · desk receipt '+date(data.controls.at*1000)+' IST');
}
const labels={created:'Card created',expiring:'Expiring soon',published:'Released by desk',corrected:'Correction recorded',rechecked:'Recheck passed',recheck_failed:'Recheck failed',withdrawn:'Withdrawn',pause:'Desk settings changed',push_on:'Push enabled',push_off:'Push disabled',push_sent:'Push accepted',push_failed:'Push failed',scan_failed:'Scan failed',image:'Image uploaded',saved:'Draft saved',held:'Story held',rejected:'Story rejected',queued:'Approval sent to desk',
  enrolled:'Device registered',login:'Signed in',logout:'Signed out',denied:'Access denied',
  expired:'Session expired',revoked:'Device revoked',scan_unavailable:'Check unavailable'};
function log(data,append) {
  if(!append)$('events').replaceChildren();
  for (const row of data.entries) {
    const item=document.createElement('li'), label=document.createElement('strong'),time=document.createElement('time');
    label.textContent=labels[row.event]||'Console event';
    if(row.event==='denied')label.textContent+=' · '+row.note;
    if(row.event==='request')label.textContent='Desk request · '+row.note;
    if(/^\d+$/.test(row.note))label.textContent+=' · #'+row.note;
    time.dateTime=new Date(row.at*1000).toISOString();
    time.textContent=date(row.at*1000);
    item.append(label,time);
    $('events').append(item);
    before=row.seq;
  }
  $('older').hidden=!data.more;
}
const titles={home:'Newsroom status',queue:'Review queue',leads:'Story leads',published:'Published stories',inbox:'Inbox',settings:'Desk settings',log:'Activity log'};
async function display(tab,proof=null) {
  const home=tab==='home';
  const data=tab==='inbox'?null:await request(tab,{},proof);
  review.clear();
  stories.clear();notices.clear();controls.clear();
  const library=['leads','published'].includes(tab);
  if(tab==='inbox')await notices.load();
  else if(tab==='settings')controls.show(data);
  else if(home)overview(data);else if(tab==='queue')await review.list(data);else if(library)stories.show(data,tab);else log(data,false);
  view=tab;
  for (const name of Object.keys(titles)) {
    if(tab===name)$(name+'Tab').setAttribute('aria-current','page');
    else $(name+'Tab').removeAttribute('aria-current');
  }
  text('title',titles[tab]);
  $('library').hidden=!library;
  $('noticeBox').hidden=tab!=='inbox';
  $('settings').hidden=tab!=='settings';
  $('home').hidden=!home;
  $('history').hidden=tab!=='log';
  $('queue').hidden=tab!=='queue';
  $('entry').hidden=$('retry').hidden=true;
  $('desk').hidden=false;
  $('title').focus({preventScroll:true});
}
$('login').onsubmit=e=>{e.preventDefault();safely(login)};
for(const tab of Object.keys(titles))$(tab+'Tab').onclick=()=>{if(review.leave())act(()=>display(tab))};
$('refresh').onclick=()=>{if(review.leave())act(()=>view==='queue'?review.reload():display(view))};
$('older').onclick=()=>safely(async()=>log(await request('log',{before}),true));
$('retry').onclick=()=>location.reload();
$('logout').onclick=()=>review.leave()&&safely(async()=>{
  await request('logout');
  clearPrivate();
  text('message','Signed out. Your phone remains registered.');
  $('retry').hidden=false;
});
window.addEventListener('pagehide',clearPrivate);
window.addEventListener('pageshow',e=>{if(e.persisted)location.reload()});
let locked=false;
function conceal(){
  if(review.active() && !$('desk').hidden){
    locked=true;$('desk').hidden=true;text('message','Reconnect to verify access.');return;
  }
  if(!locked){clearPrivate();text('message','Offline. Reconnect to verify access.');$('retry').hidden=false}
}
function resume(){
  if(!locked || document.hidden || !navigator.onLine)return;
  if(busy){setTimeout(resume,250);return}
  locked=false;
  safely(async()=>{await request('queue');if(!document.hidden)$('desk').hidden=false});
}
window.addEventListener('offline',conceal);
window.addEventListener('online',resume);
document.addEventListener('visibilitychange',()=>{
  if(review.active() || locked){if(document.hidden)conceal();else resume();return}
  if(document.hidden && !$('desk').hidden){clearPrivate();$('retry').hidden=false}
  else if(!document.hidden && $('retry').hidden===false && navigator.onLine && !$('message').textContent)location.reload();
});
if('serviceWorker' in navigator)navigator.serviceWorker.register('/sw.js').catch(()=>{});
safely(begin);
