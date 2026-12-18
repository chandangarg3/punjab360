// Synthetic identities, ephemeral keys, in-memory SQLite. No real requests or personal data.
import {DatabaseSync} from 'node:sqlite';
import {readFileSync} from 'node:fs';
import {createHmac,pbkdf2Sync} from 'node:crypto';
import {createLocalJWKSet,generateKeyPair,exportJWK,SignJWT} from 'jose';
import {random,hash,decode,encode,now} from '../src/common.mjs';
import {createHandler} from '../src/worker.mjs';

export function memory() {
  const store=new DatabaseSync(':memory:');
  store.exec(readFileSync('migrations/0001_console.sql','utf8'));
  store.exec(readFileSync('migrations/0002_review.sql','utf8'));
  store.exec(readFileSync('migrations/0002a_requests.sql','utf8'));
  store.exec(readFileSync('migrations/0003_photos.sql','utf8'));
  store.exec(readFileSync('migrations/0004_alerts.sql','utf8'));
  return {
    store,
    prepare(q){
      const stmt=store.prepare(q);
      let args=[];
      return {bind(...values){args=values;return this},
        first(){return stmt.get(...args)},all(){return {results:stmt.all(...args)}},
        run(){return stmt.run(...args)}};
    },
    batch(list){
      store.exec('BEGIN');
      try{const x=list.map(s=>s.run());store.exec('COMMIT');return x}
      catch(e){store.exec('ROLLBACK');throw e}
    }
  };
}
export async function fixture() {
  const pair=await generateKeyPair('RS256');
  const jwks={keys:[{...await exportJWK(pair.publicKey),kid:'fixture',alg:'RS256'}]};
  const keys=createLocalJWKSet(jwks);
  const password=random(), activation=random(), salt=random(), pepper=random();
  const proof=pbkdf2Sync(password,decode(salt),600000,32,'sha256');
  const env={ORIGIN:'https://desk.example.test',ACCESS_ISSUER:'https://fiction.cloudflareaccess.com',
    ACCESS_AUD:random(),EDITOR_EMAIL:'editor@example.invalid',CONSOLE_USER:'fixture',
    ENROL_UNTIL:new Date(Date.now()+600000).toISOString(),ENROLMENT_SHA256:await hash(activation),
    PASSWORD_SALT:salt,PEPPER:pepper,PASSWORD_MAC:createHmac('sha256',decode(pepper)).update(proof).digest('base64url'),
    GH_READ:random(),GH_REPOSITORY:'fixture/fiction',PUBLIC_ORIGIN:'https://public.example.test',
    ASSETS:{async fetch(req){
      if(req.headers.has('cookie')||req.headers.has('cf-access-jwt-assertion'))throw Error('credential leak');
      const name=new URL(req.url).pathname.replace(/^\/$/,'/index.html');
      const mime={html:'text/html',css:'text/css',webmanifest:'application/manifest+json',mjs:'text/javascript',
        js:'text/javascript',svg:'image/svg+xml',png:'image/png',woff2:'font/woff2'};
      return new Response(readFileSync('public'+name),{headers:{'content-type':mime[name.split('.').pop()]}});
    }},DB:memory()};
  const jwt=(claims={})=>new SignJWT({iss:env.ACCESS_ISSUER,sub:'fixture-sub',aud:[env.ACCESS_AUD],email:env.EDITOR_EMAIL,
    type:'app',iat:now(),exp:now()+900,...claims}).setProtectedHeader({alg:'RS256',kid:'fixture'}).sign(pair.privateKey);
  const token=await jwt();
  const feed=async url=>{
    const t=new Date(Date.now()-90000).toISOString();
    if(url.startsWith('https://api.github.com/'))return Response.json({total_count:2,workflow_runs:
      ['success','failure'].map(conclusion=>({event:'schedule',head_branch:'approved-preview',display_title:'Primary newsroom scan',
      conclusion,created_at:t,updated_at:t}))});
    const source={ok:true,name:'<script>fiction</script>'};
    if(url===env.PUBLIC_ORIGIN+'/newsroom-feed.js')return new Response('window.punjabNews = '+JSON.stringify({sources:[source],checked_at:t})+';');
    if(url===env.PUBLIC_ORIGIN+'/newsroom-live.json')return Response.json({attempted_at:t,checked_at:t,health:[source,{ok:false}]});
    throw new Error('Unexpected outbound request');
  };
  const handle=createHandler(()=>keys,feed);
  const headers={'Cf-Access-Jwt-Assertion':token,Origin:env.ORIGIN,'Content-Type':'application/json','X-Console':'1'};
  const call=(path,body,extra={})=>handle(new Request(env.ORIGIN+path,{method:body?'POST':'GET',
    headers:{...headers,...extra},body:body?JSON.stringify(body):undefined}),env);
  return {env,handle,call,feed,headers,jwt,jwks,password,activation,proof:encode(proof)};
}
