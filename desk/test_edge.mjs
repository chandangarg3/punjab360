// Synthetic adversarial fixtures, plus a read-only live comparison when requested.
import assert from "node:assert/strict";
import fs from "node:fs";
import {update,notices,reconcile,scan,prices,runAlarm} from "./records.mjs";

const text=fs.readFileSync(new URL("./edge.mjs",import.meta.url),"utf8");
assert.match(text,/await runAlarm\(this.ctx.storage/);
const day="2026-04-10";
const now=Date.parse(day);
const notice=title=>'<a href="https://cms.neva.gov.in/NeVA/PB/FileStructures/Notices/example.pdf">'+title+' - (10/04/2026)</a>';
const mock=async()=>"synthetic";
const agenda=(await notices(notice("List of Business 10th April 2026"),day,mock))[0];
const close=(await notices(notice("Sine-die 10th April 2026"),day,mock))[0];
assert.equal(agenda.phase,"agenda");
assert.equal(close.phase,"close");
assert.deepEqual(await notices(notice("Disputed political claim"),day,mock),[]);
await assert.rejects(notices(notice("Sine-die 10th April 2026").replace("cms.neva.gov.in","example.org"),day,mock));
const health=[{name:"test",ok:true}];
const store={get(k){return this[k];},put(k,v){this[k]=v;},setAlarm(v){this.due=v;}};
const baseline=async()=>new Response('window.punjabNews = {"items":[]};');
const collect=async()=>({health,cards:[agenda],leads:[{url:"private"}]});
await runAlarm(store,baseline,collect,now);
assert.equal(store.due,now+120000);
assert.equal(store.public.cycles,1);
assert(!JSON.stringify(store.public).includes("private"));
await runAlarm(store,baseline,collect,store.due);
assert.equal(store.public.cycles,2);
assert.equal(store.due,now+120000+7200000);
const first=update({items:[agenda]},null,{health,cards:[close,agenda],leads:[{title:"Private"}]},now);
assert.equal(first.items.length,1);
assert.equal(first.items[0].phase,"close");
assert(!JSON.stringify(first).includes("Private"));
const failed=update({items:[]},first,{health:[{ok:false}],cards:[]},now+1000);
assert.equal(failed.checked_at,first.checked_at);
assert.equal(failed.cycles,2);
assert.deepEqual(update({items:[close]},failed,{health,cards:[agenda]},now+2000).items,[]);
const row=cs=>"<tr>"+cs.map(c=>"<td>"+c+"</td>").join("")+"</tr>";
const short=row(["No","State","Amount to be raised (₹ Crore)","Amount Accepted (₹ Crore)","x","y"])+row([1,"Punjab",100,90,0,0]);
const full="April 10, 2026 (₹ Crore)<table>"+row(["","PUNJAB SGS 2040"])+row(["Notified Amount",100])+row(["Total Allotment Amount",90])+"</table>";
assert.deepEqual(reconcile(short,full,day),[100,90]);
for(const s of [full.replace("90","91"),full.replace("Crore","Lakh"),full.replace("April","May")])assert.throws(()=>reconcile(short,s,day));
assert.throws(()=>prices('{"data":[]}',day));
if(process.argv[2]){
  const baseline=JSON.parse(fs.readFileSync(process.argv[2],"utf8").split(" = ")[1].trim().slice(0,-1));
  const result=await scan(Date.now());
  console.log(result.health);
  assert(result.health.every(r=>r.ok));
  for(const card of result.cards) {
    const r=baseline.items.find(i=>i.id===card.id);
    if(r) for(const field of ["rates","prior","amounts","phase","evidence"])assert.deepEqual(card[field],r[field]);
    console.log("Verified",card.id);
  }
}
console.log("PASS scheduled supplement checks");
