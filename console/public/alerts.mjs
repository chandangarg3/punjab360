const $=id=>document.getElementById(id);
const el=(tag,text='')=>{const node=document.createElement(tag);node.textContent=text;return node};
function button(text,fn){
  const b=el('button',text);b.type='button';b.onclick=fn;return b;
}
function note(text){const p=el('p',text);p.className='note';return p}
function value(s){
  const v=String(s);
  return '"'+(/^[\s=+@-]/.test(v)?"'":'')+v.replaceAll('"','""')+'"';
}
export function csv(entries){
  const fields=['at','event','card','digest','note'];
  return 'Time (UTC),Event,Card,Content SHA-256,Reason\r\n'+entries.map(row=>
    fields.map(k=>value(k==='at'?new Date(row.at*1000).toISOString():row[k])).join(',')).join('\r\n')+'\r\n';
}
export function alertDesk({request,act,date,decode}){
  const box=$('noticeBox'),tools=$('logTools');
  const call=(action,data={})=>request('alerts',{action,...data});
  const info=note('');
  info.setAttribute('role','status');
  const supported=()=>('PushManager' in window && 'Notification' in window && 'serviceWorker' in navigator);
  async function toggle({enabled,key}){
    if(enabled){
      await call('unsubscribe');
      if(supported()){
        try {
          const reg=await navigator.serviceWorker.getRegistration();
          await (await reg?.pushManager.getSubscription())?.unsubscribe();
        } catch { /* Server opt-out already completed. */ }
      }
    }else{
      let sub;
      try{
        if(await Notification.requestPermission()!=='granted'){
          info.textContent='Notifications are disabled on this device.';return;
        }
        const reg=await navigator.serviceWorker.getRegistration();
        if(!reg?.active)throw Error();
        sub=await reg.pushManager.subscribe({userVisibleOnly:true,applicationServerKey:decode(key)});
      }catch{
        info.textContent='Push registration failed. Check this installation and its permissions.';return;
      }
      await call('subscribe',{subscription:sub.toJSON()});
    }
    await load();
  }
  async function load(){
    const data=await call('inbox');
    box.replaceChildren();
    const panel=el('article'),list=el('ol');
    info.textContent=data.enabled?'Push is on. Alerts contain no article text or actions.':
      !data.key?'Push setup is pending.':!supported()?'Install this app on a supported phone to enable push.':
      'Turn on generic alerts for this device.';
    panel.append(el('h2','Notifications'),info);
    if(data.enabled || (data.key && supported())){
      const actions=el('div');actions.className='actions';
      actions.append(button(data.enabled?'Turn off push':'Turn on push',()=>act(()=>toggle(data))));
      panel.append(actions);
    }
    panel.append(note(data.at?'Last inbox check · '+date(data.at*1000)+' IST':'Waiting for the first inbox check.'));
    for(const entry of data.entries){
      const item=el('li');
      item.append(el('strong',entry.message),note(date(entry.at*1000)+(entry.card?' · '+entry.card:'')));
      list.append(item);
    }
    if(!data.entries.length)panel.append(note('No alerts recorded.'));
    panel.append(list);
    box.append(panel);
  }
  const label=el('label','Search by event, card ID or hash');
  const search=el('input');
  search.id='auditQuery';search.type='search';search.maxLength=80;search.autocomplete='off';search.spellcheck=false;
  label.append(search);
  const results=el('ol'),state=note('');
  state.setAttribute('role','status');
  let query='',cursor=null;
  async function show(append=false){
    const term=append?query:search.value.trim();
    const data=await call('log',{query:term,before:append?cursor:null});
    query=term;cursor=data.before;
    if(!append)results.replaceChildren();
    for(const row of data.entries){
      const item=el('li');
      item.append(el('strong',row.event.replaceAll('_',' ')),note(date(row.at*1000)+(row.card?' · '+row.card:'')+' · '+row.note));
      if(row.digest){
        const hash=el('code');
        for(const chunk of row.digest.match(/.{1,12}/g))hash.append(chunk,el('wbr'));
        item.append(hash);
      }
      results.append(item);
    }
    state.textContent=results.childElementCount?'Matching events':'No matching events.';
    earlier.hidden=!cursor;
  }
  async function download(){
    const records=[],term=search.value.trim();
    let before=null;
    do {
      const data=await call('export',{query:term,before});
      records.push(...data.entries);
      before=data.before;
    }while(before);
    const a=el('a');
    const url=URL.createObjectURL(new Blob([csv(records)],{type:'text/csv;charset=utf-8'}));
    a.href=url;a.download='editorial-activity.csv';a.click();
    setTimeout(()=>URL.revokeObjectURL(url),3000);
    state.textContent='CSV prepared for the current search. Keep the file private.';
  }
  const go=()=>act(()=>show());
  search.onkeydown=e=>{if(e.key==='Enter')go()};
  const earlier=button('Earlier matches',()=>act(()=>show(true)));
  earlier.hidden=true;
  const actions=el('div');actions.className='actions';
  actions.append(button('Find',go),button('Export CSV',()=>act(download)));
  tools.append(label,actions,state,results,earlier);
  function clear(){
    box.replaceChildren();results.replaceChildren();info.textContent=state.textContent=search.value=query='';
    cursor=null;earlier.hidden=true;
  }
  return {load,clear};
}
