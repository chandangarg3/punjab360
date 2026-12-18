import {createRemoteJWKSet,jwtVerify} from 'jose';
import {begin,options,finish,signed} from './auth.mjs';
import {sql,check,Denied,hash,throttle,audit} from './common.mjs';
import {status} from './status.mjs';
import {review,pullInbox} from './review.mjs';
import {alerts,notify} from './alerts.mjs';
import {expirePhotos} from './photos.mjs';

const assets=new Set(['/','/style.css','/app.mjs','/rules.mjs','/review.mjs','/stories.mjs','/photos.mjs','/alerts.mjs','/controls.mjs','/push.js','/manifest.webmanifest','/sw.js',
  '/brand/mark.svg','/brand/apple-touch-icon.png','/brand/manrope.woff2','/index-192.png','/brand/social-avatar.png',
  '/brand/sourceserif4.woff2','/brand/notosansgurmukhi.woff2']);
const headers={
  'Cache-Control':'private, no-store','X-Robots-Tag':'noindex, nofollow, noarchive',
  'Content-Security-Policy':"default-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'; connect-src 'self'; style-src 'self'; script-src 'self'; font-src 'self'; img-src 'self' blob:; manifest-src 'self'; worker-src 'self'; object-src 'none'",
  'X-Content-Type-Options':'nosniff','Referrer-Policy':'no-referrer',
  'Permissions-Policy':'camera=(), microphone=(), geolocation=(), publickey-credentials-get=(self), publickey-credentials-create=(self)',
  'Cross-Origin-Resource-Policy':'same-origin','X-Frame-Options':'DENY'
};
function json(out,code=200) {
  const {cookie,...data}=out;
  return Response.json(data,{status:code,headers:{...headers,...(cookie?{'Set-Cookie':cookie}:{})}});
}
let issuerCache;
function remote(issuer) {
  if (issuerCache?.issuer!==issuer) issuerCache={issuer,keys:createRemoteJWKSet(
    new URL('/cdn-cgi/access/certs',issuer),{timeoutDuration:4000,cooldownDuration:30000})};
  return issuerCache.keys;
}
async function identity(req,env,keys) {
  const token=req.headers.get('cf-access-jwt-assertion');
  const iss=env.ACCESS_ISSUER;
  check(token && token.length<=16384 && /^https:\/\/[a-z0-9-]+\.cloudflareaccess\.com$/.test(iss) &&
    env.ACCESS_AUD && env.EDITOR_EMAIL,401,'access');
  const {payload:p}=await jwtVerify(token,keys(iss),{issuer:iss,audience:env.ACCESS_AUD,
    algorithms:['RS256'],requiredClaims:['sub','iat','exp','email']});
  check(p.type==='app' && typeof p.sub==='string' && p.sub && typeof p.email==='string' &&
        p.email.toLowerCase()===env.EDITOR_EMAIL.toLowerCase() && p.iat<=Date.now()/1000+5,403,'access');
  return hash(iss+'|'+p.sub);
}
async function readBody(req) {
  check(req.headers.get('content-type')?.split(';')[0]==='application/json',415,'origin');
  const reader=req.body?.getReader();
  check(reader,400);
  const decoder=new TextDecoder('utf-8',{fatal:true});
  let total=0,raw='';
  while (true) {
    const {done,value}=await reader.read();
    if (done) break;
    total+=value.length;
    if (total>(new URL(req.url).pathname==='/api/photo'?414000:24576)) {await reader.cancel();throw new Denied(413);}
    raw+=decoder.decode(value,{stream:true});
  }
  return raw+decoder.decode();
}
async function api(req,path,env,id,fetcher) {
  check(req.method==='POST' && req.headers.get('origin')===env.ORIGIN &&
        req.headers.get('X-Console')==='1' && (!req.headers.has('sec-fetch-site') ||
        req.headers.get('sec-fetch-site')==='same-origin'),403,'origin');
  const db=env.DB;
  await throttle(db,'api',100,60);
  const raw=await readBody(req), body=JSON.parse(raw);
  if(path==='/api/start') return json(await begin(req,env,id));
  if(path==='/api/options') return json(await options(env,id,body));
  if(path==='/api/finish') return json(await finish(env,id,body));
  const editorial=['/api/queue','/api/card','/api/confirm','/api/decision','/api/leads','/api/published','/api/prepare','/api/submit','/api/photo','/api/settings'].includes(path);
  check(editorial||['/api/home','/api/log','/api/logout','/api/alerts'].includes(path),404);
  const cookie=await signed(req,env,id,raw,body,path);
  if(path==='/api/alerts')return json(await alerts(req,body,env,id));
  if(editorial)return json(await review(req,path,body,env,id,fetcher));
  if(path==='/api/logout') return json({cookie,signedOut:true});
  if(path==='/api/log') {
    const before=body.before??Number.MAX_SAFE_INTEGER;
    check(Number.isSafeInteger(before) && before>0,400);
    const rows=await sql(db,'SELECT seq,at,event,note FROM timeline WHERE seq<? ORDER BY seq DESC LIMIT 31',before).all();
    return json({entries:rows.results.slice(0,30),more:rows.results.length>30});
  }
  await throttle(db,'status',6,60);
  const report=await status(env,fetcher);
  if(env.REQUEST_ISSUE){
    try{
      const [{cards,skipped},settings]=await Promise.all([review(req,'/api/queue',{},env,id,fetcher),
        review(req,'/api/settings',{},env,id,fetcher).catch(()=>null)]);
      if(settings)report.controls={pause:settings.pause,at:settings.at};
      const pending=cards.filter(c=>c.mode!=='queued');
      report.waiting={sensitive:pending.filter(c=>c.tier==='C').length,other:pending.filter(c=>c.tier==='B').length,
        soon:pending.filter(c=>c.expires*1000-Date.now()<21600000).length,skipped};
    }catch{report.waiting=null}
  }
  return json(report);
}

// Only the default export handles deployed requests. Tests supply fictional JWKS and offline feeds.
export function createHandler(keys=remote,fetcher=fetch) {
  return async (req,env)=>{
    let stage='access';
    try {
      const url=new URL(req.url);
      check(env.DB && url.origin===env.ORIGIN && url.protocol==='https:' && !url.search,403,'origin');
      const id=await identity(req,env,keys);
      stage='verification';
      if(url.pathname.startsWith('/api/'))return await api(req,url.pathname,env,id,fetcher);
      check(assets.has(url.pathname) && ['GET','HEAD'].includes(req.method),404,'origin');
      // Do not forward Access or session credentials to the asset binding.
      const file=await env.ASSETS.fetch(new Request(url,{method:req.method}));
      const h=new Headers(file.headers);
      for(const [k,v] of Object.entries(headers)) h.set(k,v);
      return new Response(file.body,{status:file.status,headers:h});
    } catch(err) {
      const failure=err instanceof Denied?err:new Denied(stage==='access'?401:403,stage);
      try {
        if(failure.code!=='limit') {
          await throttle(env.DB,'audit-'+stage,30,60);
          await audit(env.DB,'denied',failure.code==='synced'?'device':failure.code);
        } else if(failure.status===429) {
          await throttle(env.DB,'rate-event',1,60);
          await audit(env.DB,'denied','limit');
        }
      } catch { /* Never reveal the failing token, storage detail or request. */ }
      return json({error:failure.code},failure.status);
    }
  };
}
const handler=createHandler();
export async function poll(env,fetcher=fetch){
  if(env.POLLING!=='enabled'||!env.DB)return;
  await expirePhotos(env.DB);
  let data;
  try{
    data=await pullInbox(env,fetcher);
    const health=await status(env,fetcher);
    if(health.jobs?.failures && !health.jobs.primarySuccess)data.scanFailed=true;
  }catch{
    // Retain pending deliveries on an incomplete read. No credentials or URLs are logged.
    data={scanFailed:true,events:[]};
  }
  await notify(env,data,fetcher);
}
export default {fetch(req,env){return handler(req,env)},scheduled(_event,env,ctx){ctx.waitUntil(poll(env))}};
