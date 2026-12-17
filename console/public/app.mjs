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
    signal:AbortSignal.timeout(15000)});
  if(version!==epoch)throw new Error('expired');
  if (!r.headers.get('content-type')?.includes('application/json'))throw new Error('access');
  const out=await r.json();
  if(!r.ok)throw new Error(out.error||'denied');
  return out;
}
async function request(action,data={},start=null) {
  const proof=start||await api('start');
  if(proof.step!=='resume')throw new Error('session');
  return api(action,{...data,nonce:proof.nonce},true);
}
function clearPrivate() {
  epoch++;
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
  const buttons=document.querySelectorAll('button');
  buttons.forEach(b=>b.disabled=true);
  try {
    text('message','');
    await fn();
  } catch(e) {
    if(epoch!==version)return;
    clearPrivate();
    const messages={access:'Access expired. Reload to sign in again.',device:'This installation is unavailable. Use the enrolled device or start private recovery.',
      session:'Session expired. Unlock this device again.',verification:'Verification failed. Check your sign-in details and device.',
      limit:'Too many attempts. Wait a few minutes before retrying.',origin:'Open the console directly on the registered device.'};
    text('message',messages[e.message]||'Connection or verification unavailable. Reconnect and try again.');
    $('retry').hidden=false;
  } finally {busy=false;buttons.forEach(b=>b.disabled=false)}
}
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
}
const labels={enrolled:'Device registered',login:'Signed in',logout:'Signed out',denied:'Access denied',
  expired:'Session expired',revoked:'Device revoked',scan_unavailable:'Check unavailable'};
function log(data,append) {
  if(!append)$('events').replaceChildren();
  for (const row of data.entries) {
    const item=document.createElement('li'), label=document.createElement('strong'),time=document.createElement('time');
    label.textContent=labels[row.event]||'Console event';
    if(row.event==='denied')label.textContent+=' · '+row.note;
    time.dateTime=new Date(row.at*1000).toISOString();
    time.textContent=date(row.at*1000);
    item.append(label,time);
    $('events').append(item);
    before=row.seq;
  }
  $('older').hidden=!data.more;
}
async function display(tab,proof=null) {
  const home=tab==='home';
  const data=await request(tab,{},proof);
  if(home)overview(data);else log(data,false);
  view=tab;
  for (const name of ['home','log']) {
    if(tab===name)$(name+'Tab').setAttribute('aria-current','page');
    else $(name+'Tab').removeAttribute('aria-current');
  }
  text('title',home?'Newsroom status':'Activity log');
  $('home').hidden=!home;
  $('history').hidden=home;
  $('entry').hidden=$('retry').hidden=true;
  $('desk').hidden=false;
  $('title').focus({preventScroll:true});
}
$('login').onsubmit=e=>{e.preventDefault();safely(login)};
$('homeTab').onclick=()=>safely(()=>display('home'));
$('logTab').onclick=()=>safely(()=>display('log'));
$('refresh').onclick=()=>safely(()=>display(view));
$('older').onclick=()=>safely(async()=>log(await request('log',{before}),true));
$('retry').onclick=()=>location.reload();
$('logout').onclick=()=>safely(async()=>{
  await request('logout');
  clearPrivate();
  text('message','Signed out. Your phone remains registered.');
  $('retry').hidden=false;
});
window.addEventListener('pagehide',clearPrivate);
window.addEventListener('pageshow',e=>{if(e.persisted)location.reload()});
window.addEventListener('offline',()=>{clearPrivate();text('message','Offline. Reconnect to verify access.');$('retry').hidden=false});
document.addEventListener('visibilitychange',()=>{
  if(document.hidden && !$('desk').hidden){clearPrivate();$('retry').hidden=false}
  else if(!document.hidden && $('retry').hidden===false && navigator.onLine && !$('message').textContent)location.reload();
});
if('serviceWorker' in navigator)navigator.serviceWorker.register('/sw.js').catch(()=>{});
safely(begin);
