// Fictional, offline queue. Every issue and signing key is discarded after the test.
import test from 'node:test';
import assert from 'node:assert/strict';
import {memory} from './fixture.mjs';
import {fictionalIssues} from './issues.mjs';
import {now,random,hash} from '../src/common.mjs';
import {review,parse,publication} from '../src/review.mjs';
import {assess,complete,figures,copiedRun} from '../public/rules.mjs';

async function example(){
  const env={ORIGIN:'https://editor.example.test',GH_REPOSITORY:'fiction/sample',DB:memory()};
  const id=random(),token=random(),db=env.DB.store;
  db.prepare('INSERT INTO device VALUES(1,?,?,?,?,?,?,?,NULL,?,?,?)')
    .run(random(),id,random(),random(),0,random(),now(),await hash(token),now(),now());
  const req=new Request(env.ORIGIN,{headers:{cookie:'__Host-editor='+token}});
  const inbox=fictionalIssues(env),item=inbox.issues[0],c=await parse(item);
  const api=(url,opts)=>inbox.route(url,new Request(url,opts));
  const post=(b,path='decision',fetcher=api)=>review(req,'/api/'+path,b,env,id,fetcher);
  const save={action:'saved',issue:c.issue,title:c.title,summary:c.summary,primary:'',revision:c.revision,
    op:random(),note:'Fictional private note\nSecond line',reasonHeld:''};
  return {env,db,inbox,item,c,api,post,save};
}
const checks=()=>Array(8).fill(true);
test('approval requires both editions, attribution, figures and a complete checklist',async()=>{
  const {c}=await example();
  assert.equal(complete(c,{checks:checks()}),true);
  const phrase='Punjab presents its budget today for the fictional example in';
  assert.equal(await copiedRun({...c,summary:[phrase,c.summary[1]]}),phrase);
  assert.equal(await copiedRun(c),'');
  assert.equal(complete(c,{checks:[true]}),false);
  assert.equal(figures('₹1,20,000'),figures('੧੨੦੦੦੦'));
  for(const title of [['Fictional 54','ਪੰਜਾਬ ੫੩'],['Test',''],['<b>title</b>',c.title[1]],['A'.repeat(131),c.title[1]]])
    assert.equal(complete({...c,title},{checks:checks()}),false);
  assert.equal(complete({...c,summary:['A confirmed fact',c.summary[1]]},{checks:checks()}),false);
  assert.ok(!JSON.stringify(publication({...c,note:'secret note'})).includes('secret note'));
});
test('Tier C needs independent primary evidence, read confirmation and exact typed confirmation',async()=>{
  const {c}=await example();
  c.privatePerson=true;
  const a={checks:checks(),read:true,confirm:'PUBLISH'};
  assert.equal(assess(c).tier,'C');
  for(const primary of ['',c.sources[0].url,'javascript:alert(1)','https://name@example.org/case'])
    assert.equal(complete({...c,primary},a),false);
  c.primary='https://example.org/fictional-case';
  assert.equal(complete(c,a),true);
  assert.equal(complete(c,{...a,read:false}),false);
  assert.equal(complete(c,{...a,confirm:'publish'}),false);
  assert.equal(complete({...c,title:['Fictional candidate',c.title[1]]},a),false);
});
test('owner-only queue ignores expired, modified and unassigned cards',async()=>{
  const {post,inbox,item}=await example();
  const blocked=()=>Response.json({private:false,owner:{id:0}});
  await assert.rejects(post({},'queue',blocked),{status:403});
  await assert.rejects(post({},'queue',()=>Promise.reject(Error())),{status:503});
  inbox.issues[2].assignees=[];
  inbox.issues[3].body=inbox.issues[3].body.replace('www.tribuneindia.com','example.invalid');
  item.created_at=new Date((now()-172800)*1000).toISOString();
  const queue=await post({},'queue');
  assert.equal(queue.cards.length,0);
  assert.equal(queue.skipped,1);
  await assert.rejects(post({issue:item.number},'card'),{status:410});
});
test('lost PATCH response reconciles a single save, retaining private notes only in D1',async()=>{
  const {db,inbox,post,save,item}=await example();
  inbox.dropNext();
  await assert.rejects(post(save),{status:503});
  assert.equal((await post(save)).replayed,true);
  assert.equal((await post(save)).replayed,true);
  assert.equal(inbox.writes,1);
  assert.equal((await post({issue:item.number},'card')).card.note,save.note);
  assert.ok(!item.body.includes('Fictional private note'));
  assert.deepEqual(db.prepare('SELECT event FROM timeline ORDER BY seq').all().map(r=>r.event),['enrolled','saved']);
  assert.throws(()=>db.exec("DELETE FROM review_log"));
  assert.throws(()=>db.exec("UPDATE timeline SET event='saved'"));
  await assert.rejects(post({...save,op:random()}),{status:409});
});
test('stale edit, empty hold, missing device proof or race cannot approve',async()=>{
  const {db,inbox,post,save,item}=await example();
  await assert.rejects(post({...save,action:'held'}),{status:422});
  await assert.rejects(post({...save,action:'queued',checks:checks()}),{status:422});
  await post(save);
  const c=await parse(item);
  const send={...save,op:random(),action:'queued',revision:c.revision,checks:checks()};
  const {options}=await post(send,'confirm');
  const attempt={...send,challenge:options.challenge};
  await assert.rejects(post(attempt),{code:'device'});
  await assert.rejects(post(attempt),{code:'verification'});
  db.prepare('INSERT INTO review_writes VALUES(?,?,?)').run(item.number,random(),now()+45);
  await assert.rejects(post(send),{status:409});
  assert.equal(inbox.writes,1);
  assert.ok(!item.body.includes('tpi-approve'));
});
