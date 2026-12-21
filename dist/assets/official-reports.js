// Read the same published, withdrawal-aware snapshot as the newsroom. No third-party requests.
(() => {
  const feed = window.punjabNews;
  if (!feed || !Array.isArray(feed.items)) return;
  const held = new Set(feed.withdrawn || []);
  const pa = document.documentElement.lang === 'pa';
  const t = (en, punjabi) => pa ? punjabi : en;
  const el = (tag, text, cls) => {
    const node = document.createElement(tag);
    if (text !== undefined) node.textContent = text;
    if (cls) node.className = cls;
    return node;
  };
  const records = (kind, domain) => feed.items.filter(r => r.desk === true && r.kind === 'official'
    && !held.has(r.id) && !r.verification && r.related === kind && r.sources?.length
    && r.sources.every(s => s.url.startsWith('https://' + domain + '/')))
    .sort((a,b) => b.date.localeCompare(a.date));
  function refs(row) {
    const p = el('p', undefined, 'record-refs');
    row.sources.forEach((s,i) => {
      const link = el('a', s.name);
      link.href = s.url;
      if (i) p.append(' · ');
      p.append(link);
    });
    return p;
  }
  const months = 'ਜਨਵਰੀ ਫ਼ਰਵਰੀ ਮਾਰਚ ਅਪ੍ਰੈਲ ਮਈ ਜੂਨ ਜੁਲਾਈ ਅਗਸਤ ਸਤੰਬਰ ਅਕਤੂਬਰ ਨਵੰਬਰ ਦਸੰਬਰ'.split(' ');
  function date(value, day) {
    const [year,month,d] = value.split('-').map(Number);
    if (pa) return (day ? d+' ' : '')+months[month-1]+' '+year;
    return new Intl.DateTimeFormat('en-IN',{day:day?'numeric':undefined, month:'short',
      year:'numeric', timeZone:'UTC'}).format(new Date(value));
  }
  function note(row) {
    const detail = el('details',undefined,'record-note');
    const stamp = row.observed ? t('First recorded','ਪਹਿਲੀ ਵਾਰ ਦਰਜ') : t('Dated','ਮਿਤੀ');
    detail.append(el('summary',row.title[+pa]),el('small',stamp+' · '+date(row.date,true)),
      el('p',row.summary[+pa]),refs(row));
    return detail;
  }
  const prices = document.getElementById('prices');
  function filterable(node,topic,year) {
    if (!prices) return;
    node.dataset.topic = topic;
    node.dataset.year = year;
    const select = document.querySelector('.research-controls select[data-field="year"]');
    if (select && !Array.from(select.options).some(o => o.value === year)) select.add(new Option(year,year),1);
  }
  const table = titles => {
    const grid = el('table');
    const head = grid.createTHead().insertRow();
    for (const name of titles) {
      const h = el('th', name);
      h.scope = 'col';
      head.append(h);
    }
    return grid;
  };
  if (prices) {
    const trend = records('price-trend','api.mospi.gov.in').find(r =>
      r.history?.length === 5 && r.history[4][0] === r.period && r.history.every(line =>
        /^\d{4}-(0[1-9]|1[0-2])$/.test(line[0]) && line.length === 5 && line.slice(1).every(Number.isFinite)));
    if (trend) {
      const panel = el('article',undefined,'record-panel');
      panel.id = 'prices';
      panel.dataset.series = '';
      const grid = table([t('Month','ਮਹੀਨਾ'),t('Punjab','ਪੰਜਾਬ'),t('India','ਭਾਰਤ'),t('Rural Punjab','ਪੇਂਡੂ ਪੰਜਾਬ'),t('Urban Punjab','ਸ਼ਹਿਰੀ ਪੰਜਾਬ')]);
      const rows = grid.createTBody();
      const peak = Math.max(1,...trend.history.flatMap(line => line.slice(1).map(Math.abs)));
      for (const [month,...values] of trend.history) {
        const row = rows.insertRow();
        filterable(row,'prices',month.slice(0,4));
        const h = el('th',date(month+'-01'));
        h.scope = 'row';
        row.append(h);
        for (const x of values) {
          const td = row.insertCell();
          td.append(x.toFixed(2)+'%');
          const bar = el('span',undefined,'record-bar');
          bar.style.width = Math.abs(x)/peak*100+'%';
          if (x < 0) bar.classList.add('negative');
          td.append(bar);
        }
      }
      panel.append(el('h2',t('Consumer inflation over five months','ਪੰਜ ਮਹੀਨਿਆਂ ਦੀ ਖਪਤਕਾਰ ਮਹਿੰਗਾਈ ਦਰ')),
        el('p', t('Annual change in the consumer price index, base 2024. Each bar measures the size of the change from the same month a year earlier. The latest values may be revised.',
          'ਖਪਤਕਾਰ ਮੁੱਲ ਸੂਚਕ ਅੰਕ ਵਿੱਚ ਸਾਲਾਨਾ ਬਦਲਾਅ, ਆਧਾਰ 2024। ਹਰ ਪੱਟੀ ਪਿਛਲੇ ਸਾਲ ਦੇ ਉਸੇ ਮਹੀਨੇ ਨਾਲੋਂ ਬਦਲਾਅ ਦਾ ਆਕਾਰ ਦੱਸਦੀ ਹੈ। ਤਾਜ਼ਾ ਅੰਕੜਿਆਂ ਵਿੱਚ ਸੋਧ ਹੋ ਸਕਦੀ ਹੈ।')),
        grid, refs(trend));
      for (const series of ['food','services']) {
        const latest = records(series,'api.mospi.gov.in').find(r => r.period === trend.period);
        if (!latest) continue;
        const details = note(latest);
        filterable(details,'prices',latest.period.slice(0,4));
        panel.append(details);
      }
      prices.replaceWith(panel);
    }
  }
  const debt = document.querySelector('[data-records="state-debt"]');
  if (debt || prices) {
    const auctions = records('borrowing','www.rbi.org.in').filter(r => r.amounts?.length === 2 &&
      r.amounts.every(x => Number.isFinite(x) && x >= 0) && r.sources.length >= 2);
    if (auctions.length) {
      const panel = el('article',undefined,'record-panel');
      panel.dataset.series = '';
      const grid = table([t('Auction','ਨਿਲਾਮੀ'),t('Notified','ਐਲਾਨੀ ਰਕਮ'),t('Allotted','ਅਲਾਟ ਹੋਈ'),t('Records','ਸਰੋਤ')]);
      const rows = grid.createTBody();
      for (const item of auctions) {
        const row = rows.insertRow();
        filterable(row,'finance',item.date.slice(0,4));
        row.append(el('th',date(item.date,true)));
        for (const value of item.amounts) row.insertCell().textContent = value.toLocaleString('en-IN');
        row.insertCell().append(refs(item));
      }
      panel.append(el('h2',t('Punjab securities auctions · ₹ crore','ਪੰਜਾਬ ਦੀਆਂ ਪ੍ਰਤੀਭੂਤੀਆਂ ਦੀ ਨਿਲਾਮੀ · ਕਰੋੜ ਰੁਪਏ')),
        el('p',t('RBI results show gross borrowing at each auction. Repayments also affect the outstanding debt.',
          'ਆਰਬੀਆਈ ਦੇ ਨਤੀਜੇ ਹਰ ਨਿਲਾਮੀ ਵਿੱਚ ਲਿਆ ਕੁੱਲ ਕਰਜ਼ਾ ਦੱਸਦੇ ਹਨ। ਬਕਾਇਆ ਕਰਜ਼ਾ ਮੋੜੀਆਂ ਕਿਸ਼ਤਾਂ ਨਾਲ ਵੀ ਬਦਲਦਾ ਹੈ।')), grid);
      if (debt) debt.append(panel);
      else document.getElementById('prices').after(panel);
    }
  }
  const house = document.querySelector('[data-records="legislature"]');
  if (house) {
    const recordsList = records('assembly','cms.neva.gov.in');
    if (!recordsList.length) return;
    house.append(el('h2',t('From the Assembly record','ਵਿਧਾਨ ਸਭਾ ਦੀ ਕਾਰਵਾਈ ਵਿੱਚੋਂ')));
    for (const row of recordsList) house.append(note(row));
  }
})();
