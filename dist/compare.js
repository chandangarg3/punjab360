(() => {
  const table = document.querySelector('#contest-results');
  const panel = document.querySelector('#contest-comparison');
  if (!table || !panel) return;
  const rows = Array.from(table.tBodies[0].rows);
  const pa = document.documentElement.lang === 'pa';
  const pick = (en, pb) => pa ? pb : en;
  const selectors = Array.from(panel.querySelectorAll('select'));
  for (const [column, select] of selectors.entries()) {
    rows.forEach((row, index) => select.add(new Option(row.cells[0].textContent + ' · ' + row.cells[1].textContent, index)));
    select.selectedIndex = column;
    select.addEventListener('change', () => show(select));
  }
  function show(changed) {
    if (changed) {
      const other = selectors.find(select => select !== changed);
      if (other.value === changed.value) other.selectedIndex = Number(changed.dataset.previous);
    }
    const selected = selectors.map(select => rows[select.selectedIndex]);
    selectors.forEach((select,index) => {
      select.dataset.previous = select.value;
      const card = panel.querySelectorAll('.comparison-card')[index];
      card.replaceChildren(selected[index].cells[0].firstElementChild.cloneNode(true));
      const result = document.createElement('p');
      result.textContent = [selected[index].cells[1].textContent, selected[index].cells[2].textContent + pick(' votes',' ਵੋਟਾਂ'), selected[index].cells[3].textContent].join(' · ');
      card.append(result);
    });
    const votes = selected.map(row => Number(row.dataset.votes));
    const shares = selected.map(row => Number(row.dataset.share));
    const lead = Math.abs(votes[0] - votes[1]);
    const points = Math.abs(shares[0] - shares[1]).toFixed(2);
    panel.querySelector('output').textContent = lead ? selected[Number(votes[1] > votes[0])].cells[0].textContent +
      pick(' led by ',' ਦੀ ਲੀਡ ') + lead.toLocaleString('en-IN') + pick(' votes',' ਵੋਟਾਂ') + ' · ' +
      points + pick(' percentage points',' ਪ੍ਰਤੀਸ਼ਤ ਅੰਕ') : pick('Equal vote totals','ਵੋਟਾਂ ਬਰਾਬਰ');
  }
  show();
  panel.hidden = false;
})();
