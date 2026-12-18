const $=id=>document.getElementById(id);
const node=(tag,text,style='')=>{
  const el=document.createElement(tag);el.textContent=text;el.className=style;return el;
};
export async function verifyDevice(options,encode,decode){
  const challenge=options.challenge;
  options.challenge=decode(challenge);
  for(const a of options.allowCredentials)a.id=decode(a.id);
  const cred=await navigator.credentials.get({publicKey:options});
  const response={};
  for(const f of ['clientDataJSON','authenticatorData','signature','userHandle'])if(cred.response[f])response[f]=encode(cred.response[f]);
  return {challenge,proof:{type:cred.type,id:cred.id,rawId:encode(cred.rawId),authenticatorAttachment:cred.authenticatorAttachment,
    clientExtensionResults:cred.getClientExtensionResults(),response}};
}
const prompts={
  settings:'Send these settings for desk verification? Changes take effect after the private release. Manual review rules remain in force.',
  draft:'Start a private draft from this lead? Open the original reporting before writing.',
  new:'Start a blank story for review? Two independent records will be needed.',
  correct:'Open a correction draft? The current story remains visible until the replacement passes review.',
  pull:'Withdraw this story and start a correction draft? It can only return after a new decision.',
  remove:'Remove this story and prevent automatic re-import? The private history will be retained.'
};
export function storyDesk({request,date,encode,act,confirmDevice}){
  let entries=[],tab='',pending=null;
  function clear(){
    entries=[];pending=null;
    $('records').replaceChildren();$('freshness').textContent='';$('find').value='';
  }
  function send(action,item){
    const topic=item?.topic||$('topic').value;
    const title=Array.isArray(item?.title)?item.title[0]:item?.title||topic;
    if(!confirm(prompts[action]+'\n\n'+title))return;
    act(async()=>{
      const data={action,target:item?.id||'',hash:item?.hash||'',topic,settings:item?.settings};
      const fingerprint=JSON.stringify(data);
      if(fingerprint!==pending?.fingerprint)pending={fingerprint,op:encode(crypto.getRandomValues(new Uint8Array(24)))};
      data.op=pending.op;
      const result=await request('prepare',data);
      if(result.options){
        Object.assign(data,await confirmDevice(result.options));
        if(!(await request('submit',data)).queued)throw Error('revision');
      }else if(!result.queued)throw Error('revision');
      pending=null;
      $('message').textContent=action==='settings'?'Settings sent. Refresh after the next desk receipt.':['pull','remove'].includes(action)?
        'Withdrawal requested. Check the public site after the desk processes it.':
        'Draft requested. Open the queue once the desk has processed it.';
      $('message').scrollIntoView({block:'nearest'});
    });
  }
  function render(){
    const root=$('records'),lead=tab==='leads',query=$('find').value.trim().toLowerCase();
    root.replaceChildren();
    for(const entry of entries){
      const {title,date:day,topic,name,status,last}=entry;
      if(![title,topic,name,status].join(' ').toLowerCase().includes(query))continue;
      const card=node('article','');
      card.append(node('p',[topic,day,lead?'Tier '+entry.tier:status].filter(Boolean).join(' · '),'eyebrow'));
      if(lead){
        card.append(node('h2',title));
        try{
          const url=new URL(entry.url);
          if(url.protocol!=='https:'||url.username||url.password)continue;
          const a=node('a',(name||url.hostname)+' ↗');
          a.href=url.href;a.target='_blank';a.rel='noreferrer noopener';
          card.append(a,node('p',url.hostname+' · '+(entry.known===false?'Unknown domain':'Desk source'),'note'));
        }catch{continue}
      }else{
        const pa=node('p',title[1]||'');pa.lang='pa';
        card.append(node('h2',title[0]),pa,node('p','Last recheck · '+(last?date(last*1000)+' IST':'Unavailable'),'note'));
      }
      const tools=node('div','','actions');
      const button=(label,key)=>{
        const b=node('button',label,key==='remove'?'danger':'');b.onclick=()=>send(key,entry);tools.append(b);
      };
      if(lead)button('Draft from lead','draft');
      else if(status!=='under review'){
        button('Add correction','correct');button('Pull back to review','pull');button('Remove','remove');
      }
      card.append(tools);root.append(card);
    }
    if(!root.children.length)root.append(node('p',query?'No matches.':'No records in the latest desk update.','note'));
  }
  function show(data,section){
    tab=section;entries=data.rows;
    $('startNew').hidden=tab!=='leads';
    $('freshness').textContent='Desk snapshot · '+date(data.at*1000)+' IST. '+(tab==='leads'?
      'A lead is a starting point. Check the original evidence before drafting.':
      'Release records and rechecks. Public delivery may still be pending.');
    render();
  }
  $('find').oninput=render;$('create').onclick=()=>send('new');
  return {show,clear,send};
}
