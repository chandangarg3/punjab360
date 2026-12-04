(() => {
  const search = document.querySelector('#people-search');
  const winners = document.querySelector('#winners-only');
  const party = document.querySelector('#party-filter');
  const seat = document.querySelector('#seat-filter');
  const rows = [...document.querySelectorAll('#people-table tbody tr')].map(row => ({
    row, text: (row.textContent + ' ' + row.dataset.keywords).normalize().toLowerCase()
  }));
  function filter() {
    const terms = search.value.normalize().trim().toLowerCase().split(/\s+/);
    let count = 0;
    for (const {row,text} of rows) {
      row.hidden = (winners.checked && row.dataset.rank !== '1') ||
        (party.value && party.value !== row.dataset.party) ||
        (seat.value && seat.value !== row.dataset.seat) ||
        !terms.every(term => text.includes(term));
      if (!row.hidden) count++;
    }
    document.querySelector('#people-count').textContent = count + (document.documentElement.lang === 'pa' ? ' ਉਮੀਦਵਾਰੀਆਂ' : ' candidacies');
  }
  search.addEventListener('input', filter);
  winners.addEventListener('change', filter);
  party.addEventListener('change', filter);
  seat.addEventListener('change', filter);
  filter();
})();
