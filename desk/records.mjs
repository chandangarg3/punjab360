import {compare,validPair} from "./match-news.mjs";
// Fixed, bilingual record types only. Never render a headline or description from a feed.
import settings from "./reader.json" with {type:"json"};
const {assembly,rbi,media,topics,exclude} = settings;
const day = 86400000;
const iso = ms => new Date(ms).toISOString().slice(0,10);
const clean = s => s.replace(/<[^>]+>/g," ").replace(/&nbsp;|&#160;/g," ").replace(/&#8377;/g,"₹").replace(/\s+/g," ").trim();
const recent = (d,today) => d<=today && Date.parse(today)-Date.parse(d)<=7*day;
const months = "ਜਨਵਰੀ ਫ਼ਰਵਰੀ ਮਾਰਚ ਅਪ੍ਰੈਲ ਮਈ ਜੂਨ ਜੁਲਾਈ ਅਗਸਤ ਸਤੰਬਰ ਅਕਤੂਬਰ ਨਵੰਬਰ ਦਸੰਬਰ".split(" ");
const month = d => new Date(d).toLocaleString("en-US",{month:"long",timeZone:"UTC"});
function check(ok) {if(!ok) throw Error("Evidence needs review");}
async function read(url, pdf=false) {
  const controller=new AbortController();
  const cancel=setTimeout(()=>controller.abort(),16000);
  try {
  const r = await fetch(url,{redirect:"manual",signal:controller.signal,
    headers:{"user-agent":"The Punjab Index/1.0 (+https://the-punjab-index.cg1.workers.dev/en/about)"}});
  if(!r.ok)throw Object.assign(Error("HTTP"),{code:r.status});
  check(r.body);
  const reader=r.body.getReader(), parts=[];
  let size=0;
  for (;;) {
    const {value,done}=await reader.read();
    if(done) break;
    size+=value.length;
    if(size>(pdf?5000000:2000000)) { await reader.cancel(); throw Error("Size limit"); }
    parts.push(value);
  }
  const data=new Uint8Array(size);
  let i=0;
  for(const p of parts){ data.set(p,i); i+=p.length; }
  if(!pdf) return new TextDecoder().decode(data);
  check(new TextDecoder().decode(data.slice(0,5))==="%PDF-" && new TextDecoder().decode(data.slice(-2048)).includes("%%EOF"));
  return Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",data)),x=>x.toString(16).padStart(2,"0")).join("");
  } finally { clearTimeout(cancel); }
}

export async function notices(html,today,get) {
  const found=new Map();
  let valid=0;
  for(const m of html.matchAll(/<a\b[^>]*\shref=["']https:\/\/cms\.neva\.gov\.in\/NeVA\/PB\/FileStructures\/+Notices\/([\w-]+\.pdf)["'][^>]*>([\s\S]*?)<\/a>/gi)) {
    const line=clean(m[2]).match(/^(.+?)\s*-\s*\(\s*(\d\d)\/(\d\d)\/(\d{4})\s*\)$/);
    if(!line) continue;
    valid++;
    const date=[line[4],line[3],line[2]].join("-");
    if(!recent(date,today)||iso(date)!==date) continue;
    const title=line[1].match(/^(Sine[- ]die|List of Business) (\d{1,2})(?:st|nd|rd|th)? ([A-Za-z]+),? (\d{4})(?: \((?:Punjabi|English)\))?$/i);
    if(!title) continue;
    const end=/^sine/i.test(title[1]);
    const sitting=iso(Date.parse(title[3]+" "+title[2]+", "+title[4]+" 00:00:00 UTC"));
    if(month(sitting).toLowerCase()!==title[3].toLowerCase() || Number(sitting.slice(-2))!==Number(title[2]) ||
       Math.abs(Date.parse(sitting)-Date.parse(date))>7*day || (end && date!==sitting)) continue;
    const id="sitting-"+sitting;
    if(found.has(id) && (!end || found.get(id).phase==="close")) continue;
    const url="https://cms.neva.gov.in/NeVA/PB/FileStructures/Notices/"+m[1];
    const en=Number(title[2])+" "+month(sitting)+" "+title[4];
    const pa=Number(title[2])+" "+months[Number(sitting.slice(5,7))-1]+" "+title[4];
    found.set(id,{id,date,kind:"official",category:"politics",related:"assembly",phase:end?"close":"agenda",
      title:end?["Punjab Assembly posts adjournment notice","ਪੰਜਾਬ ਵਿਧਾਨ ਸਭਾ ਨੇ ਬੈਠਕ ਮੁਲਤਵੀ ਕਰਨ ਦਾ ਨੋਟਿਸ ਜਾਰੀ ਕੀਤਾ"]:
        ["Punjab Assembly lists business for "+en,"ਪੰਜਾਬ ਵਿਧਾਨ ਸਭਾ ਦੀ "+pa+" ਦੀ ਕਾਰਜ ਸੂਚੀ"],
      summary:end?["The Assembly listed a sine die notice for "+en+". No date is fixed for the next sitting. The notice alone does not establish which proposals passed.",
        "ਵਿਧਾਨ ਸਭਾ ਨੇ "+pa+" ਲਈ ਬੈਠਕ ਅਣਮਿੱਥੇ ਸਮੇਂ ਵਾਸਤੇ ਮੁਲਤਵੀ ਕਰਨ ਦਾ ਨੋਟਿਸ ਜਾਰੀ ਕੀਤਾ। ਕਿਹੜੇ ਮਤੇ ਪਾਸ ਹੋਏ, ਇਸ ਲਈ ਕਾਰਵਾਈ ਦਾ ਰਿਕਾਰਡ ਵੇਖੋ।"]:
        ["The agenda identifies planned business. Debate and voting records are needed to establish decisions.",
         "ਕਾਰਜ ਸੂਚੀ ਵਿੱਚ ਤਜਵੀਜ਼ ਕੀਤੇ ਕੰਮ ਹਨ। ਫ਼ੈਸਲਿਆਂ ਦੀ ਪੁਸ਼ਟੀ ਲਈ ਬਹਿਸ ਅਤੇ ਵੋਟਾਂ ਦਾ ਰਿਕਾਰਡ ਵੇਖੋ।"],
      sources:[{name:assembly.name,url},{name:"NeVA",url:assembly.url}]});
  }
  check(valid);
  return Promise.all([...found.values()].slice(0,3).map(async r=>({...r,evidence:await get(r.sources[0].url,true)})));
}

const field=(s,k)=>(s.match(new RegExp("<"+k+"(?:\\s[^>]*)?>([\\s\\S]*?)</"+k+">","i"))?.[1]||"").trim().replace(/^<!\[CDATA\[([\s\S]*)\]\]>$/,"$1").trim();
const rows=s=>Array.from(s.matchAll(/<tr\b[^>]*>([\s\S]*?)<\/tr>/gi),r=>
  Array.from(r[1].matchAll(/<t[hd]\b[^>]*>([\s\S]*?)<\/t[hd]>/gi),c=>clean(c[1])));
function amount(s){check(/^\d{1,6}(?:\.\d{1,4})?$/.test(s)); return Math.round(Number(s)*10000);}
export function reconcile(short,full,date) {
  check([short,full].every(s=>clean(s).includes("₹ Crore")));
  check(clean(full).replace(/ 0/g," ").includes(month(date)+" "+Number(date.slice(8))+", "+date.slice(0,4)));
  const summary=rows(short), a=[], b=[];
  check(summary.filter(r=>r.slice(1,4).join("|")==="State|Amount to be raised (₹ Crore)|Amount Accepted (₹ Crore)").length===1);
  let active=false;
  for(const r of summary){
    if(r.length===6){active=/^Punjab\s*[*#]?$/i.test(r[1]);check(!active||!a.length);}
    else if(r.length!==4)active=false;
    if(active)a.push([amount(r.at(-4)),r.at(-3)==="-"?0:amount(r.at(-3))]);
  }
  for(const t of full.matchAll(/<table\b[^>]*>([\s\S]*?)<\/table>/gi)){
    const data=rows(t[1]);
    (data[0]||[]).forEach((name,i)=>{
      if(!/^PUNJAB SGS \d{4}\s*[*#]?$/i.test(name))return;
      b.push(["Notified Amount","Total Allotment Amount"].map(label=>{
        const matches=data.filter(r=>r[0]===label);
        check(matches.length===1&&matches[0].length===data[0].length);
        return amount(matches[0][i]);
      }));
    });
  }
  check(a.length && a.every(([v,w])=>v>0&&v>=w) && JSON.stringify(a.sort())===JSON.stringify(b.sort()));
  return [0,1].map(i=>a.reduce((n,r)=>n+r[i],0)/10000);
}

export function auctions(xml,today) {
  check(!/<!DOCTYPE/i.test(xml)&&field(xml,"title")==="PRESS RELEASES FROM RBI"&&xml.includes("<item>"));
  const pairs=new Map();
  for(const [item] of xml.matchAll(/<item>[\s\S]*?<\/item>/gi)){
    const title=field(item,"title").toLowerCase(),url=field(item,"link"),pub=field(item,"pubDate");
    if(!/^\w{3}, \d{1,2} \w{3} \d{4} /.test(pub))continue;
    const date=iso(Date.parse(pub.split(" ").slice(1,4).join(" ")+" 00:00:00 UTC"));
    if(!recent(date,today))continue;
    check(!(/corrigendum|revision|correction/.test(title)&&title.includes("state government")));
    const idx=["result of yield/price based auction of state government securities","state government securities - full auction result"].indexOf(title);
    const body=field(item,"description");
    if(idx<0||!/\bPunjab\b/i.test(body))continue;
    check(/^https:\/\/www\.rbi\.org\.in\/scripts\/BS_PressReleaseDisplay\.aspx\?prid=\d+$/i.test(url));
    const pair=pairs.get(date)||[];
    check(!pair[idx]); pair[idx]={body,url}; pairs.set(date,pair);
  }
  return [...pairs].map(([date,[a,b]])=>{
    check(a && b && a.url!==b.url);
    const amounts=reconcile(a.body,b.body,date);
    const [v,w]=amounts.map(n=>n.toLocaleString("en-IN",{maximumFractionDigits:4}));
    return {id:"sgs-"+date,date,kind:"official",category:"economy",related:"borrowing",amounts,
      title:["Punjab securities auction sees ₹"+w+" crore allotted","ਪੰਜਾਬ ਦੀਆਂ ਸਰਕਾਰੀ ਪ੍ਰਤੀਭੂਤੀਆਂ ਦੀ ਨਿਲਾਮੀ ਵਿੱਚ ₹"+w+" ਕਰੋੜ ਦੀ ਅਲਾਟਮੈਂਟ"],
      summary:["Punjab notified ₹"+v+" crore for auction. RBI recorded ₹"+w+" crore allotted. Repayments and other borrowing also affect total state debt.",
        "ਪੰਜਾਬ ਨੇ ₹"+v+" ਕਰੋੜ ਦੀ ਨਿਲਾਮੀ ਦਾ ਐਲਾਨ ਕੀਤਾ ਸੀ। ਰਿਜ਼ਰਵ ਬੈਂਕ ਅਨੁਸਾਰ ₹"+w+" ਕਰੋੜ ਦੀ ਅਲਾਟਮੈਂਟ ਹੋਈ। ਪੁਰਾਣੇ ਕਰਜ਼ੇ ਦੀ ਅਦਾਇਗੀ ਅਤੇ ਹੋਰ ਉਧਾਰ ਦਾ ਵੀ ਕੁੱਲ ਕਰਜ਼ੇ ਉੱਤੇ ਅਸਰ ਪੈਂਦਾ ਹੈ।"],
      sources:[{name:"RBI · summary",url:a.url},{name:"RBI · allotments",url:b.url}]};
  });
}

const previous=d=>iso(Date.parse(d.slice(0,7)+"-01")-day).slice(0,7)+"-01";
export function query(today) {
  const a=previous(today),b=previous(a),c=previous(b);
  const years=[...new Set([a,b,c].flatMap(x=>[+x.slice(0,4)-1,+x.slice(0,4)]))].sort();
  return "https://api.mospi.gov.in/api/cpi/getCPIData?base_year=2024&year="+years.join(",")+
    "&month_code="+[a,b,c].map(x=>+x.slice(5,7)).join(",")+"&state_code=1,28&division_code=0&limit=100";
}

export function prices(input,today) {
  const {statusCode,meta_data,data}=JSON.parse(input);
  check(statusCode===true&&meta_data.totalPages===1&&meta_data.totalRecords===data.length);
  const values=new Map();
  let latest="";
  for(const r of data){
    check(r.base_year==="2024"&&r.series==="Current"&&r.division==="CPI (General)"&&
      ["group","class","item","sub_class","imputation"].every(k=>r[k]===null));
    const d=iso(Date.parse(r.month+" 1, "+r.year+" 00:00:00 UTC"));
    const key=[d,r.state,r.sector].join();
    check(month(d)===r.month && d.slice(0,7)<today.slice(0,7) && !values.has(key));
    values.set(key,r);
    if(d>latest)latest=d;
  }
  check(latest>=previous(previous(today)));
  function number(n){check(typeof n==="string" && /^-?\d{1,4}(?:\.\d{1,2})?$/.test(n)); return +n;}
  function ratesFor(d){
    const result=[["Punjab","Combined"],["All India","Combined"],["Punjab","Rural"],["Punjab","Urban"]].map(([a,s])=>{
      const y=+d.slice(0,4)-1;
      const row=values.get([d,a,s].join());
      const base=number(values.get([y+d.slice(4),a,s].join()).index), level=number(row.index), rate=number(row.inflation);
      const h=.005;
      check(base>=1 && level>=1 && Math.abs(rate)<100 && rate>=100*(level-h)/(base+h)-100-h && rate<=100*(level+h)/(base-h)-100+h);
      return rate;
    });
    if(d==="2026-11-01")check(result.join()==="5.89,6.17,5.88,5.91");
    return result;
  }
  const rates=ratesFor(latest), prior=ratesFor(previous(latest)), period=latest.slice(0,7);
  const pb=rates[0].toFixed(2),india=rates[1].toFixed(2),old=prior[0].toFixed(2);
  const en=month(latest)+" "+period.slice(0,4), pa=months[+period.slice(5)-1]+" "+period.slice(0,4);
  return [{id:"punjab-prices-"+period,period,rates,prior,kind:"official",related:"prices",category:"economy",observed:true,date:today,
    title:["Punjab’s annual inflation rate in "+en+" was "+pb+"%",pa+" ਵਿੱਚ ਪੰਜਾਬ ਦੀ ਸਾਲਾਨਾ ਮਹਿੰਗਾਈ ਦਰ "+pb+"% ਰਹੀ"],
    summary:["Punjab’s annual CPI inflation was "+pb+"%, compared with "+old+"% a month earlier. India recorded "+india+"%. These provisional averages can differ from an individual household’s experience.",
      "ਪੰਜਾਬ ਦੀ ਸਾਲਾਨਾ ਖਪਤਕਾਰ ਮਹਿੰਗਾਈ ਦਰ "+pb+"% ਸੀ। ਪਿਛਲੇ ਮਹੀਨੇ ਇਹ ਦਰ "+old+"% ਸੀ। ਭਾਰਤ ਦੀ ਦਰ "+india+"% ਸੀ। ਇਹ ਮੁੱਢਲੇ ਔਸਤ ਅੰਕੜੇ ਹਨ। ਹਰ ਘਰ ਦੇ ਖ਼ਰਚੇ ਵੱਖਰੇ ਹੋ ਸਕਦੇ ਹਨ।"],
    sources:[{name:"MoSPI · CPI",url:query(iso(Date.parse(latest)+32*day))}]}];
}

function privateLeads(xml,source,today,pool) {
  check(!/<!DOCTYPE/i.test(xml) && (field(xml,"title").toLowerCase().includes(source.expected.toLowerCase()) ||
    (source.channel_home && field(xml,"link")===source.channel_home)));
  const rows=Array.from(xml.matchAll(source.atom?/<entry\b[^>]*>[\s\S]*?<\/entry>/gi:/<item\b[^>]*>[\s\S]*?<\/item>/gi));
  check(rows.length);
  const leads=[];
  for(const [item] of rows){
    const title=clean(field(item,"title"));
    const url=source.atom?item.match(/<link\b[^>]*href="([^"]+)"/i)?.[1]:field(item,"link");
    const ms=Date.parse(field(item,"pubDate")||field(item,"published")||field(item,"updated"));
    if(!Number.isFinite(ms)||!URL.canParse(url)||!url.startsWith("https://")||!source.hosts.includes(new URL(url).host))continue;
    const date=iso(ms+19800000);
    if(pool && recent(date,today) && !/[<>"\\\s]/.test(url)){
      const raw=field(item,"description").replace(/&lt;/g,"<").replace(/&gt;/g,">");
      const description=clean(raw.split(/<\/p\s*>/i,1)[0]).slice(0,1000);
      const author=clean(field(item,"dc:creator"));
      pool.push({en:source.name==="The Tribune Punjab",title,description,author,date,url,text:title+" "+clean(raw)});
    }
    if(!recent(date,today)||(source.regional&&Date.parse(today)-Date.parse(date)>3*day)||new RegExp(exclude,"i").test(title))continue;
    if(source.punjabi&&!/[\u0a00-\u0a7f]/.test(title))continue;
    if(!source.regional && !new RegExp(settings.local,"i").test(title) && !(source.india&&/\bPunjab\b/i.test(title)))continue;
    const topic=Object.keys(topics).find(t=>new RegExp(topics[t],"i").test(title));
    if(topic && url.length<=550)leads.push({date,url,topic,publisher:source.name});
  }
  return leads;
}

export async function scan(now,get=read) {
  const today=iso(now+19800000);
  const jobs=[assembly,rbi,{name:"MoSPI · CPI",url:query(today)},...media];
  const results=[],pool=[];
  const channels=new Set(["The Tribune Punjab","ABP Sanjha","ABP Sanjha · Punjab"]);
  // Keep the concurrent outbound requests below the Workers limit.
  for(let i=0;i<jobs.length;i+=3){
    results.push(...await Promise.all(jobs.slice(i,i+3).map(async source=>{
      let phase="request";
      try {
        const raw=await get(source.url);
        phase="validation";
        const result=source===assembly?await notices(raw,today,get):source===rbi?auctions(raw,today):
          source===jobs[2]?prices(raw,today):privateLeads(raw,source,today,channels.has(source.name)?pool:null);
        return {name:source.name,ok:true,result};
      } catch(e) {
        const reason=Number.isInteger(e.code) ? "HTTP "+e.code : phase+" "+(["TypeError","SyntaxError","RangeError","AbortError","ReferenceError"].includes(e.name)?e.name:"failed");
        console.warn("Source check unavailable",source.name,reason);
        return {name:source.name,ok:false,reason,result:[]};
      }
    })));
  }
  for(const card of results.slice(0,3).flatMap(r=>r.result)) {
    if(card.rates || card.amounts){
      const bytes=new TextEncoder().encode(JSON.stringify([card.rates,card.prior,card.amounts]));
      card.tableHash=Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",bytes)),
                              x=>x.toString(16).padStart(2,"0")).join("");
    }
  }
  const paired=[...channels].every(name=>results.some(r=>r.name===name&&r.ok));
  const verified=paired?await compare(pool,today):{cards:[],conflicts:new Set()};
  return {paired,conflicts:verified.conflicts,health:results.map(({name,ok,reason})=>({name,ok,reason})),cards:results.slice(0,3).flatMap(r=>r.result).concat(verified.cards),
    leads:results.slice(3).flatMap(r=>r.result)};
}

export function update(base,last,result,now) {
  const time=new Date(now).toISOString();
  const heartbeat={attempted_at:time,cycles:(last?.cycles||0)+1,trigger:"cloudflare-alarm",health:result.health,comparison_ready:!!result.paired};
  const byId=new Map(base.items.map(r=>[r.id,r]));
  const extra=new Map();
  const withdrawn=new Set([...(base.withdrawn||[]),...(last?.withdrawn||[])]);
  const allowed=r=>validPair(r)||r.kind==="official" && !r.verification && (
    (r.related==="assembly" && r.category==="politics" && r.id.startsWith("sitting-")) ||
    (r.related==="prices" && r.category==="economy" && r.id.startsWith("punjab-prices-")) ||
    (r.related==="borrowing" && r.category==="economy" && r.id.startsWith("sgs-")));
  const seen=new Set(base.items.flatMap(r=>r.sources.map(s=>s.url)));
  // A failed refresh cannot restore a supplement withdrawn in the static edition.
  if(!result.health.slice(0,3).some(h=>h.ok))return {...last,...heartbeat,
    items:(last?.items||[]).filter(r=>!validPair(r)&&allowed(r)&&!withdrawn.has(r.id)),withdrawn:[...withdrawn]};
  for(const r of [...(last?.items||[]),...result.cards]){
    if(!allowed(r))continue;
    if(withdrawn.has(r.id))continue;
    if(validPair(r)){
      // Re-qualify at each scan. No re-publication after a hold or reuse of either URL.
      if(!result.cards.includes(r)||r.sources.some(s=>seen.has(s.url)||result.conflicts?.has(s.url)))continue;
      if(!result.paired||base.paused||base.election_silence||!base.checked_at||
        !(now>=Date.parse(base.checked_at)&&now-Date.parse(base.checked_at)<86400000))continue;
      r.sources.forEach(s=>seen.add(s.url));
    }
    const baseline=byId.get(r.id);
    const current=extra.get(r.id)||baseline;
    if(current && current.phase===r.phase && ["rates","prior","amounts","evidence","tableHash"].some(
        k=>current[k]!=null && r[k]!=null && JSON.stringify(current[k])!==JSON.stringify(r[k]))) {
      withdrawn.add(r.id);
      extra.delete(r.id);
      continue;
    }
    // Approved records win. Only a sitting's adjournment can supersede its agenda.
    if(current && !(current.phase==="agenda" && r.phase==="close" && current.kind==="official"))continue;
    if(Date.parse(time)-Date.parse(r.date)>(r.period?45:30)*day)continue;
    extra.set(r.id,{...r,desk:true});
  }
  return {...heartbeat,checked_at:time,sources:result.health,items:[...extra.values()],withdrawn:[...withdrawn]};
}

export async function runAlarm(store,load,collect=scan,start=Date.now()) {
  const last=await store.get("public");
  // Reserve the next cycle before the first network call. Confirm the timer twice at setup.
  await store.setAlarm(start+(last?.checked_at ? 7200000 : 120000));
  try {
    const raw=await load();
    check(raw.ok);
    const base=JSON.parse((await raw.text()).replace(/^window\.punjabNews\s*=\s*/,"").replace(/;\s*$/,""));
    const result=await collect(start);
    const next=update(base,last,result,start);
    if(result.paired===false||result.health.slice(0,3).every(s=>!s.ok)) await store.setAlarm(start+1800000);
    await store.put("public",next);
    await store.put("private",result.leads.slice(0,50));
    console.log("Punjab source check",JSON.stringify(result.health),"review leads",result.leads.length);
  } catch(error) {
    console.error("Check failed",error.name);
    await store.setAlarm(start+1800000);
  }
}
