const search = document.querySelector('#search');

if (search) {
  const status = document.querySelector('#status');
  const normalize = text => text.normalize('NFC').toLowerCase();
  const index = Array.from(document.querySelectorAll('#sections article'), section => ({
    section,
    text: normalize([section.textContent, section.dataset.keywords].join(' ')),
  }));
  const directoryPath = search.dataset?.directory;
  const resultList = directoryPath && document.querySelector('#entity-results');
  const punjabi = directoryPath && document.documentElement.lang === 'pa';
  let entities;
  let loading = false;
  let loadFailed = false;

  function loadDirectory() {
    const script = document.createElement('script');
    loading = true;
    loadFailed = false;
    script.src = directoryPath;
    script.onload = () => {
      const { seats, people } = window.punjabDirectory;
      entities = [];
      function add(slug, name, detail, keywords) {
        entities.push({href: (search.dataset.prefix || '') + slug + '.html', name, detail, text: normalize(name + ' ' + detail + ' ' + keywords)});
      }
      for (const [number, names] of Object.entries(seats)) {
        add('ac-' + number, names[punjabi ? 1 : 0], (punjabi ? 'ਹਲਕਾ ' : 'Constituency ') + number,
          [names.join(' '), 'ac-' + number, 'halka constituency seat ਹਲਕਾ'].join(' '));
      }
      for (const [slug, [name, numbers, parties]] of Object.entries(people)) {
        const names = numbers.map(n => seats[n]);
        const context = names.map(pair => pair[punjabi ? 1 : 0]).join(' / ');
        const detail = parties.length ? [context, '2022', parties.join(' / ')].join(' · ') : context;
        add(slug, name, detail, names.flat().join(' ') + ' candidate politician umeedvar umidvar ਉਮੀਦਵਾਰ ਸਿਆਸਤਦਾਨ');
      }
      loading = false;
      filterPages();
    };
    script.onerror = () => {
      loading = false;
      loadFailed = true;
      filterPages();
    };
    document.head.append(script);
  }

  function filterPages() {
    const query = normalize(search.value).trim();
    const terms = query ? query.split(/\s+/u) : [];
    let matches = 0;
    const visibleLinks = new Set();

    for (const { section, text } of index) {
      section.hidden = !terms.every(term => text.includes(term));
      if (!section.hidden) {
        matches += 1;
        if (directoryPath) visibleLinks.add(section.querySelector('a')?.getAttribute('href'));
      }
    }

    const template = status.dataset.count || (matches === 1 ? '{} section found' : '{} sections found');
    status.textContent = query ? template.replace('{}', matches) : '';
    if (!directoryPath) return;
    resultList.replaceChildren();
    resultList.hidden = true;
    if (!query) return;
    if (!entities) {
      if (!loading && !loadFailed) loadDirectory();
      status.textContent += loadFailed
        ? (punjabi ? ' · ਰਿਕਾਰਡ ਖੋਜ ਉਪਲਬਧ ਨਹੀਂ।' : ' · Directory search unavailable.')
        : (punjabi ? ' · ਰਿਕਾਰਡ ਖੋਜੇ ਜਾ ਰਹੇ ਹਨ…' : ' · Searching the directory…');
      return;
    }
    const hits = entities.filter(record => !visibleLinks.has(record.href) && terms.every(term => record.text.includes(term)));
    hits.sort((a,b) => Number(normalize(b.name).startsWith(query)) - Number(normalize(a.name).startsWith(query)));
    const shown = hits.slice(0, 15);
    for (const record of shown) {
      const line = document.createElement('li');
      const link = document.createElement('a');
      link.href = record.href;
      link.textContent = record.name;
      line.append(link, ' · ' + record.detail);
      resultList.append(line);
    }
    resultList.hidden = shown.length === 0;
    status.textContent = template.replace('{}', matches + hits.length);
    if (hits.length > shown.length) {
      status.textContent += punjabi ? ' · ਦਿਖਾਏ ਗਏ ਪੰਨੇ ' + (matches + shown.length) : ' · Showing ' + (matches + shown.length);
    }
  }

  search.addEventListener('input', () => { loadFailed = false; filterPages(); });
  search.disabled = false;
  filterPages();
}
