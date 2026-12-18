// Local workerd + D1 emulator only. All outbound requests terminate in this process.
import {Miniflare,convertV4MiniflareOptions} from 'miniflare';
import {readFileSync} from 'node:fs';
import {fixture} from './fixture.mjs';
import {fictionalIssues} from './issues.mjs';
export async function runtime() {
  const data=await fixture();
  const {env,jwks,feed}=data;
  const inbox=fictionalIssues(env);
  const {DB,ASSETS,...bindings}=env;
  const config=convertV4MiniflareOptions({
    name:'fiction-console',modules:true,scriptPath:'.build/worker/worker.js',
    compatibilityDate:'2026-12-01',compatibilityFlags:['nodejs_compat'],unsafeRegisterWorker:false,
    log:undefined,bindings:{...bindings,POLLING:'enabled'},d1Databases:{DB:'fiction-db'},serviceBindings:{
      ASSETS:async req=>ASSETS.fetch(req)
    },outboundService:async req=>{
      if(req.url===env.ACCESS_ISSUER+'/cdn-cgi/access/certs')return Response.json(jwks);
      if(req.url.startsWith('https://api.github.com/') && !req.url.includes('/actions/'))return inbox.route(req.url,req);
      return feed(req.url);
    }
  });
  const mf=new Miniflare(config);
  try {
    const db=await mf.getD1Database('DB');
    const sql=['0001_console','0002_review','0002a_requests','0003_photos','0004_alerts'].map(f=>readFileSync('migrations/'+f+'.sql','utf8')).join('\n')
      .replace(/^--.*$/gm,'').replace(/\s+/g,' ').trim().split(/; (?=CREATE |INSERT INTO timeline.* FROM activity ORDER BY seq)/);
    for (const statement of sql) {
      try { await db.prepare(statement).run() }
      catch { throw new Error('Fictional D1 migration failed on '+statement.slice(0,44)) }
    }
    const worker=await mf.getWorker();
    await worker.scheduled({cron:'8,23,38,53 * * * *'});
    if(!(await db.prepare("SELECT seq FROM signals WHERE message='New sensitive card'").first()))
      throw new Error('Unattended fictional poll failed');
    console.log('PASS scheduled fictional inbox before first browser request');
    return {...data,db,inbox,close:()=>mf.dispose(),
      handle:async req=>mf.dispatchFetch(req.url,{method:req.method,headers:Object.fromEntries(req.headers),
        body:req.method==='POST'?await req.text():undefined})};
  } catch(e){await mf.dispose();throw e}
}
