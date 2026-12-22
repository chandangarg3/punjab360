(() => {
  const search = document.querySelector('.platform-search');
  if (!search) return;
  const input = search.querySelector('input');
  const panel = search.querySelector('#platform-panel');
  const list = panel.querySelector('ul');
  const status = panel.querySelector('[role=status]');
  const more = panel.querySelector('button');
  const lang = document.documentElement.lang;
  const label = (en,pa) => lang === 'pa' ? pa : en;
  const normalize = value => value.normalize('NFC').toLowerCase().trim();
  let records, loading, matches = [], shown = 0;

  function appendMatches() {
    const next = matches.slice(shown, shown + 10);
    for (const item of next) {
      const li = document.createElement('li');
      const a = document.createElement('a');
      a.textContent = item.name;
      a.href = search.dataset.prefix + item.path;
      li.append(a);
      list.append(li);
    }
    shown += next.length;
    more.hidden = shown >= matches.length;
  }

  function render() {
    const query = normalize(input.value);
    list.replaceChildren();
    more.hidden = true;
    panel.hidden = !query;
    if (!query) return;
    if (!records) {
      status.textContent = label('Searching…','ਖੋਜ ਜਾਰੀ ਹੈ…');
      if (!loading) {
        loading = true;
        const script = document.createElement('script');
        script.src = search.dataset.index;
        script.onload = () => {
          records = Object.entries(window.platformIndex).filter(([,r]) => r[lang]).map(([path,r]) => ({
            path, name:r[lang], title:normalize(r[lang]),
            text:normalize([r.en,r.pa,r.keywords,path.replace(/[-.]/g,' ')].filter(Boolean).join(' '))
          }));
          if (search.contains(document.activeElement)) render();
        };
        script.onerror = () => {
          loading = false;
          status.textContent = label('Search could not load. Type again to retry.','ਖੋਜ ਲੋਡ ਨਹੀਂ ਹੋ ਸਕੀ। ਮੁੜ ਕੋਸ਼ਿਸ਼ ਲਈ ਦੁਬਾਰਾ ਲਿਖੋ।');
        };
        document.head.append(script);
      }
      return;
    }
    const terms = query.split(/\s+/);
    const score = r => r.title === query ? 0 : r.title.startsWith(query) ? 1 : r.title.includes(query) ? 2 : 3;
    matches = records.filter(r=>terms.every(term=>r.text.includes(term))).sort((a,b)=>score(a)-score(b)||a.name.localeCompare(b.name, lang));
    status.textContent = matches.length ? label('Results','ਨਤੀਜੇ')+' · '+matches.length : label('No results found.','ਕੋਈ ਨਤੀਜਾ ਨਹੀਂ ਮਿਲਿਆ।');
    shown = 0;
    appendMatches();
  }
  more.onclick = () => {
    const firstNew = shown;
    appendMatches();
    list.children[firstNew]?.firstChild.focus();
  };
  input.addEventListener('input', render);
  input.addEventListener('focus', render);
  search.addEventListener('focusout', event => {
    if (!search.contains(event.relatedTarget)) panel.hidden = true;
  });
  search.addEventListener('keydown', event => {
    if (event.key === 'Escape') {
      input.focus(); panel.hidden = true; event.preventDefault(); return;
    }
    if (event.target === input && (event.key === 'ArrowDown' || event.key === 'Enter')) {
      if (panel.hidden) render();
      const first = list.querySelector('a');
      if (first) {
        event.preventDefault();
        if (event.key === 'Enter') first.click(); else first.focus();
      }
    }
  });
})();

// Shared, local party names for both the static archive and changing atlas/news panels.
(() => {
  const aliases={"Aam Aadmi Parivartan Party": "party-aam-aadmi-parivartan-party.html", "AAP": "party-aap.html", "Aam Lok Party United": "party-aam-lok-party-united.html", "Aapna Punjab Party": "party-aapna-punjab-party.html", "Aas Punjab Party": "party-aas-punjab-party.html", "ASPKR": "party-aspkr.html", "ADS": "party-ads.html", "Akhil Bharatiya Rajarya Sabha": "party-akhil-bharatiya-rajarya-sabha.html", "Akhil Bharatiya Socialist Party": "party-akhil-bharatiya-socialist-party.html", "Apna Sangharsh Kisani Ekta Party": "party-apna-sangharsh-kisani-ekta-party.html", "Apni Ekta Party": "party-apni-ekta-party.html", "Apni Janta Party": "party-apni-janta-party.html", "ARWP": "party-arwp.html", "Bahujan Mukti Party": "party-bahujan-mukti-party.html", "BSP": "party-bsp.html", "Bahujan Samaj Party  (Ambedkar)": "party-bahujan-samaj-party-ambedkar.html", "BDPTY": "party-bdpty.html", "Bharatiya Jan Jagriti Party": "party-bharatiya-jan-jagriti-party.html", "BJP": "party-bjp.html", "Bharatrashtra Democratic Party": "party-bharatrashtra-democratic-party.html", "BMUP": "party-bmup.html", "BSA": "party-bsa.html", "CPI": "party-cpi.html", "CPM": "party-cpm.html", "Communist Party of India (Marxist-Leninist) Red Star": "party-communist-party-of-india-marxist-leninist-red-star.html", "CPI(ML)(L)": "party-cpi-ml-l.html", "Democratic Bharatiya Samaj Party": "party-democratic-bharatiya-samaj-party.html", "DEMSWP": "party-demswp.html", "HSS": "party-hss.html", "India Praja Bandhu Party": "party-india-praja-bandhu-party.html", "INC": "party-inc.html", "Insaniyat Lok Vikas Party": "party-insaniyat-lok-vikas-party.html", "Jai Jawan Jai Kisan Party": "party-jai-jawan-jai-kisan-party.html", "Jan Asra Party": "party-jan-asra-party.html", "JD(U)": "party-jd-u.html", "Janta Brigade Party": "party-janta-brigade-party.html", "Krishak Bharti Party": "party-krishak-bharti-party.html", "LBP": "party-lbp.html", "LJNSP": "party-ljnsp.html", "LJP": "party-ljp.html", "LIP": "party-lip.html", "Marxist Leninist Party of India (Red Flag)": "party-marxist-leninist-party-of-india-red-flag.html", "National Apni Party": "party-national-apni-party.html", "NCP": "party-ncp.html", "Nationalist Justice Party": "party-nationalist-justice-party.html", "Peoples Party of India (Democratic)": "party-peoples-party-of-india-democratic.html", "PPOP": "party-ppop.html", "PLP": "party-plp.html", "Punjab Kisan Dal": "party-punjab-kisan-dal.html", "Punjab Labour Party": "party-punjab-labour-party.html", "PLC": "party-plc.html", "Punjab National Party": "party-punjab-national-party.html", "PnPP": "party-pnpp.html", "Rashtrawadi Party of India": "party-rashtrawadi-party-of-india.html", "Rashtriya Janhit Sangharsh Party": "party-rashtriya-janhit-sangharsh-party.html", "Republican Party of India (A)": "party-republican-party-of-india-a.html", "Republican Party of India Ektavadi": "party-republican-party-of-india-ektavadi.html", "Right to Recall Party": "party-right-to-recall-party.html", "RSP": "party-rsp.html", "Sada Haq Party": "party-sada-haq-party.html", "Samaj Adhikar Kalyan Party": "party-samaj-adhikar-kalyan-party.html", "Samaj Bhalai Morcha": "party-samaj-bhalai-morcha.html", "Samajik Sangharsh Party": "party-samajik-sangharsh-party.html", "SP": "party-sp.html", "Sanjhi Virasat Party": "party-sanjhi-virasat-party.html", "Sanyukt Sangharsh Party": "party-sanyukt-sangharsh-party.html", "Sarav Sanjhi Party": "party-sarav-sanjhi-party.html", "SAD": "party-sad.html", "Shiromani Akali Dal (Amritsar)(Simranjit Singh Mann)": "party-shiromani-akali-dal-amritsar-simranjit-singh-mann.html", "SAD(S)": "party-sad-s.html", "SHS": "party-shs.html", "SKD": "party-skd.html", "Vishal Party of India": "party-vishal-party-of-india.html", "IND": "party-ind.html", "AAAP": "party-aap.html", "SAD(M)": "party-shiromani-akali-dal-amritsar-simranjit-singh-mann.html", "SAD(Amritsar)": "party-shiromani-akali-dal-amritsar-simranjit-singh-mann.html", "RPI(A)": "party-republican-party-of-india-a.html", "APPA": "party-aapna-punjab-party.html", "BSP(A)": "party-bahujan-samaj-party-ambedkar.html", "Aam Aadmi Party": "party-aap.html", "ਆਮ ਆਦਮੀ ਪਾਰਟੀ": "party-aap.html", "Bharatiya Janata Party": "party-bjp.html", "ਭਾਰਤੀ ਜਨਤਾ ਪਾਰਟੀ": "party-bjp.html", "Indian National Congress": "party-inc.html", "ਭਾਰਤੀ ਰਾਸ਼ਟਰੀ ਕਾਂਗਰਸ": "party-inc.html", "Shiromani Akali Dal": "party-sad.html", "ਸ਼੍ਰੋਮਣੀ ਅਕਾਲੀ ਦਲ": "party-sad.html", "Bahujan Samaj Party": "party-bsp.html", "ਬਹੁਜਨ ਸਮਾਜ ਪਾਰਟੀ": "party-bsp.html", "Communist Party of India": "party-cpi.html", "ਭਾਰਤੀ ਕਮਿਊਨਿਸਟ ਪਾਰਟੀ": "party-cpi.html", "Communist Party of India (Marxist)": "party-cpm.html", "ਭਾਰਤੀ ਕਮਿਊਨਿਸਟ ਪਾਰਟੀ (ਮਾਰਕਸਵਾਦੀ)": "party-cpm.html", "Samajwadi Party": "party-sp.html", "ਸਮਾਜਵਾਦੀ ਪਾਰਟੀ": "party-sp.html", "Punjab Lok Congress": "party-plc.html", "ਪੰਜਾਬ ਲੋਕ ਕਾਂਗਰਸ": "party-plc.html", "Lok Insaaf Party": "party-lip.html", "ਲੋਕ ਇਨਸਾਫ਼ ਪਾਰਟੀ": "party-lip.html", "Shiromani Akali Dal (Sanyukt)": "party-sad-s.html", "ਸ਼੍ਰੋਮਣੀ ਅਕਾਲੀ ਦਲ (ਸੰਯੁਕਤ)": "party-sad-s.html", "Aazad Samaj Party (Kanshi Ram)": "party-aspkr.html", "ਆਜ਼ਾਦ ਸਮਾਜ ਪਾਰਟੀ (ਕਾਂਸ਼ੀ ਰਾਮ)": "party-aspkr.html", "Nationalist Congress Party": "party-ncp.html", "ਨੈਸ਼ਨਲਿਸਟ ਕਾਂਗਰਸ ਪਾਰਟੀ": "party-ncp.html", "People’s Party of Punjab": "party-ppop.html", "ਪੀਪਲਜ਼ ਪਾਰਟੀ ਆਫ਼ ਪੰਜਾਬ": "party-ppop.html", "Punjab People’s Party": "party-pnpp.html", "ਪੰਜਾਬ ਪੀਪਲਜ਼ ਪਾਰਟੀ": "party-pnpp.html", "Janata Dal (United)": "party-jd-u.html", "ਜਨਤਾ ਦਲ (ਯੂਨਾਈਟਿਡ)": "party-jd-u.html", "Communist Party of India (Marxist–Leninist) Liberation": "party-cpi-ml-l.html", "ਭਾਰਤੀ ਕਮਿਊਨਿਸਟ ਪਾਰਟੀ (ਮਾਰਕਸਵਾਦੀ–ਲੈਨਿਨਵਾਦੀ) ਲਿਬਰੇਸ਼ਨ": "party-cpi-ml-l.html", "Shiromani Akali Dal (Amritsar) (Simranjit Singh Mann)": "party-shiromani-akali-dal-amritsar-simranjit-singh-mann.html", "ਸ਼੍ਰੋਮਣੀ ਅਕਾਲੀ ਦਲ (ਅੰਮ੍ਰਿਤਸਰ) (ਸਿਮਰਨਜੀਤ ਸਿੰਘ ਮਾਨ)": "party-shiromani-akali-dal-amritsar-simranjit-singh-mann.html", "Congress": "party-inc.html", "ਕਾਂਗਰਸ": "party-inc.html", "ਭਾਜਪਾ": "party-bjp.html", "ਬਸਪਾ": "party-bsp.html"};
  const root=document.querySelector("main");
  if(!root||!document.createTreeWalker||root.dataset?.page?.startsWith("party-"))return;
  const filter=root.querySelector("#party-filter");
  if(filter){
    const tidy=s=>s.normalize("NFC").toLowerCase().replace(/[.\s()–-]+/gu,"");
    const list=Array.from(root.querySelectorAll("#party-list>a"),a=>({
      a, names:[a.querySelector("strong").textContent,...Object.keys(aliases).filter(x=>aliases[x]===a.getAttribute("href"))].map(tidy)
    }));
    const empty=filter.parentElement.querySelector("[role=status]");
    const update=()=>{
      const q=tidy(filter.value);
      for(const {a,names} of list)a.hidden=!names.some(s=>s.includes(q));
      empty.hidden=list.some(({a})=>!a.hidden);
    };
    filter.parentElement.hidden=false;
    filter.addEventListener("input",update);
    window.addEventListener("pageshow",update);
    update();
    return;
  }
  const base=document.querySelector(".platform-search")?.dataset.prefix||"";
  const escapeRE=s=>s.replace(/[.*+?^$\x7B\x7D()|[\]\\]/g,"\\$&");
  const patterns=Object.keys(aliases).sort((a,b)=>b.length-a.length).map(escapeRE);
  if(!patterns.length)return;
  const match=new RegExp("(?<![\\p{L}\\p{N}\\p{M}])("+patterns.join("|")+")(?![\\p{L}\\p{N}\\p{M}])","gu");
  function link(node) {
    if(!node.parentElement||node.parentElement.closest("a,button,option,select,textarea,label,script,style,pre,code,svg,figcaption,time,summary,h1,[contenteditable]"))return;
    const text=node.nodeValue;
    if(!text?.trim())return;
    let start=0;
    const result=document.createDocumentFragment();
    for(const m of text.matchAll(match)){
      if(m[1]==="Congress" && /Lok $|Nationalist $|Trinamool $/.test(text.slice(0,m.index)))continue;
      const anchor=document.createElement("a");
      anchor.href=base+aliases[m[1]];
      anchor.textContent=m[1];
      anchor.className="party-link";
      result.append(text.slice(start,m.index),anchor);
      start=m.index+m[1].length;
    }
    if(start){result.append(text.slice(start));node.replaceWith(result);}
  }
  function annotate(el){
    if(el.nodeType===3)return link(el);
    if(el.nodeType!==1||el.closest("a,svg,button,select,script,style,#platform-panel"))return;
    const walker=document.createTreeWalker(el,NodeFilter.SHOW_TEXT);
    const nodes=[];
    while(walker.nextNode())nodes.push(walker.currentNode);
    nodes.forEach(link);
  }
  annotate(root);
  if(window.MutationObserver) {
    const observe=new MutationObserver(changes=>{
      observe.disconnect();
      for(const change of changes)for(const el of change.addedNodes)annotate(el);
      listen();
    });
    const listen=()=>observe.observe(root,{subtree:true,childList:true});
    if(root.querySelector(".news-bulletin,#atlas-map,#compare-results,[data-atlas]")||["atlas","candidates"].includes(root.dataset.page))listen();
  }
})();
