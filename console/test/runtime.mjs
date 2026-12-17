// Local workerd + D1 emulator only. All outbound requests terminate in this process.
import {Miniflare,convertV4MiniflareOptions} from 'miniflare';
import {readFileSync} from 'node:fs';
import {fixture} from './fixture.mjs';
export async function runtime() {
  const data=await fixture();
  const {env,jwks,feed}=data;
  const {DB,ASSETS,...bindings}=env;
  const config=convertV4MiniflareOptions({
    name:'fiction-console',modules:true,scriptPath:'.build/worker/worker.js',
    compatibilityDate:'2026-12-01',compatibilityFlags:['nodejs_compat'],unsafeRegisterWorker:false,
    log:undefined,bindings,d1Databases:{DB:'fiction-db'},serviceBindings:{
      ASSETS:async req=>ASSETS.fetch(req)
    },outboundService:async req=>{
      if(req.url===env.ACCESS_ISSUER+'/cdn-cgi/access/certs')return Response.json(jwks);
      return feed(req.url);
    }
  });
  const mf=new Miniflare(config);
  try {
    const db=await mf.getD1Database('DB');
    const sql=readFileSync('migrations/0001_console.sql','utf8')
      .replace(/^--.*$/gm,'').replace(/\s+/g,' ').trim().split(/; (?=CREATE )/);
    for (const statement of sql) {
      try { await db.prepare(statement).run() }
      catch { throw new Error('Fictional D1 migration failed on '+statement.slice(0,44)) }
    }
    return {...data,db,close:()=>mf.dispose(),
      handle:async req=>mf.dispatchFetch(req.url,{method:req.method,headers:Object.fromEntries(req.headers),
        body:req.method==='POST'?await req.text():undefined})};
  } catch(e){await mf.dispose();throw e}
}
