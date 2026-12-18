// Fictional C1 access, session and log checks. Never read real secrets.
import test from 'node:test';
import assert from 'node:assert/strict';
import {fixture} from './fixture.mjs';
import {now,encode,bytes,hash,random,audit} from '../src/common.mjs';
import {status} from '../src/status.mjs';
const f=await fixture();
const {call,env,jwt}=f;
test('every shell and endpoint requires the correct Access JWT',async()=>{
  for(const path of ['/','/app.mjs','/sw.js','/brand/mark.svg','/manifest.webmanifest','/index-192.png','/brand/social-avatar.png','/api/home']){
    assert.equal((await call(path,null,{'Cf-Access-Jwt-Assertion':''})).status,401);
  }
  for(const claim of [{email:'other@example.invalid'},{iss:'https://other.example.invalid'},{aud:'other'},
    {type:'org'},{exp:now()-1},{nbf:now()+60},{sub:''}]) {
    const r=await call('/',null,{'Cf-Access-Jwt-Assertion':await jwt(claim)});
    assert.ok([401,403].includes(r.status));
  }
  assert.equal((await call('/',null,{'Cf-Access-Jwt-Assertion':'invalid'})).status,401);
  assert.equal((await call('/.dev.vars')).status,404);
  assert.equal((await call('/api/publish',{})).status,404);
  const page=await call('/');
  assert.equal(page.status,200);
  assert.match(page.headers.get('cache-control'),/no-store/);
  assert.match(page.headers.get('content-security-policy'),/frame-ancestors 'none'/);
  assert.doesNotMatch(await page.text(),/example.invalid/);
});
test('same-origin JSON, method, request limits and no public reads',async()=>{
  for (const overrides of [{Origin:'https://other.example.test'},{'X-Console':'0'},{'Sec-Fetch-Site':'cross-site'}])
    assert.equal((await call('/api/start',{},overrides)).status,403);
  assert.equal((await call('/api/start',{}, {'Content-Type':'text/plain'})).status,415);
  assert.equal((await call('/api/home')).status,403);
  assert.equal((await call('/api/log',{})).status,401);
  assert.equal((await call('/api/start',{extra:'x'.repeat(25000)})).status,413);
});
test('enrolment window, username, verifier, activation and rate limit',async()=>{
  const key=await crypto.subtle.generateKey({name:'ECDSA',namedCurve:'P-256'},false,['sign','verify']);
  const installation=encode(await crypto.subtle.exportKey('spki',key.publicKey));
  const cfg={user:env.CONSOLE_USER,proof:f.proof,activation:f.activation,installation};
  const saved=env.ENROL_UNTIL;
  env.ENROL_UNTIL=new Date(0).toISOString();
  assert.equal((await call('/api/start',{})).status,423);
  env.ENROL_UNTIL=saved;
  for(const edit of [{user:'other'},{activation:random()},{proof:random()}]){
    const {nonce}=await (await call('/api/start',{})).json();
    assert.equal((await call('/api/options',{...cfg,...edit,nonce})).status,403);
  }
  const {nonce}=await (await call('/api/start',{})).json();
  const ok=await (await call('/api/options',{...cfg,nonce})).json();
  assert.equal(ok.publicKey.authenticatorSelection.userVerification,'required');
  assert.equal(ok.publicKey.authenticatorSelection.authenticatorAttachment,'platform');
  assert.equal((await call('/api/options',{...cfg,nonce})).status,403);
  assert.equal((await call('/api/options',{...cfg,nonce})).status,429);
});
test('one slot, signed API binding, copied cookie, replay, expiry and revocation', async()=>{
  const fx=await fixture();
  const {DB,ACCESS_ISSUER}=fx.env;
  const run=(s,...p)=>DB.store.prepare(s).run(...p);
  const key=await crypto.subtle.generateKey({name:'ECDSA',namedCurve:'P-256'},false,['sign','verify']);
  const pub=encode(await crypto.subtle.exportKey('spki',key.publicKey));
  const token=random();
  const cookie={Cookie:'__Host-editor='+token};
  const insert='INSERT INTO device VALUES(1,?,?,?,?,?,?,?,NULL,?,?,?)';
  const values=[random(),await hash(ACCESS_ISSUER+'|fixture-sub'),random(),random(),0,pub,now(),await hash(token),now(),now()];
  run(insert,...values);
  assert.throws(()=>run(insert,...values));
  const prep=async()=> (await fx.call('/api/start',{},cookie)).json();
  const sign=async (body,path='/api/home')=>({...cookie,'X-Device-Proof':encode(await crypto.subtle.sign(
    {name:'ECDSA',hash:'SHA-256'},key.privateKey,bytes(JSON.stringify([fx.env.ORIGIN,'POST',path,await hash(JSON.stringify(body))]))))});
  let b={nonce:(await prep()).nonce};
  assert.equal((await fx.call('/api/home',b,cookie)).status,403);
  b={nonce:(await prep()).nonce};
  assert.equal((await fx.call('/api/log',b,await sign(b))).status,403);
  b={nonce:(await prep()).nonce};
  const result=await fx.call('/api/home',b,await sign(b));
  assert.equal(result.status,200);
  assert.ok(!(await result.text()).includes('script'));
  assert.equal((await fx.call('/api/home',b,await sign(b))).status,403);
  run('UPDATE device SET last_seen=?',now()-7*86400);
  assert.equal((await prep()).step,'unlock');
  run('UPDATE device SET session_hash=?,last_seen=?,opened=?',await hash(token),now(),now()-30*86400);
  assert.equal((await prep()).step,'unlock');
  run('UPDATE device SET session_hash=?,last_seen=?,opened=?',await hash(token),now(),now());
  b={nonce:(await prep()).nonce};
  run('UPDATE device SET revoked=?',now());
  assert.equal((await fx.call('/api/home',b,await sign(b))).status,401);
  assert.equal((await fx.call('/api/start',{},cookie)).status,403);
});
test('unavailable sources stay unknown, skipped backup is not primary success',async()=>{
  const result=await status(env,async url=>{
    if(url.startsWith('https://api.github.com/')) return Response.json({total_count:1,workflow_runs:[
      {event:'schedule',head_branch:'approved-preview',created_at:new Date().toISOString(),display_title:'Backup newsroom check',conclusion:'success'}]});
    throw Error('offline');
  });
  assert.equal(result.live,null);
  assert.equal(result.edition,null);
  assert.equal(result.jobs.primarySuccess,null);
  assert.equal((await status(env,async()=>Response.json({total_count:1,workflow_runs:[]}))).jobs,null);
});
test('audit is append-only and rejects arbitrary text',async()=>{
  await audit(env.DB,'denied','verification');
  for(const s of ["DELETE FROM activity","UPDATE activity SET at=1","INSERT INTO activity(at,event,note) VALUES(0,'login','fiction text')"])
    assert.throws(()=>env.DB.store.exec(s));
  const rows=env.DB.store.prepare('SELECT * FROM activity').all();
  assert.ok(rows.length>0);
  for(const v of [env.EDITOR_EMAIL,env.PEPPER,f.proof,f.activation,env.GH_READ])assert.ok(!JSON.stringify(rows).includes(v));
});
test('status rejects redirects and oversized responses without forwarding private headers',async()=>{
  let checked=0;
  const result=await status(env,async (url,opts)=>{
    if(opts.redirect==='manual' && (url.startsWith('https://api.github.com/') || !opts.headers.Authorization))checked++;
    if(url.endsWith('.json'))return new Response('x'.repeat(1500001));
    return Response.redirect('https://blocked.example.invalid/');
  });
  assert.equal(checked,3);
  assert.ok(!result.edition && !result.jobs && !result.live);
});
