const $=id=>document.getElementById(id);
const local=t=>{
  if(!t||!Number.isFinite(Date.parse(t)))throw Error('invalid');
  return new Date(Date.parse(t)+19800000).toISOString().slice(0,16);
};
function row(values,host){
  const group=document.createElement('div');
  group.className='actions';
  values.forEach((v,i)=>{
    const label=document.createElement('label'),input=document.createElement('input');
    label.textContent=values.length===1?'Poll closes':i===0?'Restriction starts':'Restriction ends';
    input.type='datetime-local';
    if(v)input.value=local(v);
    input.required=true;label.append(input);group.append(label);
  });
  const remove=document.createElement('button');remove.textContent='Remove time';
  remove.onclick=()=>group.remove();
  group.append(remove);$(host).append(group);
}
export function controlPanel({stories,act}){
  let digest;
  const clear=()=>{
    $('polls').replaceChildren();$('windows').replaceChildren();digest=null;$('paused').checked=false;
  };
  const show=data=>{
    clear();digest=data.hash;
    $('paused').checked=data.pause;
    for(const t of data.polls)row([t],'polls');
    for(const pair of data.exit_windows)row(pair,'windows');
  };
  $('addPoll').onclick=()=>row([''],'polls');
  $('addWindow').onclick=()=>row(['',''],'windows');
  const times=id=>[...$(id).children].map(g=>[...g.querySelectorAll('input')].map(input=>{
    if(!input.reportValidity())throw Error('invalid');
    return input.value+':00+05:30';
  }));
  $('applyControls').onclick=()=>{
    try{
      const settings={pause:$('paused').checked,polls:times('polls').flat(),exit_windows:times('windows')};
      if(settings.exit_windows.some(([a,b])=>a>=b))throw Error('invalid');
      stories.send('settings',{topic:'controls',hash:digest,title:settings.pause?'PAUSE on':'PAUSE off',settings});
    }catch{act(async()=>{throw Error('invalid')})}
  };
  return {show,clear};
}
