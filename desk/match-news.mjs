// Only the agreed event and original attribution leave the Worker. Never store RSS text.
import rules from "./edge-rules.json" with {type:"json"};
const stop=rules.stop.map(pattern=>new RegExp(pattern,"i"));
const day=86400000;
const safeAuthor=a=>/^[A-Za-z. \u0a00-\u0a7f]{3,79}$/.test(a)&&a.trim().split(/\s+/).length>=2&&a.trim().split(/\s+/).length<=5&&
 !/bureau|desk|team|staff|news|agency|ਬਿਊਰੋ|ਡੈਸਕ|ਟੀਮ/i.test(a);
const blocked=r=>stop.some(pattern=>pattern.test(r.text+" "+r.author)) || /candidate|ਚੋਣ ਲੜ|ਅਸਤੀਫ|ਉਮੀਦਵਾਰ|not held|scandal|refuted|fake|misleading|ਹੋਣੀ|ਟਾਲ|ਝੂਠ/i.test(r.text);
function classify({title:t,description:d,en}) {
  if (/2027/.test(t+" "+d) && /chandigarh|ਚੰਡੀਗੜ੍ਹ/i.test(d)) {
    if(en && /\b(?:eci|election commission(?: of india)?) (?:team )?(?:reviews|reviewed|assesses|assessed)\b/i.test(t)
       && /\b(?:eci|election commission(?: of india)?)\b.{0,110}\b(?:reviewed|assessed)\b/i.test(d)
       && [t,d].every(s=>/punjab.{0,30}assembly (?:polls?|elections?)/i.test(s)) && /prepar/i.test(d))return "eci-review";
    if(!en && t.includes("ਚੋਣ ਕਮਿਸ਼ਨ") && d.includes("ਭਾਰਤ") && d.includes("ਵਿਧਾਨ ਸਭਾ") &&
       [t,d].every(s=>["ਪੰਜਾਬ","ਚੋਣ","ਤਿਆਰੀ","ਜਾਇਜ਼ਾ ਲਿਆ"].every(k=>s.includes(k))))return "eci-review";
  }
  if(en && /\bpunjab cabinet (?:meeting|meet)\b/i.test(t)
      && /(?:punjab cabinet met|meeting of the punjab cabinet (?:was held|took place)|punjab cabinet meeting (?:was held|took place)) in chandigarh\b/i.test(d))return "cabinet-review";
  if(!en && /ਪੰਜਾਬ (ਕੈਬਨਿਟ|ਮੰਤਰੀ ਮੰਡਲ)/.test(t) &&
     /ਪੰਜਾਬ (?:ਕੈਬਨਿਟ|ਮੰਤਰੀ ਮੰਡਲ) ਦੀ (?:ਬੈਠਕ|ਮੀਟਿੰਗ) ਚੰਡੀਗੜ੍ਹ (?:ਵਿੱਚ|’ਚ) ਹੋਈ/.test(d))return "cabinet-review";
}
export function validPair(r){
  return r?.kind==="corroborated" && r.desk===true && !r.verification && /^paired-[a-f0-9]{20}$/.test(r.id)
   && r.sources?.length===2 && ["elections","politics"].includes(r.category) &&
   r.sources.some(s=>/^https:\/\/(?:www\.)?tribuneindia\.com\/news\/[\w/-]+\/?$/.test(s.url)) &&
   r.sources.some(s=>/^https:\/\/punjabi\.abplive\.com\/news\/[\w/-]+\.html$/.test(s.url));
}
export async function compare(pool,today) {
  const cards=[], conflicts=new Set();
  for(const key of Object.keys(rules.topics)){
    const pattern=key==="eci-review"?/\beci\b|election commission|ਚੋਣ ਕਮਿਸ਼ਨ/i:/cabinet|ਕੈਬਨਿਟ|ਮੰਤਰੀ ਮੰਡਲ/i;
    const rows=pool.filter(r=>pattern.test(r.text)&&/punjab|ਪੰਜਾਬ/i.test(r.text));
    for(const date of new Set(rows.map(r=>r.date))){
      if(!(Date.parse(today)-Date.parse(date)>=0 && Date.parse(today)-Date.parse(date)<=day))continue;
      const group=rows.filter(r=>r.date===date);
      const relevant=group.filter(r=>classify(r)===key);
      if(group.some(blocked)){
        group.forEach(r=>conflicts.add(r.url));
        continue;
      }
      const pair=[...new Map(relevant.map(r=>[r.url,r])).values()].sort((a,b)=>Number(a.en)-Number(b.en));
      if(pair.length!==2||pair[0].en||!pair[1].en||!pair.every(r=>safeAuthor(r.author))||
         pair[0].author.toLowerCase()===pair[1].author.toLowerCase()||pair[0].description===pair[1].description||
         pair.some(r=>pool.some(other=>other.url===r.url&&(other.text!==r.text||other.author!==r.author||other.date!==r.date))))continue;
      const identity=key==="eci-review"?"eci-review|"+date+"|Punjab":"cabinet|"+date+"|Punjab Cabinet";
      const hash=await crypto.subtle.digest("SHA-256",new TextEncoder().encode(identity));
      const id="paired-"+Array.from(new Uint8Array(hash).slice(0,10),b=>b.toString(16).padStart(2,"0")).join("");
      const [category,title,summary]=rules.topics[key];
      const sources=pair.map(r=>({name:r.en?"The Tribune Punjab":"ABP Sanjha",url:r.url}));
      const row={id,kind:"corroborated",category,date,title,summary,sources,desk:true};
      if(validPair(row))cards.push(row);
    }
  }
  return {cards,conflicts};
}
