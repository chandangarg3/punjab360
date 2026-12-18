// Offline GitHub API substitute. All records and key material are fictional and ephemeral.
import {generateKeyPairSync} from 'node:crypto';
import {execFileSync} from 'node:child_process';
import {existsSync} from 'node:fs';
import {now,random} from '../src/common.mjs';
const path=existsSync('../desk/test_console.py')?'../desk/test_console.py':'../deployment/cloud/test_console.py';
const python=(mode,input,editorial=false)=>execFileSync(process.env.PYTHON||'python',['-X','utf8','-B',editorial?path.replace('test_console','test_editorial'):path,mode],
    {encoding:'utf8',input,stdio:['pipe','pipe','pipe']});
export function fictionalIssues(env) {
  const owner={id:98130776};
  const {privateKey,publicKey}=generateKeyPairSync('ed25519');
  Object.assign(env,{GH_ISSUES:random(),CONSOLE_SIGNING_KEY:privateKey.export({type:'pkcs8',format:'der'}).toString('base64url'),DEVICE_ISSUE:'8'});
  const template=JSON.parse(python('fixture'));
  const sensitive={...template,number:9,body:template.body.replace('Tier B','Tier C').replace('Punjab presents its state budget','Fictional court report')};
  const held={...template,number:10,body:template.body.replace('Punjab presents its state budget','Fictional review item')};
  const control={number:8,state:'open',user:owner,title:'[Console device]',body:'Register this device'};
  env.REQUEST_ISSUE='12';
  const requests={number:12,state:'open',user:owner,title:'[Console requests]',body:'Ready'};
  const sample={id:'fictional',hash:'1'.repeat(64),topic:'economy',date:'2026-01-01'};
  const snapshot={number:13,state:'open',user:template.user,title:'[Console snapshot]',body:JSON.stringify({
    at:now(),pages:1,page:1,pause:false,polls:[],exit_windows:[],events:[],
    leads:[{...sample,title:'Fictional record <script>test</script>',tier:'C',name:'Fictional paper',url:'https://example.org/sample'}],
    published:[{...sample,title:['Fictional report','ਕਾਲਪਨਿਕ ਖ਼ਬਰ'],last:now(),status:'checked'}]})};
  const issues=[template,control,sensitive,held,requests,snapshot];
  const previous=new Map();
  const chunks=[];
  let writes=0,drop=false;
  return {issues,control,get writes(){return writes},dropNext(){drop=true},
    correction(){
      const story=JSON.parse(python('fixture',undefined,true)).cards[1];
      issues.unshift(story);
      return story;
    },
    async route(url,request) {
      if(!request || request.headers.get('Authorization')!=='Bearer '+env.GH_ISSUES)return new Response(null,{status:403});
      const path=new URL(url).pathname.slice(('/repos/'+env.GH_REPOSITORY).length);
      if(!path)return Response.json({private:true,owner,subscribers_count:1,id:1483152942});
      if(path==='/collaborators')return Response.json([owner]);
      if(path==='/issues')return Response.json(issues);
      if(path==='/issues/9/comments'&&request.method==='POST'){
        const row={id:300+chunks.length,body:(await request.json()).body,user:owner,
          issue_url:'https://api.github.com/repos/fiction/fixture/issues/9'};
        chunks.push(row);
        return Response.json(row);
      }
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
        const answer=python('verify',JSON.stringify({issue,control,chunks,previous:previous.get(issue.number),time:now(),
          publicKey:publicKey.export({type:'spki',format:'der'}).toString('base64url')}),issue.number>=21);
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
