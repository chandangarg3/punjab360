import { now,check } from './common.mjs';
import pause from '../.build/pause.json' with {type:'json'};

const validTime=s=>typeof s==='string' && Number.isFinite(Date.parse(s))?new Date(s).toISOString():null;
async function read(url,headers,fetcher) {
  // workerd supports manual redirects. Reject every non-2xx response before reading it.
  const res=await fetcher(url,{headers,redirect:'manual',cache:'no-store',signal:AbortSignal.timeout(6500)});
  check(res.ok && !res.headers.get('link')?.includes('rel="next"'));
  check(!res.redirected && res.body && Number(res.headers.get('content-length') || 0)<=1500000);
  const reader=res.body.getReader(), decoder=new TextDecoder();
  let text='', size=0;
  while(true) {
    const {done,value}=await reader.read();
    if(done)return text+decoder.decode();
    size+=value.byteLength;
    if(size>1500000){await reader.cancel();check(false)}
    text+=decoder.decode(value,{stream:true});
  }
}
async function actions(env,fetcher) {
  check(env.GH_READ && /^[\w.-]+\/[\w.-]+$/.test(env.GH_REPOSITORY));
  const cutoff=new Date(Date.now()-86400000).toISOString();
  const query=new URLSearchParams({event:'schedule',branch:'approved-preview',per_page:'100',created:'>='+cutoff});
  const data=JSON.parse(await read('https://api.github.com/repos/'+env.GH_REPOSITORY+
    '/actions/workflows/newsroom.yml/runs?'+query,
    {'User-Agent':'index-console',Authorization:'Bearer '+env.GH_READ,Accept:'application/vnd.github+json'},fetcher));
  check(Array.isArray(data.workflow_runs) && data.total_count===data.workflow_runs.length);
  const runs=data.workflow_runs.filter(r=>r.event==='schedule' && r.head_branch==='approved-preview' &&
    validTime(r.created_at)>=cutoff);
  const latest=list=>list.map(r=>validTime(r.updated_at)).filter(Boolean).sort().at(-1)||null;
  return {failures:runs.filter(r=>['failure','timed_out','action_required','startup_failure'].includes(r.conclusion)).length,
    primarySuccess:latest(runs.filter(r=>r.display_title==='Primary newsroom scan' && r.conclusion==='success'))};
}
async function feed(env,live,fetcher) {
  const origin=new URL(env.PUBLIC_ORIGIN);
  check(origin.protocol==='https:' && env.PUBLIC_ORIGIN===origin.origin && env.PUBLIC_ORIGIN!==env.ORIGIN);
  const text=await read(origin.origin+(live?'/newsroom-live.json':'/newsroom-feed.js'),{},fetcher);
  const payload=JSON.parse(live?text:text.replace(/^window\.punjabNews\s*=\s*/,'').replace(/;\s*$/,''));
  const rows=live?payload.health:payload.sources;
  check(Array.isArray(rows) && rows.length>0 && rows.every(r=>typeof r.ok==='boolean'));
  return {attempt:live?validTime(payload.attempted_at):null,checked:validTime(payload.checked_at),
    healthy:rows.filter(r=>r.ok).length,total:rows.length};
}
export async function status(env,fetcher=fetch) {
  const [jobs,live,edition]=await Promise.allSettled([actions(env,fetcher),feed(env,true,fetcher),feed(env,false,fetcher)]);
  return {at:now(),jobs:jobs.value??null,live:live.value??null,edition:edition.value??null,pauseAtBuild:pause.snapshot};
}
