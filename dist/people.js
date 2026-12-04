(() => {
  const search = document.querySelector('#people-search');
  if (!search) return;
  const winners = document.querySelector('#winners-only');
  const party = document.querySelector('#party-filter');
  const seat = document.querySelector('#seat-filter');
  const more = document.querySelector('#people-more');
  const less = document.querySelector('#people-less');
  const count = document.querySelector('#people-count');
  const pa = document.documentElement.lang === 'pa';
  const rows = [...document.querySelectorAll('#people-table tbody tr')].map(row => ({
    row, text: (row.textContent + ' ' + row.dataset.keywords).normalize().toLowerCase()
  }));
  const preview = rows.filter(({row}) => row.dataset.featured === '1');
  const browse = [...preview, ...rows.filter(item => !preview.includes(item))];
  let matches = browse;
  let limit = preview.length;

  function render() {
    const visible = new Set(matches.slice(0, limit));
    rows.forEach(item => { item.row.hidden = !visible.has(item); });
    const shown = visible.size;
    count.textContent = pa
      ? matches.length + ' ਉਮੀਦਵਾਰੀਆਂ ਵਿੱਚੋਂ ' + shown + ' ਦਿਖਾਈਆਂ'
      : 'Showing ' + shown + ' of ' + matches.length + ' candidacies';
    more.hidden = shown >= matches.length;
    less.hidden = shown <= preview.length;
    more.textContent = pa ? 'ਹੋਰ ਵੇਖੋ' : 'Show more';
    less.textContent = pa ? 'ਘੱਟ ਵੇਖੋ' : 'Show fewer';
  }

  function filter() {
    const terms = search.value.normalize().trim().toLowerCase().split(/\s+/).filter(Boolean);
    const active = terms.length || winners.checked || party.value || seat.value;
    matches = browse.filter(({row,text}) =>
      (!winners.checked || row.dataset.rank === '1') &&
      (!party.value || party.value === row.dataset.party) &&
      (!seat.value || seat.value === row.dataset.seat) &&
      terms.every(term => text.includes(term)));
    limit = active ? 24 : preview.length;
    render();
  }
  search.addEventListener('input', filter);
  winners.addEventListener('change', filter);
  party.addEventListener('change', filter);
  seat.addEventListener('change', filter);
  more.addEventListener('click', () => { limit += 24; render(); });
  less.addEventListener('click', () => { limit = preview.length; render(); });
  filter();
})();
