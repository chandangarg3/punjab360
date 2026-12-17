// Offline GitHub API substitute. All records and key material are fictional and ephemeral.
import {generateKeyPairSync} from 'node:crypto';
import {execFileSync} from 'node:child_process';
import {existsSync} from 'node:fs';
import {now,random} from '../src/common.mjs';
const path=existsSync('../desk/test_console.py')?'../desk/test_console.py':'../deployment/cloud/test_console.py';
const python=(mode,input)=>execFileSync(process.env.PYTHON||'python',['-X','utf8','-B',path,mode],
    {encoding:'utf8',input,stdio:['pipe','pipe','pipe']});
export function fictionalIssues(env) {
  const owner={id:98130776};
  const {privateKey,publicKey}=generateKeyPairSync('ed25519');
  Object.assign(env,{GH_ISSUES:random(),CONSOLE_SIGNING_KEY:privateKey.export({type:'pkcs8',format:'der'}).toString('base64url'),DEVICE_ISSUE:'8'});
  const template=JSON.parse(python('fixture'));
  const sensitive={...template,number:9,body:template.body.replace('Tier B','Tier C').replace('Punjab presents its state budget','Fictional court report')};
  const held={...template,number:10,body:template.body.replace('Punjab presents its state budget','Fictional review item')};
  const control={number:8,state:'open',user:owner,title:'[Console device]',body:'Register this device'};
  const issues=[template,control,sensitive,held];
  const previous=new Map();
  let writes=0,drop=false;
  return {issues,control,get writes(){return writes},dropNext(){drop=true},
    async route(url,request) {
      if(!request || request.headers.get('Authorization')!=='Bearer '+env.GH_ISSUES)return new Response(null,{status:403});
      const path=new URL(url).pathname.slice(('/repos/'+env.GH_REPOSITORY).length);
      if(!path)return Response.json({private:true,owner,subscribers_count:1,id:1483152942});
      if(path==='/collaborators')return Response.json([owner]);
      if(path==='/issues')return Response.json(issues);
      const row=issues.find(item=>path==='/issues/'+item.number);
      if(!row)return new Response(null,{status:404});
      if(request.method==='PATCH'){
        previous.set(row.number,row.body);
        Object.assign(row,await request.json(),{updated_at:new Date().toISOString()});
        writes++;
        if(drop){drop=false;return new Response(null,{status:503})}
      }
      return Response.json(row);
    },
    verify(issue=template){
      try{
        const answer=python('verify',JSON.stringify({issue,control,previous:previous.get(issue.number),time:now(),
          publicKey:publicKey.export({type:'spki',format:'der'}).toString('base64url')}));
        if(!answer.includes('PASS fictional'))throw Error();
        console.log(answer.trim());
      }catch(e){
        const lines=String(e.stderr||'').split('\n').filter(l=>l.trim().startsWith('File '));
        console.log('Fictional desk failure at lines',lines.map(l=>l.match(/line (\d+)/)?.[1]));
        throw Error('Offline handoff blocked');
      }
    }
  };
}
