(() => {
  const hero = document.querySelector('.today-mast');
  if (hero) {
    const followsPointer = matchMedia('(hover: hover) and (pointer: fine) and (prefers-reduced-motion: no-preference)');
    function centreMap() {
      hero.style.removeProperty('--map-x');
      hero.style.removeProperty('--map-y');
    }
    hero.addEventListener('pointermove', event => {
      if (!followsPointer.matches || event.pointerType !== 'mouse') return;
      const bounds = hero.getBoundingClientRect();
      hero.style.setProperty('--map-x', ((event.clientX - bounds.left) / bounds.width - .5) * 14 + 'px');
      hero.style.setProperty('--map-y', ((event.clientY - bounds.top) / bounds.height - .5) * 10 + 'px');
    });
    hero.addEventListener('pointerleave', centreMap);
    followsPointer.addEventListener('change', centreMap);
  }

  const pa = document.documentElement.lang === 'pa';
  const debtCard = document.querySelector('.issue-watch a[href$="state-debt.html"]');
  if (debtCard) {
    const debtNumber = debtCard.querySelector('strong');
    const modelNote = debtCard.querySelector('[data-debt-model]');
    const rateNote = debtCard.querySelector('[data-debt-rate]');
    const start = Date.parse('2026-03-31T18:30:00Z');
    const end = Date.parse('2027-03-31T18:30:00Z');
    const startDebt = 407784.13;
    const endDebt = 447754.78;
    const increase = endDebt - startDebt;
    const format = new Intl.NumberFormat('en-IN', {minimumFractionDigits:3, maximumFractionDigits:3});
    const unit = document.createElement('small');
    unit.textContent = pa ? ' ਕਰੋੜ' : ' crore';
    const value = document.createElement('span');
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
  const clock = document.querySelector('.budget-clock');
  if (!clock) return;
  const budget = 166711 * 1e7;
  const perSecond = budget / (365 * 24 * 60 * 60);
  const rupees = new Intl.NumberFormat('en-IN', {maximumFractionDigits:0});
  const timer = clock.querySelector('[role="timer"]');
  const button = clock.querySelector('button');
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
  button.hidden = false;
})();
