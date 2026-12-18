import {photoPanel} from './photos.mjs';
import {assess,complete,words,size,checklist,copiedRun} from './rules.mjs';
const $=id=>document.getElementById(id);
const write=(id,value)=>$(id).textContent=value;
const el=(tag,text)=>{const n=document.createElement(tag);n.textContent=text;return n};
const ops={saved:'Draft saved',held:'Story held',rejected:'Story rejected',queued:'Approval queued for desk verification'};
const fields=['te','tp','be','bp','primaryLink','notes','reasonHeld','typed','second','ce','cp'];
function link(name,url) {
  const a=el('a',name);
  a.href=url;a.target='_blank';a.rel='noopener noreferrer';
  return a;
}
export function reviewDesk({request,date,encode,confirmDevice,act}) {
  let card=null,pending=null,question,wasDirty=false;
  let copyTimer,version=0;
  const dismissed=new Set();
  const panel=photoPanel({host:$('photos'),request,act,change:()=>{reset();wasDirty=dirty();refresh()}});
  const boxes=checklist.map(c=>{
    const label=el('label',c),input=document.createElement('input');
    label.className='tick';input.type='checkbox';label.prepend(input);
    $('checks').append(label);return input;
  });
  const draft=()=>({...card,title:[$('te').value,$('tp').value],summary:[$('be').value,$('bp').value],
    primary:$('primaryLink').value.trim(),privatePerson:$('person').checked,note:$('notes').value,
    image:panel.value(),supporting:$('second').value.trim(),correction:[$('ce').value.trim(),$('cp').value.trim()]});
  const decision=()=>({checks:boxes.map(b=>b.checked),read:$('read').checked,confirm:$('typed').value});
  function reset(){
    for(const b of [...boxes,$('read')])b.checked=false;
    $('typed').value='';
    $('final').hidden=$('question').hidden=true;
    $('copy').replaceChildren();pending=null;
  }
  function clear() {
    clearTimeout(copyTimer);version++;dismissed.clear();$('overlap').replaceChildren();
    card=null;panel.clear();reset();wasDirty=false;
    for(const id of fields)$(id).value='';
    $('person').checked=false;
    for(const id of ['cards','storyName','timing','why','links','findings','badge','hint','saved'])$(id).replaceChildren();
    $('story').hidden=true;
    $('cards').hidden=false;
  }
  const dirty=()=>!!card && ['title','summary','primary','privatePerson','note','supporting','correction','image'].some(k=>JSON.stringify(card[k])!==JSON.stringify(draft()[k]));
  const leave=()=>!dirty()||confirm('Discard the unsaved changes to this draft?');
  function advice(t,phrase=''){
    const p=el('p',t+' '),dismiss=el('button','Dismiss');
    if(phrase)p.append(el('mark',phrase),' ');
    dismiss.onclick=()=>{dismissed.add(t+phrase);p.remove()};
    p.append(dismiss);
    return p;
  }
  function checkOverlap(){
    const current=++version;
    clearTimeout(copyTimer);$('overlap').replaceChildren();
    copyTimer=setTimeout(async()=>{
      if(!card||version!==current)return;
      const phrase=await copiedRun(draft());
      const hint='Ten words match a source. Review this wording.';
      if(phrase && current===version && !dismissed.has(hint+phrase))$('overlap').append(advice(hint,phrase));
    },200);
  }
  function refresh() {
    if(!card)return;
    const c=draft(),check=assess(c),changed=dirty(),eligible=card.mode==='saved' && !changed;
    const ready=eligible && panel.ready() && complete(c,decision());
    const expired=Date.now()>=card.expires*1000;
    write('badge','Tier '+check.tier+' · '+card.topic+' · '+card.mode);
    for(const id of ['te','tp','be','bp']){
      const s=$(id).value,brief=id[0]==='b',limit=brief?360:130;
      write(id+'Count',size(s)+' / '+limit+(brief?' · '+words(s)+' / 80':''));
      $(id+'Count').classList.toggle('warn',size(s)>limit||words(s)>80);
    }
    $('sensitive').hidden=check.tier!=='C';
    $('preview').disabled=$('approve').disabled=!ready||expired;
    $('save').disabled=expired || !panel.ready() || ![...c.title,...c.summary].every(s=>s.trim()) || (c.primary && !$('primaryLink').validity.valid);
    $('reject').disabled=$('hold').disabled=expired||changed;
    $('decide').disabled=expired||changed||question==='held'&&!$('reasonHeld').value.trim();
    write('saved',expired?'Expired':changed?'Unsaved changes':card.mode==='saved'?'Saved revision':'Save before approval');
    write('hint',expired?'The 48-hour review period ended.':!eligible?'Save the draft before reviewing it.':
      check.errors.length?'Resolve the checks above.':ready?'Review both editions before approving.':'Complete each evidence check to preview.');
    const nodes=check.errors.map(t=>{const p=el('p',t);p.className='warn';return p});
    for(const t of check.tips)if(!dismissed.has(t))nodes.push(advice(t));
    $('findings').replaceChildren(...nodes);
  }
  function show(c) {
    clear();card=c;
    $('cards').hidden=true;$('story').hidden=false;
    write('storyName',c.title[0]);write('why',c.reason+(c.mode==='held'&&c.reasonHeld?' Hold reason · '+c.reasonHeld:''));
    write('timing','Received '+date(c.created*1000)+' · Expires '+date(c.expires*1000)+' IST');
    for(const s of c.sources)$('links').append(link(s.name+(s.date?' · '+s.date:'')+' ↗',s.url));
    $('secondField').hidden=!!c.sources.length;
    $('second').value=c.supporting;
    $('amend').hidden=!['pull','correct'].includes(c.context?.action);
    [$('ce').value,$('cp').value]=c.correction;
    for(const [i,v] of [...c.title,...c.summary,c.primary,c.note,c.reasonHeld].entries())$(fields[i]).value=i<4&&v==='—'?'':v;
    $('person').checked=c.privatePerson;
    panel.show(c);
    refresh();checkOverlap();
  }
  async function list(data) {
    clear();
    const root=$('cards');
    if(!data.cards.length)root.append(el('p',data.skipped?'No readable drafts available.':'No stories waiting for review.'));
    if(data.skipped)root.append(el('p','Some cards could not be validated. They remain private.'));
    for(const c of data.cards){
      const button=el('button','');
      const head=el('span','Tier '+c.tier+' · '+c.mode+' · '+Math.max(0,Math.floor((data.at-c.created)/3600))+'h old');
      head.className='eyebrow';
      button.append(head,el('strong',c.title==='—'?'New draft':c.title),el('span',c.sources.map(s=>s.name).join(' · ')||'Add original evidence'));
      button.onclick=()=>act(async()=>show((await request('card',{issue:c.issue})).card));
      root.append(button);
    }
  }
  async function reload(){
    if(card)show((await request('card',{issue:card.issue})).card);
    else await list(await request('queue'));
  }
  async function submit(action) {
    const c=draft();
    const op=pending?.action===action?pending.op:encode(crypto.getRandomValues(new Uint8Array(24)));
    pending={op,action};
    const b={action,op,issue:card.issue,revision:card.revision,note:c.note,reasonHeld:action==='held'?$('reasonHeld').value.trim():''};
    if(action==='saved')Object.assign(b,{title:c.title,summary:c.summary,primary:c.primary,privatePerson:c.privatePerson,
      supporting:c.supporting,correction:c.correction,image:c.image});
    if(action==='queued'){
      Object.assign(b,decision());
      const {options}=await request('confirm',b);
      if(options)Object.assign(b,await confirmDevice(options));
    }
    const result=await request('decision',b);
    if(result.event!==action)throw new Error('revision');
    if(action==='saved')await reload();else await list(await request('queue'));
    write('message',ops[action]);$('message').scrollIntoView({block:'nearest'});
  }
  $('back').onclick=()=>{if(leave())act(async()=>list(await request('queue')))};
  $('story').oninput=e=>{
    if(['te','tp','be','bp'].includes(e.target.id))checkOverlap();
    if(e.target.id==='reasonHeld'){pending=null;refresh();return}
    if(!boxes.includes(e.target) && !['read','typed'].includes(e.target.id))reset();
    else {$('final').hidden=true;pending=null}
    wasDirty=dirty();refresh();
  };
  $('save').onclick=()=>act(()=>submit('saved'));
  for(const [button,mode] of [['hold','held'],['reject','rejected']])$(button).onclick=()=>{
    question=mode;$('question').hidden=false;$('final').hidden=true;
    $('holdField').hidden=mode!=='held';
    write('questionText',mode==='held'?'A hold keeps the current expiry.':'Reject this revision and remove it from the queue?');
    write('decide',mode==='held'?'Confirm hold':'Confirm rejection');
    refresh();$('question').scrollIntoView({block:'nearest'});
  };
  $('cancel').onclick=()=>$('question').hidden=true;
  $('decide').onclick=()=>act(()=>submit(question));
  $('preview').onclick=()=>{
    $('copy').replaceChildren();$('question').hidden=true;
    for(let i=0;i<2;i++){
      const box=el('div','');
      box.lang=i?'pa':'en';
      panel.preview(box,i);
      if(!$('amend').hidden)box.append(el('p',(i?'ਸੋਧ':'Correction')+' · '+card.context.date+' · '+card.correction[i]));
      box.append(el('h3',card.title[i]),el('p',card.summary[i]));
      for(const s of card.sources)box.append(link(s.name+(s.date?' · '+s.date:''),s.url));
      if(card.primary)box.append(link(i?'ਮੂਲ ਰਿਕਾਰਡ':'Primary record',card.primary));
      if(card.supporting)box.append(link(i?'ਹੋਰ ਸਰੋਤ':'Supporting record',card.supporting));
      $('copy').append(box);
    }
    $('final').hidden=false;$('final').scrollIntoView({block:'start'});
  };
  $('approve').onclick=()=>act(()=>submit('queued'));
  window.addEventListener('beforeunload',e=>{if(wasDirty){e.preventDefault();e.returnValue=true}});
  return {list,clear,leave,refresh,reload,active:()=>!!card};
}
