// Synthetic local events and ephemeral keys. All push traffic terminates in memory.
import assert from 'node:assert/strict';
import test from 'node:test';
import {readFileSync} from 'node:fs';
import {createDecipheriv,createECDH,hkdfSync,randomBytes} from 'node:crypto';
import {runInNewContext} from 'node:vm';
import {jwtVerify} from 'jose';
import {memory} from './fixture.mjs';
import {now,random,hash,encode} from '../src/common.mjs';
import {alerts,notify,recordEvent} from '../src/alerts.mjs';
import {sendPush} from '../src/webpush.mjs';
import {csv} from '../public/alerts.mjs';

const ecdh=()=>{const key=createECDH('prime256v1');key.generateKeys();return key};
const issue=(id,tier='B')=>({issue:id,tier,created:now(),expires:now()+172800,mode:'pending',title:'Private fictional title'});
const snapshot=(cards=[],events=[],scanFailed=false)=>({cards,events,scanFailed});
const digest='a'.repeat(64);
async function example(){
  const db=memory(),store=db.store;
  for(const [table,file] of [['photo_log','0003_photos'],['signals','0004_alerts']]){
    if(!store.prepare("SELECT 1 FROM sqlite_master WHERE name=?").get(table))
      store.exec(readFileSync('migrations/'+file+'.sql','utf8'));
  }
  const id=random(),cookie=random(),vapid=ecdh(),ua=ecdh(),auth=randomBytes(16);
  const subscription={endpoint:'https://web.push.apple.com/fictional-test-endpoint',
    keys:{auth:encode(auth),p256dh:encode(ua.getPublicKey())}};
  store.prepare('INSERT INTO device VALUES(1,?,?,?,?,?,?,?,NULL,?,?,?)')
    .run(random(),id,random(),random(),0,random(),now(),await hash(cookie),now(),now());
  const env={DB:db,VAPID_PUBLIC:encode(vapid.getPublicKey()),VAPID_PRIVATE:encode(Buffer.from(
    vapid.getPrivateKey().toString('hex').padStart(64,'0'),'hex')),VAPID_SUBJECT:'https://example.invalid/',PUSH_KEY:random()};
  const req=new Request('https://fiction.invalid/',{headers:{cookie:'__Host-editor='+cookie}});
  const api=(action,data={})=>alerts(req,{action,...data},env,id);
  function decrypt(body){
    const raw=Buffer.from(body),as=raw.subarray(21,86),salt=raw.subarray(0,16);
    const ikm=hkdfSync('sha256',ua.computeSecret(as),auth,Buffer.concat([Buffer.from('WebPush: info\0'),ua.getPublicKey(),as]),32);
    const derive=(name,n)=>hkdfSync('sha256',ikm,salt,'Content-Encoding: '+name+'\0',n);
    const cipher=createDecipheriv('aes-128-gcm',derive('aes128gcm',16),derive('nonce',12));
    cipher.setAuthTag(raw.subarray(-16));
    const data=Buffer.concat([cipher.update(raw.subarray(86,-16)),cipher.final()]);
    return data.toString().replace(/\x02\x00*$/,'');
  }
  return {api,env,store,vapid,subscription,decrypt};
}
test('encrypted, generic push to the registered device only, with independently verified VAPID',async()=>{
  const {api,env,store,vapid,subscription,decrypt}=await example();
  assert.equal((await api('inbox')).enabled,false);
  await api('subscribe',{subscription});
  const stored=store.prepare('SELECT * FROM push_device').get();
  assert.ok(!JSON.stringify(stored).includes(subscription.endpoint));
  assert.ok(!JSON.stringify(stored).includes(subscription.keys.auth));
  let captured;
  const snapshotData=snapshot([issue(2,'C')]);
  const fake=async(url,options)=>{captured={url,options};return new Response(null,{status:201})};
  await notify(env,snapshotData,fake);
  assert.ok(captured && captured.url===subscription.endpoint);
  const {options}=captured;
  assert.equal(options.redirect,'manual');
  assert.equal(options.body.byteLength,134);
  assert.equal(decrypt(options.body),'New sensitive card');
  const key=await crypto.subtle.importKey('raw',vapid.getPublicKey(),{name:'ECDSA',namedCurve:'P-256'},false,['verify']);
  const token=options.headers.Authorization.split('t=')[1].split(',')[0];
  await jwtVerify(token,key,{audience:'https://web.push.apple.com',algorithms:['ES256']});
  captured=null;
  await notify(env,snapshotData,fake);
  assert.ok(!captured);
  await assert.rejects(sendPush(env,stored,'Private fictional title',fake));
  const log=await api('export');
  assert.deepEqual(log.entries.map(e=>e.event).sort(),['created','enrolled','push_on','push_sent']);
  assert.ok(!JSON.stringify(log).includes('fictional'));
  store.exec('UPDATE device SET revoked=1');
  await assert.rejects(api('inbox'),{status:401});
  await notify(env,snapshot([issue(3)]),fake);
  assert.ok(!captured);
  assert.equal(store.prepare('SELECT count(*) AS n FROM push_device').get().n,0);
});
test('only permitted endpoints, no redirect forwarding, retry delivery failures, stop after opt-out or expired endpoint',async()=>{
  const {api,env,store,subscription}=await example();
  for(const endpoint of ['https://example.invalid/fake-endpoint','https://web.push.apple.com.evil.invalid/endpoint-999'])
    await assert.rejects(api('subscribe',{subscription:{...subscription,endpoint}}),{status:422});
  await api('subscribe',{subscription});
  const cards=snapshot([issue(4)]);
  let calls=0;
  const fake=async()=>new Response(null,{status:++calls===1?503:410});
  await notify(env,cards,fake);
  await notify(env,cards,fake);
  assert.equal(calls,1);
  store.exec('UPDATE deliveries SET lease=0');
  await notify(env,cards,fake);
  assert.equal(calls,2);
  assert.equal((await api('inbox')).enabled,false);
  await api('subscribe',{subscription});
  await api('unsubscribe');
  await notify(env,snapshot([issue(5)]),fake);
  assert.equal(calls,2);
  assert.equal((await api('inbox')).enabled,false);
});
test('expiry reminders, failures, rechecks and editor actions are idempotent, searchable and private',async()=>{
  const {api,env,store}=await example();
  const t=now();
  const events=['published','recheck_pass','recheck_fail','corrected','withdrawn','pause'].map((event,i)=>
    ({id:String(i),event,at:t,card:'story-9',hash:digest,note:'private fictional text'}));
  const data=snapshot([{...issue(6),created:t-170000,expires:t+2800},
    {...issue(7),created:t-172801,expires:t-1}],events,true);
  await notify(env,data);
  await notify(env,data);
  const inbox=await api('inbox');
  assert.deepEqual(inbox.entries.map(r=>r.message).sort(),['Card expiring','New card','Re-check failed','Scan failing']);
  for(const name of ['saved','held','rejected','queued'])
    store.prepare('INSERT INTO review_log(operation,at,issue,content_hash,event) VALUES(?,?,?,?,?)').run(random(),t,6,digest,name);
  store.prepare('INSERT INTO photo_log(at,issue,digest) VALUES(?,?,?)').run(t,6,digest);
  store.exec("INSERT INTO activity(at,event,note) VALUES(unixepoch(),'denied','access'),(unixepoch(),'login','device')");
  const all=await api('export'),rows=all.entries;
  for(const name of ['created','expired','expiring','rechecked','recheck_failed','published','withdrawn','corrected','scan_failed',
    'pause','saved','held','rejected','queued','image','denied','login'])
    assert.equal(rows.filter(r=>r.event===name).length,1);
  assert.equal((await api('log',{query:'recheck'})).entries.length,2);
  assert.ok(!csv(rows).includes('private fictional'));
  assert.ok(csv([{at:t,event:'=bad'}]).includes("'=bad"));
  assert.throws(()=>store.exec("UPDATE signals SET note='changed'"));
  assert.throws(()=>store.exec('DELETE FROM signals'));
  await assert.rejects(recordEvent(env.DB,{event:'published',at:t,id:'test',card:'<b>injection</b>'}));
});
test('a failed recheck sends only the approved generic notification',async()=>{
  const {api,env,subscription,decrypt}=await example();
  await api('subscribe',{subscription});
  const data=snapshot([],[{id:'fiction',event:'recheck_fail',card:'fictional-8',at:now(),hash:digest}]);
  let text;
  await notify(env,data,async(url,opts)=>{text=decrypt(opts.body);return new Response(null,{status:201})});
  assert.equal(text,'Re-check failed');
});
test('service worker ignores arbitrary push content and opens only the protected root',async()=>{
  let shown,target;
  const handlers={};
  const self={addEventListener:(event,fn)=>handlers[event]=fn,registration:{showNotification:async(title,data)=>{shown=data}},
    location:{origin:'https://editor.example.invalid'},clients:{openWindow:async url=>{target=url}}};
  runInNewContext(readFileSync('public/push.js','utf8'),{self,URL});
  handlers.push({data:{text:()=>'<script>bad</script>'},waitUntil(){}});
  assert.equal(shown.body,'Open the editorial inbox');
  assert.equal(shown.actions,undefined);
  handlers.notificationclick({notification:{close(){}},waitUntil(){}});
  assert.equal(target,'https://editor.example.invalid/');
});
