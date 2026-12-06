(() => {
  const mast = document.querySelector('.today-mast');
  if (mast) {
    const motion = matchMedia('(prefers-reduced-motion: no-preference)');
    const pointer = matchMedia('(hover: hover) and (pointer: fine)');
    function centre() {
      mast.style.removeProperty('--map-x');
      mast.style.removeProperty('--map-y');
    }
    mast.addEventListener('pointermove', event => {
      if (!motion.matches || !pointer.matches || event.pointerType !== 'mouse') return;
      const box = mast.getBoundingClientRect();
      mast.style.setProperty('--map-x', ((event.clientX - box.left) / box.width - .5) * 14 + 'px');
      mast.style.setProperty('--map-y', ((event.clientY - box.top) / box.height - .5) * 10 + 'px');
    });
    mast.addEventListener('pointerleave', centre);
    motion.addEventListener('change', centre);
  }

  const pa = document.documentElement.lang === 'pa';
  const debtCard = document.querySelector('.issue-watch a[href$="state-debt.html"]');
  if (debtCard) {
    const debtNumber = debtCard.querySelector('strong');
    const debtNote = debtCard.querySelector('em');
    const start = Date.parse('2026-03-31T18:30:00Z');
    const end = Date.parse('2027-03-31T18:30:00Z');
    const startDebt = 407784.13;
    const endDebt = 447754.78;
    const increase = endDebt - startDebt;
    const minutesPerCrore = Math.round((end - start) / (increase * 60_000));
    const format = new Intl.NumberFormat('en-IN', {minimumFractionDigits:3, maximumFractionDigits:3});
    const unit = document.createElement('small');
    unit.textContent = pa ? ' ਕਰੋੜ' : ' crore';
    const value = document.createElement('span');
    const modelNote = document.createElement('em');
    modelNote.textContent = pa ? 'ਸਾਲਾਨਾ ਅਨੁਮਾਨਾਂ ਵਿਚਕਾਰ ਮਾਡਲ · ਅਸਲ ਸਮੇਂ ਦਾ ਕਰਜ਼ਾ ਨਹੀਂ' : 'Modelled between annual estimates · not live debt';
    debtNote.before(modelNote);
    if (document.querySelector('main[data-page="numbers"]')) {
      debtNote.textContent = pa ? '31 ਮਾਰਚ 2027 ਦਾ ਬਜਟ ਅਨੁਮਾਨ · ₹4,47,754.78 ਕਰੋੜ'
        : '31 March 2027 budget projection · ₹4,47,754.78 crore';
    }
    const rateNote = document.createElement('em');
    rateNote.textContent = pa ? `ਲਗਭਗ ਹਰ ${minutesPerCrore} ਮਿੰਟ ਵਿੱਚ ₹1 ਕਰੋੜ ਦਾ ਵਾਧਾ` : `About ₹1 crore more every ${minutesPerCrore} minutes`;
    debtNote.after(rateNote);
    const renderDebt = () => {
      const now = Date.now();
      if (now < start || now >= end) {
        value.textContent = '₹' + format.format(endDebt);
        modelNote.hidden = true;
        rateNote.hidden = true;
        return;
      }
      const fraction = (now - start) / (end - start);
      value.textContent = '₹' + format.format(startDebt + increase * fraction);
      modelNote.hidden = false;
      rateNote.hidden = false;
    };
    debtNumber.replaceChildren(value, unit);
    renderDebt();
    setInterval(renderDebt, 1000);
  }
  if (!mast) return;
  const budget = 166711 * 1e7;
  const perSecond = budget / (365 * 24 * 60 * 60);
  const rupees = new Intl.NumberFormat('en-IN', {maximumFractionDigits:0});
  const clock = document.createElement('details');
  clock.className = 'budget-clock';
  const summary = document.createElement('summary');
  const rate = '₹' + rupees.format(perSecond);
  summary.textContent = pa ? 'ਬਜਟ ਘੜੀ · ਔਸਤਨ ' + rate + ' ਪ੍ਰਤੀ ਸਕਿੰਟ' : 'Budget clock · ' + rate + ' per second on average';
  const explanation = document.createElement('p');
  explanation.textContent = pa ? 'ਜੇ 2026–27 ਦਾ ₹1,66,711 ਕਰੋੜ ਦਾ ਅਨੁਮਾਨਿਤ ਖ਼ਰਚ (ਕਰਜ਼ੇ ਦੀ ਅਦਾਇਗੀ ਤੋਂ ਬਿਨਾਂ) 365 ਦਿਨਾਂ ਵਿੱਚ ਬਰਾਬਰ ਵੰਡਿਆ ਜਾਵੇ ਤਾਂ ਤੁਹਾਡੇ ਚੁਣੇ ਸਮੇਂ ਦਾ ਹਿੱਸਾ ਕਿੰਨਾ ਹੋਵੇਗਾ? ' : 'If Punjab’s estimated 2026–27 spending of ₹1,66,711 crore, excluding debt repayment, were spread evenly over 365 days, how much would fall within your timer? ';
  const source = document.createElement('a');
  source.href = 'https://prsindia.org/budgets/states/punjab-budget-analysis-2026-27';
  source.textContent = pa ? 'ਬਜਟ ਦਾ ਸਰੋਤ · PRS' : 'Budget source · PRS';
  explanation.append(source);
  const timer = document.createElement('strong');
  timer.setAttribute('role','timer');
  const button = document.createElement('button');
  const startLabel = pa ? 'ਘੜੀ ਚਲਾਓ' : 'Start clock';
  button.textContent = startLabel;
  let elapsed = 0, started = 0, interval;
  function draw() {
    const seconds = Math.floor((elapsed + (started ? performance.now() - started : 0)) / 1000);
    timer.textContent = seconds + (pa ? ' ਸਕਿੰਟ · ₹' : ' s · ₹') + rupees.format(seconds * perSecond);
  }
  function pause() {
    if (!started) return;
    elapsed += performance.now() - started;
    started = 0;
    clearInterval(interval);
    button.textContent = pa ? 'ਮੁੜ ਚਲਾਓ' : 'Resume clock';
    draw();
  }
  button.addEventListener('click', () => {
    if (started) return pause();
    started = performance.now();
    button.textContent = pa ? 'ਰੋਕੋ' : 'Pause clock';
    interval = setInterval(draw,250);
  });
  clock.addEventListener('toggle', () => { if (!clock.open) pause(); });
  document.addEventListener('visibilitychange', () => { if (document.hidden) pause(); });
  draw();
  clock.append(summary,explanation,timer,button);
  document.querySelector('.issue-watch').after(clock);
})();
