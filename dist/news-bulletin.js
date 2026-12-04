(() => {
  const panel = document.querySelector("[data-news-feed]");
  if (!panel) return;
  const pa = document.documentElement.lang === "pa";
  const label = (english, punjabi) => pa ? punjabi : english;
  const lang = pa ? 1 : 0;
  const status = panel.querySelector(".news-status");
  const list = panel.querySelector(".news-list");
  const limit = Number(panel.dataset.limit);
  let feed;
  let busy = false;
  let failed = false;
  let previousRender;
  const timestamp = new Intl.DateTimeFormat(pa ? "pa-IN" : "en-IN", {
    dateStyle: "medium", timeStyle: "short", timeZone: "Asia/Kolkata"
  });
  const storyDate = new Intl.DateTimeFormat(pa ? "pa-IN" : "en-IN", {
    dateStyle: "long", timeZone: "UTC"
  });
  function element(tag, value, className) {
    const node = document.createElement(tag);
    node.textContent = value;
    if (className) node.className = className;
    return node;
  }
  function render() {
    const messages = [];
    if (navigator.onLine === false) messages.push(label("Offline", "ਇੰਟਰਨੈੱਟ ਬੰਦ ਹੈ"));
    if (failed) messages.push(label("Could not refresh the bulletin.", "ਬੁਲੇਟਿਨ ਅਪਡੇਟ ਨਹੀਂ ਹੋ ਸਕਿਆ।"));
    const checked = Date.parse(feed?.checked_at);
    if (Number.isFinite(checked)) {
      messages.push(label("Sources checked", "ਸਰੋਤਾਂ ਦੀ ਆਖ਼ਰੀ ਜਾਂਚ") + " " + timestamp.format(checked) + " IST");
      if (Date.now() - checked > 3600000) messages.push(label("Latest check is over an hour old.", "ਆਖ਼ਰੀ ਜਾਂਚ ਨੂੰ ਇੱਕ ਘੰਟੇ ਤੋਂ ਵੱਧ ਹੋ ਗਿਆ ਹੈ।"));
      const unavailable = feed.sources.filter(source => !source.ok);
      if (unavailable.length) messages.push(label("Unavailable at last check", "ਆਖ਼ਰੀ ਜਾਂਚ ਵੇਲੇ ਅਣਉਪਲਬਧ") + " · " + unavailable.map(s => s.name).join(", "));
    } else if (!failed) messages.push(label("Awaiting the first source check.", "ਸਰੋਤਾਂ ਦੀ ਪਹਿਲੀ ਜਾਂਚ ਦੀ ਉਡੀਕ ਹੈ।"));
    const items = (feed?.items || []).filter(item =>
      ["official", "approved", "research"].includes(item.kind) && item.title?.[lang] && item.summary?.[lang] &&
      item.sources?.some(source => /^https?:\/\//i.test(source.url)) && Number.isFinite(Date.parse(item.date))
    ).sort((a, b) => b.date.localeCompare(a.date));
    if (!items.length && feed) messages.push(label("No updates available for this edition.", "ਇਸ ਐਡੀਸ਼ਨ ਲਈ ਕੋਈ ਅਪਡੇਟ ਉਪਲਬਧ ਨਹੀਂ ਹੈ।"));
    const nextStatus = messages.join(" · ");
    if (status.textContent !== nextStatus) status.textContent = nextStatus;
    const visible = limit > 0 ? items.slice(0, limit) : items;
    const signature = JSON.stringify(visible);
    if (previousRender === signature) return;
    previousRender = signature;
    const fragment = document.createDocumentFragment();
    for (const item of visible) {
      const card = document.createElement("div");
      const type = item.kind === "official" ? label("Official update", "ਅਧਿਕਾਰਤ ਅਪਡੇਟ") : item.kind === "research" ? label("Research record", "ਖੋਜ ਰਿਕਾਰਡ") : label("Editorially approved", "ਸੰਪਾਦਕ ਵੱਲੋਂ ਪ੍ਰਵਾਨਿਤ");
      card.append(element("p", type + " · " + storyDate.format(Date.parse(item.date)), "news-meta"),
        element("h3", item.title[lang]), element("p", item.summary[lang]));
      const sources = element("p", label("Sources · ", "ਸਰੋਤ · "), "news-meta");
      let count = 0;
      for (const source of item.sources) {
        if (!/^https?:\/\//i.test(source.url)) continue;
        const link = element("a", source.name);
        link.href = source.url;
        if (count++) sources.append(" · ");
        sources.append(link);
      }
      card.append(sources);
      for (const seat of item.seats || []) {
        if (!Number.isInteger(seat) || seat < 1 || seat > 117) continue;
        const link = element("a", label("Constituency ", "ਹਲਕਾ ") + seat);
        const base = new URL(panel.dataset.newsFeed, document.baseURI);
        link.href = new URL((pa ? "pa/" : "en/") + "ac-" + seat + ".html", base).href;
        const line = document.createElement("p");
        line.append(link);
        card.append(line);
      }
      fragment.append(card);
    }
    list.replaceChildren(fragment);
  }
  function refresh() {
    if (busy || document.hidden) return;
    busy = true;
    const script = document.createElement("script");
    const target = new URL(panel.dataset.newsFeed, document.baseURI);
    target.searchParams.set("v", String(Date.now()));
    script.src = target.href;
    window.punjabNews = undefined;
    let finished = false;
    const timeout = window.setTimeout(() => finish(true), 20000);
    function finish(error) {
      if (finished) return;
      finished = true;
      window.clearTimeout(timeout);
      script.onload = script.onerror = null;
      failed = error;
      busy = false;
      script.remove();
      render();
    }
    script.onload = () => {
      const incoming = window.punjabNews;
      const valid = Array.isArray(incoming?.items) && Array.isArray(incoming?.sources);
      if (valid) feed = incoming;
      finish(!valid);
    };
    script.onerror = () => finish(true);
    document.head.append(script);
  }
  refresh();
  window.setInterval(refresh, 60000);
  window.addEventListener("online", refresh);
  window.addEventListener("offline", render);
  document.addEventListener("visibilitychange", refresh);
})();
