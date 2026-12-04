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
