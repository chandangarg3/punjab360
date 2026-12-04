(() => {
  const $ = id => document.getElementById(id);
  const map = $('atlas-map'), detail = $('atlas-detail'), tip = $('atlas-tip');
  const {seats, rivers, towns, regions, parties} = window.atlasRecords;
  const districts = window.atlasDistricts, pa = document.documentElement.lang === 'pa';
  const t = (en,pb) => pa ? pb : en;
  const local = pair => pair[Number(pa)];
  const title = s => pa ? s.name_pa : s.name;
  const esc = s => String(s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const neutral = '#c9d0ca', colors = {AAP:'#4977a5',INC:'#39937a',SAD:'#dca852',BJP:'#cb7448',BSP:'#7775a7',IND:'#68727d',LIP:'#9d5786'};
  const shades = ['#d6e8dd','#94c4ad','#579781','#23634f'];
  const ns = 'http://www.w3.org/2000/svg';
  function svg(tag, attrs, parent=map) {
    const el=document.createElementNS(ns,tag);
    Object.entries(attrs).forEach(([k,v])=>el.setAttribute(k,v)); parent.append(el); return el;
  }
  const defs = svg('defs',{});
  const hatch = svg('pattern',{id:'region-undetermined',patternUnits:'userSpaceOnUse',width:8,height:8,patternTransform:'rotate(35)'},defs);
  svg('rect',{width:8,height:8,fill:'#f4e4bb'},hatch);
  svg('rect',{width:2,height:8,fill:'#987598'},hatch);
  const uncertain = t('Cultural association uncertain','ਸੱਭਿਆਚਾਰਕ ਸਬੰਧ ਅਸਪਸ਼ਟ');
  const districtWash = svg('g',{'pointer-events':'none','aria-hidden':'true'});
  const districtPalette = ['#c9a4ce','#dfb074','#94c3aa','#94b6d7','#e0a79d','#b3bd82','#a6c9cd'];
  districts.forEach((d,i)=>{
    const shape=svg('path',{d:d.d,'fill-rule':'evenodd'},districtWash);
    shape.style.fill=districtPalette[i % districtPalette.length];
    shape.style.stroke='none';
  });
  const plots = svg('g',{class:'plots'}), paths = new Map();
  let locked, mode='regions', drag, moved=false;
  let box=[-18,0,615,665];
  function view() {
    map.setAttribute('viewBox',box.join(' '));
    const scale=document.querySelector('.map-scale span');
    scale.style.width=(50/111.2*200*map.getScreenCTM().a)+'px';
    $('atlas-minus').disabled=box[2]>=615;
    $('atlas-plus').disabled=box[2]<=86;
  }
  function zoom(k) {
    const w=Math.max(85,Math.min(615,box[2]*k)), h=w*665/615;
    box=[box[0]+(box[2]-w)/2,box[1]+(box[3]-h)/2,w,h]; view();
  }
  function districtName(s){return s.district.replace('Sahibzada Ajit Singh Nag*','SAS Nagar');}
  function regionName(s){
    if(s.region==="malwa" && s.puadh_place) return t("Malwa · local Puadh association","ਮਾਲਵਾ · ਪੁਆਧ ਨਾਲ ਵੀ ਸਬੰਧ");
    return regions[s.region] ? local(regions[s.region]) : uncertain;}
  function stats(s) {
    const past=s?.history?.[mode];
    if (!s && (mode === '2012' || mode === '2017')) {
      const counts = new Map();
      for (const seat of seats) {
        const party = seat.history[mode]?.party;
        if (party) counts.set(party, (counts.get(party) || 0) + 1);
      }
      const bars = [...counts].sort((a,b)=>b[1]-a[1]).map(([party,count]) =>
        '<div class="bar"><span>'+esc(party)+'</span><i style="width:'+count/117*100+'%;background:'+(colors[party]||neutral)+'"></i><b>'+count+'</b></div>').join('');
      detail.innerHTML='<h2>'+mode+' · '+t('Assembly results','ਵਿਧਾਨ ਸਭਾ ਨਤੀਜੇ')+'</h2><p>'+
        t('Seats won at the general election. Majority mark: 59 of 117.','ਆਮ ਚੋਣ ਵਿੱਚ ਜਿੱਤੀਆਂ ਸੀਟਾਂ। ਬਹੁਮਤ ਲਈ 117 ਵਿੱਚੋਂ 59 ਸੀਟਾਂ।')+
        '</p>'+bars+'<p><a href="seat-records.html">'+t('Constituency records','ਹਲਕਾਵਾਰ ਰਿਕਾਰਡ')+'</a></p>';
      return;
    }
    if(past){detail.innerHTML='<small>AC '+s.n+'</small><h2>'+esc(title(s))+'</h2><h3>'+mode+' · '+esc(past.winner)+'</h3><p>'+esc(past.party)+' · '+past.votes.toLocaleString()+' '+t("votes","ਵੋਟਾਂ")+'</p><p>'+t("Winning margin","ਜਿੱਤ ਦਾ ਫ਼ਰਕ")+' · '+past.margin.toLocaleString()+'</p><a href="ac-'+s.n+'.html">'+t("Election history","ਚੋਣ ਇਤਿਹਾਸ")+'</a>';return;}
    const chart=Object.entries(parties).sort((a,b)=>b[1]-a[1]).map(([p,n])=>'<div class="bar"><span>'+esc(p)+'</span><i style="width:'+n/117*100+'%;background:'+colors[p]+'"></i><b>'+n+'</b></div>').join('');
    detail.innerHTML=s ? '<small>AC '+s.n+' · '+esc(regionName(s))+'</small><h2>'+esc(title(s))+'</h2><p>'+esc(districtName(s))+' · '+t('district attribution','ਜ਼ਿਲ੍ਹਾ ਸਬੰਧ')+'</p><hr><small>'+t('2022 ASSEMBLY ELECTION','2022 ਵਿਧਾਨ ਸਭਾ ਚੋਣ')+'</small><h3>'+'<a href="'+s.winner_profile+'.html">'+esc(s.winner)+'</a></h3><p>'+esc(s.party)+' · '+s.votes.toLocaleString()+' '+t('votes','ਵੋਟਾਂ')+'</p><dl><dt>'+t('Winning margin','ਜਿੱਤ ਦਾ ਫ਼ਰਕ')+'</dt><dd>'+s.margin.toLocaleString()+'</dd><dt>'+t('Turnout','ਮਤਦਾਨ')+'</dt><dd>'+s.turnout+'%</dd><dt>'+t('Electors','ਵੋਟਰ')+'</dt><dd>'+s.electorate.toLocaleString()+'</dd></dl>'+(s.n===90?'<p>'+t('Turnout calculated by subtraction from ECI totals.','ਮਤਦਾਨ ਸੂਬਾਈ ਜੋੜ ਤੋਂ ਘਟਾ ਕੇ ਕੱਢਿਆ।')+'</p>':'')+'<a class="cta" href="ac-'+s.n+'.html">'+t('Explore constituency','ਹਲਕੇ ਦਾ ਵੇਰਵਾ')+'</a>': '<small>'+t('STATEWIDE','ਸਾਰਾ ਪੰਜਾਬ')+'</small><h2>'+t('Punjab at a glance','ਪੰਜਾਬ ਇੱਕ ਨਜ਼ਰ ਵਿੱਚ')+'</h2><div class="metrics"><div><strong>117</strong>'+t('Assembly seats','ਵਿਧਾਨ ਸਭਾ ਹਲਕੇ')+'</div><div><strong>59</strong>'+t('Full-house majority','ਬਹੁਮਤ ਦਾ ਅੰਕੜਾ')+'</div></div><h3>'+t('Seats won in 2022','2022 ਵਿੱਚ ਜਿੱਤੀਆਂ ਸੀਟਾਂ')+'</h3>'+chart+'<p><b>72.15%</b> · '+t('Statewide turnout, 2022','ਸੂਬਾਈ ਮਤਦਾਨ, 2022')+'</p><a href="seat-records.html">'+t('Browse election records','ਚੋਣ ਰਿਕਾਰਡ ਵੇਖੋ')+'</a>';
  }
  function representation(s) {
    if(s?.member) {
      const m=s.member;
      detail.insertAdjacentHTML('beforeend','<hr><h3>'+t('By-election winner','ਜ਼ਿਮਨੀ ਚੋਣ ਜੇਤੂ')+'</h3><a href="'+m.profile+'.html">'+esc(local(m.names))+'</a><p>'+t('2025 by-election','2025 ਜ਼ਿਮਨੀ ਚੋਣ')+' · '+m.party+' · '+m.margin.toLocaleString()+' '+t('vote margin','ਵੋਟਾਂ ਦਾ ਫ਼ਰਕ')+'</p><small>'+t('Record checked','ਰਿਕਾਰਡ ਦੀ ਜਾਂਚ')+' '+m.checked+'</small>');
    }
    if(s?.assembly_listing) {
      const r=s.assembly_listing;
      detail.insertAdjacentHTML('beforeend','<hr><h3>'+t('Assembly directory · 2 November 2026','ਵਿਧਾਨ ਸਭਾ ਸੂਚੀ · 2 ਨਵੰਬਰ 2026')+'</h3><a href="'+r.profile+'.html">'+esc(r.name)+'</a> · '+esc(r.party));
    } else if(s?.vacancy) {
      detail.insertAdjacentHTML('beforeend','<p><a href="'+s.vacancy.url+'">'+t('Assembly vacancy notice','ਹਲਕਾ ਖਾਲੀ ਹੋਣ ਦੀ ਸੂਚਨਾ')+' · '+s.vacancy.date+'</a></p>');
    }
  }
  function select(s) {
    locked=s; paths.forEach((p,n)=>p.classList.toggle('selected',n===s?.n));
    stats(s); representation(s); tip.hidden=true; $('atlas-matches').hidden=true;
  }
  function activate(el,fn) {
    el.addEventListener('click',()=>{if(!moved)fn();});
    el.addEventListener('keydown',e=>{if(['Enter',' '].includes(e.key)){e.preventDefault();fn();}});
  }
  for(const s of seats){
    const link=svg('a',{href:'ac-'+s.n+'.html','aria-label':s.n+' '+title(s)},plots);
    const p=svg('path',{d:s.d,'fill-rule':'evenodd'},link);
    paths.set(s.n,p);
    link.addEventListener('click',e=>{if(moved && e.detail) e.preventDefault();});
    link.addEventListener('focus',()=>{stats(s);representation(s);});
    p.onpointerenter=e=>{if(e.pointerType==='mouse'&&!drag){if(!locked){stats(s);representation(s);}tip.textContent=s.n+' · '+title(s)+' · '+(mode==='regions'?regionName(s):(s.history[mode]?.party||s.party)+' ('+(s.history[mode]?mode:'2022')+')');tip.hidden=false;}};
    p.onpointermove=e=>{const r=map.getBoundingClientRect();tip.style.left=Math.max(4,Math.min(r.width-tip.offsetWidth-4,e.clientX-r.left+12))+'px';tip.style.top=Math.max(0,e.clientY-r.top-42)+'px';};
    p.onpointerleave=()=>{tip.hidden=true;if(!locked)stats();};
  }
  const lines=svg('g',{class:'district-lines'});
  districts.forEach(d=>svg('path',{d:d.d},lines));
  rivers.forEach(r=>svg('path',{d:r.d,class:'river'}));
  const townsLayer=svg('g',{class:'places'}), districtLabels=svg('g',{class:'district-labels'});
  for(const town of towns){const [x,y]=town.xy;svg('circle',{cx:x,cy:y,r:2.6},townsLayer);svg('text',{x:x+4,y:y-3},townsLayer).textContent=local(town.name);}
  for(const d of districts){
    const el=svg('text',{x:d.xy[0],y:d.xy[1],tabindex:0,role:'button'},districtLabels);
    el.textContent=pa?d.name_pa:d.name;
    activate(el,()=>{select();locked=d;detail.innerHTML='<small>'+t('DISTRICT','ਜ਼ਿਲ੍ਹਾ')+'</small><h2>'+esc(el.textContent)+'</h2><p><a href="'+('district-'+d.id+'.html')+'">'+t('Explore district and constituencies','ਜ਼ਿਲ੍ਹਾ ਅਤੇ ਹਲਕੇ ਵੇਖੋ')+'</a></p>';});
  }
  function layer(){
    mode=$('atlas-layer').value;
    const bins=mode==='turnout'?[65,70,75]:[5000,15000,30000];
    const value=s=>mode==='turnout'?s.turnout:s.margin;
    const paint=s=>s.history[mode] ? (colors[s.history[mode].party]||neutral) : ({regions:regions[s.region]?.[2] || 'url(#region-undetermined)',party:colors[s.party],reservation:s.reservation==='SC'?'#73669d':'#d3dbd4',districts:'transparent',turnout:shades[bins.filter(b=>value(s)>=b).length],margin:shades[bins.filter(b=>value(s)>=b).length]})[mode]||neutral;
    for(const s of seats)paths.get(s.n).style.fill=paint(s);
    districtWash.style.display=mode==='districts'?'':'none';
    districtLabels.style.display=mode==='districts'?'':'none';townsLayer.style.display=mode==='districts'?'none':'';
    const entries=mode==='regions'?[...Object.values(regions).map(v=>[local(v),v[2]]),...seats.some(s=>!regions[s.region])?[[uncertain,'repeating-linear-gradient(125deg,#f4e4bb 0 4px,#987598 4px 6px)']]:[]]:(mode==='party'||mode==='2012'||mode==='2017')?Array.from(new Set(seats.map(s=>s.history[mode]?.party||s.party))).map(p=>[p,colors[p]||neutral]):mode==='reservation'?[['SC','#73669d'],['GEN','#d3dbd4']]:mode==='districts'?[[t('District colours follow the 23 district boundaries','ਰੰਗ 23 ਜ਼ਿਲ੍ਹਿਆਂ ਦੀਆਂ ਹੱਦਾਂ ਦਰਸਾਉਂਦੇ ਹਨ'),'#42594e']]:shades.map((c,i)=>[(['< '+bins[0],bins[0]+'–<'+bins[1],bins[1]+'–<'+bins[2],bins[2]+'+'][i])+(mode==='turnout'?'%':''),c]);
    $('atlas-legend').innerHTML=entries.map(([label,c])=>'<span><i style="--swatch:'+c+'"></i>'+esc(label)+'</span>').join('');
  }
  const input=$('atlas-search'), matches=$('atlas-matches');
  input.oninput=()=>{
    const q=input.value.trim().toLowerCase();matches.replaceChildren();matches.hidden=!q;
    const found=seats.filter(s=>String(s.n)===q||[s.name,s.name_pa].some(v=>v?.toLowerCase().includes(q))).slice(0,8);
    for(const s of found){const b=document.createElement('button');b.textContent=s.n+' · '+title(s);b.onclick=()=>{input.value=title(s);select(s);};matches.append(b);}
    if(!found.length)matches.textContent=t('No matching seats','ਕੋਈ ਹਲਕਾ ਨਹੀਂ ਮਿਲਿਆ');
  };
  input.onkeydown=e=>{if(e.key==='Enter')matches.querySelector('button')?.click();if(e.key==='ArrowDown')matches.querySelector('button')?.focus();if(e.key==='Escape')matches.hidden=true;};
  $('atlas-layer').onchange=()=>{layer();select(locked?.n?locked:null);};$('atlas-plus').onclick=()=>zoom(.75);$('atlas-minus').onclick=()=>zoom(1/.75);
  $('atlas-reset').onclick=()=>{box=[-18,0,615,665];input.value='';select();view();};
  $('atlas-full').onclick=()=>document.fullscreenElement?document.exitFullscreen():$('atlas-workspace').requestFullscreen();
  map.onpointerdown=e=>{moved=false;drag=[e.clientX,e.clientY,...box];};
  map.onpointermove=e=>{if(!drag||!e.buttons)return;const dx=e.clientX-drag[0],dy=e.clientY-drag[1];if(!moved&&Math.hypot(dx,dy)<5)return;moved=true;map.setPointerCapture(e.pointerId);const scale=map.getScreenCTM().a;box[0]=drag[2]-dx/scale;box[1]=drag[3]-dy/scale;view();tip.hidden=true;};
  window.addEventListener('pointerup',()=>drag=null);map.onpointercancel=()=>drag=null;
  map.addEventListener('wheel',e=>{if(e.ctrlKey||document.fullscreenElement){e.preventDefault();zoom(e.deltaY<0?.88:1/.88);}},{passive:false});
  new ResizeObserver(view).observe(map);
  layer();select(seats.find(s=>String(s.n)===new URLSearchParams(location.search).get('seat')));view();
})();

