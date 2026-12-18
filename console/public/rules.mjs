import {imageErrors} from './photos.mjs';
// Shared display and server checks. The publishing desk independently verifies evidence.
export const checklist=['Event and location','Dates and sequence','Identities and spelling','Figures and units',
  'Attribution and independence','Rights and permissions','Denials and later corrections','Primary evidence sought'];
export const words=s=>s.trim().split(/\s+/u).filter(Boolean).length;
export const size=s=>Array.from(s).length;
// Compare against short hashes supplied by the private desk. Only the editor's own
// words are displayed. A match is a prompt to review, never an editorial decision.
export async function copiedRun(c) {
  if(!c.runs?.length)return '';
  const hashes=new Set(c.runs),encoder=new TextEncoder();
  for(const text of [...c.title,...c.summary]){
    const tokens=text.normalize('NFKC').trim().split(/\s+/u).slice(0,80);
    for(let i=0;i<=tokens.length-10;i++){
      const run=tokens.slice(i,i+10).join(' ');
      const digest=await crypto.subtle.digest('SHA-256',encoder.encode(run.toLowerCase()));
      const key=Array.from(new Uint8Array(digest,0,8),n=>n.toString(16).padStart(2,'0')).join('');
      if(hashes.has(key))return run;
    }
  }
  return '';
}
const sensitive=/\b(?:alleg\w*|accus\w*|arrest\w*|f\.?\s*i\.?\s*r|court\w*|violence|violent|shooting|communal|religio\w*|death\w*|died|killed|dead|murder\w*|minors?|child\w*|private person|results?|wins?|won|exit[- ]?polls?|how to vote|voting instructions|polling booth|counting)\b/i;
const denied=/\b(?:deni(?:ed|es|al)|retract\w*|withdrawn|correction|false|disputed|clarification)\b|ਖੰਡਨ|ਸੋਧ|ਝੂਠ/i;
export function figures(s) {
  return (s.replace(/[੦-੯]/g,c=>String(c.charCodeAt(0)-0xa66)).replace(/(\d),(?=\d)/g,'$1')
    .match(/[+-]?\d+(?:\.\d+)?/g)||[]).sort().join('|');
}
export function assess(c) {
  const errors=imageErrors(c.image), tips=[...(c.tips||[])];
  const correcting=['pull','correct'].includes(c.context?.action);
  const text=[...c.title,...c.summary].join(' ').normalize('NFKC');
  if(correcting){
    const [en,pa]=c.correction;
    if(!/[a-z]/i.test(en)||!/[਀-੿]/.test(pa)||figures(en)!==figures(pa)||/[<>]|https?:\/\//i.test(en+pa)||
       c.correction.some(t=>size(t)>360||words(t)>80))errors.push('Explain the change in both languages with matching figures.');
  }
  if(c.context && !c.sources.length){
    try{
      const u=new URL(c.supporting);
      if(u.protocol!=='https:'||u.username||u.password||u.port||!u.pathname.slice(1)||u.href!==c.supporting||
         u.hostname===new URL(c.primary).hostname)throw Error();
    }catch{errors.push('Add an independent supporting record from a second domain.')}
  }
  const primary=c.primary||'';
  let authority=false;
  if(primary){
    try {
      const u=new URL(primary);
      if(u.protocol!=='https:' || u.username || u.password || u.port || !u.pathname.slice(1) ||
         /(?:^|\.)(?:tribuneindia\.com|abplive\.com)$/.test(u.hostname) ||
         /[\s<>"\\]/.test(primary) || primary.length>550 || u.href!==primary)throw Error();
      authority=['eci.gov.in','www.eci.gov.in','elections.punjab.gov.in'].includes(u.hostname);
    } catch {errors.push('Use the full HTTPS link to an original record.')}
  }
  const cue=text.match(sensitive)?.[0];
  const tier=c.context||c.tier==='C'||cue||c.privatePerson?'C':'B';
  if(cue) tips.push('Sensitive wording · '+cue);
  if(tier==='C' && !primary)errors.push('Add the primary record for this sensitive story.');
  if(denied.test(text))errors.push('Check the dispute or later correction with the desk.');
  if(/\b(?:wins?|won|declared (?:winner|elected))\b|ਜਿੱਤਿਆ|ਜੇਤੂ/i.test(text) &&
     /\bcounting\b|ਵੋਟਾਂ ਦੀ ਗਿਣਤੀ/i.test(text))errors.push('Do not declare a winner during counting.');
  if(!primary){
    if(/\bconfirmed\b|ਪੁਸ਼ਟੀ|ਤਸਦੀਕ/i.test(text))errors.push('Use “reported by” with attribution or add the primary record for confirmation.');
    if(!/\breported by (?:The Tribune|PTI) and ABP Sanjha\b/i.test(text) ||
       !/(?:ਟ੍ਰਿਬਿਊਨ|ਪੀਟੀਆਈ) ਅਤੇ ਏਬੀਪੀ ਸਾਂਝਾ/.test(text))errors.push('Credit both reporting outlets in both editions.');
    if(/\b(?:list|names)\b|ਸੂਚੀ/i.test(text) && /\bparty\b|ਪਾਰਟੀ/i.test(text) && !/announced by the party/i.test(text))
      errors.push('Describe the list as “announced by the party”.');
  }
  if(!authority && /\b(?:nominated|contesting|candidates?)\b|ਨਾਮਜ਼ਦ|ਨਾਮਜ਼ਦ|ਉਮੀਦਵਾਰ|ਚੋਣ ਲੜ/i.test(text))
    errors.push('Use announcement wording or attach the election authority record.');
  for(const [field,limit] of [['title',130],['summary',360]]){
    const [en,pa]=c[field];
    if(!/[a-z]/i.test(en)||!/[਀-੿]/.test(pa))errors.push('Complete the '+field+' in both languages.');
    if([en,pa].some(s=>size(s)>limit||words(s)>80)) errors.push('Shorten the '+field+' to fit the limits.');
    if(figures(en)!==figures(pa))errors.push('Check differing figures in the '+field+' across languages.');
  }
  if(/[<>\u0000-\u001f]|https?:\/\//i.test(text))errors.push('Use plain text and put source links in the evidence section.');
  return {tier,errors,tips};
}
export function complete(card,answer) {
  const {tier,errors}=assess(card);
  return !errors.length && Array.isArray(answer.checks) && answer.checks.length===checklist.length &&
    answer.checks.every(x=>x===true) && (tier==='B'||(answer.read===true && answer.confirm==='PUBLISH'));
}
