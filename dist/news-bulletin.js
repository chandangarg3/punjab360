(() => {
  const panel = document.querySelector("[data-news-feed]");
  if (!panel) return;
  const pa = document.documentElement.lang === "pa";
  const label = (english, punjabi) => pa ? punjabi : english;
  const lang = pa ? 1 : 0;
  const status = panel.querySelector(".news-status");
  const list = panel.querySelector(".news-list");
  const limit = Number(panel.dataset.limit);
  const categories = {
    elections: ["Elections & Assembly", "ਚੋਣਾਂ ਅਤੇ ਵਿਧਾਨ ਸਭਾ"],
    services: ["Public services", "ਜਨਤਕ ਸੇਵਾਵਾਂ"],
    environment: ["Environment", "ਵਾਤਾਵਰਣ"],
    weather: ["Weather", "ਮੌਸਮ"],
    education: ["Education", "ਸਿੱਖਿਆ"],
    research: ["Research", "ਖੋਜ"],
    government: ["Government", "ਸਰਕਾਰ"],
  };
  const briefs = window.punjabNewsBriefs || [];
  let category = "all";
  let filterSignature;
  const filters = limit === 0 ? document.createElement("div") : null;
  if (filters) {
    filters.className = "news-filters";
    filters.setAttribute("role", "group");
    filters.setAttribute("aria-label", label("News topics", "ਖ਼ਬਰਾਂ ਦੇ ਵਿਸ਼ੇ"));
    list.before(filters);
  }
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
  function itemCategory(item) {
    if (categories[item.category]) return item.category;
    if (item.kind === "research") return "research";
    return item.seats?.length ? "elections" : "government";
  }

  function shortSummary(value) {
    const words = value.trim().split(/\s+/u).slice(0, 80).join(" ");
    if (words.length <= 360 && words === value.trim()) return words;
    const clipped = words.slice(0, 359);
    const breakAt = clipped.lastIndexOf(" ");
    return (words.length > 359 && breakAt > 0 ? clipped.slice(0, breakAt) : clipped) + "…";
  }

  function addImage(card, item) {
    if (item.image === "civic-repoll-chart") {
      const figure = document.createElement("figure");
      figure.className = "repoll-chart";
      const caption = element("figcaption", label("2026 municipal re-polls · 52 wards", "2026 ਨਗਰ ਚੋਣਾਂ ਦੀ ਮੁੜ ਵੋਟਿੰਗ · 52 ਵਾਰਡ"));
      const results = document.createElement("div");
      results.className = "repoll-results";
      const aap = element("span", label("AAP 44", "ਆਪ 44"));
      const others = element("span", label("Others 8", "ਬਾਕੀ 8"));
      aap.className = "repoll-aap";
      others.className = "repoll-other";
      results.append(aap, others);
      figure.append(caption, results);
      card.append(figure);
      return;
    }
    if (item.image !== "village") return;
    const figure = document.createElement("figure");
    const photo = document.createElement("img");
    photo.src = new URL("assets/punjab-village.jpg", new URL(panel.dataset.newsFeed, document.baseURI)).href;
    photo.alt = label("A farmer in a Punjab field", "ਪੰਜਾਬ ਦੇ ਖੇਤ ਵਿੱਚ ਕਿਸਾਨ");
    photo.width = 780;
    photo.height = 543;
    photo.loading = "lazy";
    const caption = element("figcaption", label("Archive photo, 2011 · ", "ਪੁਰਾਲੇਖ ਤਸਵੀਰ, 2011 · "));
    const author = element("a", "EcoSikh");
    author.href = "https://commons.wikimedia.org/wiki/File:Punjab_village_scene!_(5712375727).jpg";
    const license = element("a", "CC BY 2.0");
    license.href = "https://creativecommons.org/licenses/by/2.0/";
    caption.append(author, " · ", license, label(" · edited", " · ਸੰਪਾਦਿਤ"));
    figure.append(photo, caption);
    card.append(figure);
  }

  function updateFilters(items) {
    if (!filters) return;
    const topics = new Set(["all", ...items.map(itemCategory)]);
    if (!topics.has(category)) category = "all";
    const signature = JSON.stringify([...topics]);
    if (signature !== filterSignature) {
      filters.replaceChildren();
      for (const key of topics) {
        const topic = key === "all" ? label("All", "ਸਾਰੀਆਂ") : categories[key][lang];
        const button = element("button", topic);
        button.type = "button";
        button.dataset.category = key;
        button.addEventListener("click", () => {
          category = key;
          render();
        });
        filters.append(button);
      }
      filterSignature = signature;
    }
    for (const button of filters.children) {
      button.setAttribute("aria-pressed", String(button.dataset.category === category));
    }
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
    const seen = new Set();
    const items = [...briefs, ...(feed?.items || [])].filter(item =>
      ["official", "approved", "research"].includes(item.kind) && item.title?.[lang] && item.summary?.[lang] &&
      item.sources?.some(source => /^https?:\/\//i.test(source.url)) && Number.isFinite(Date.parse(item.date))
    ).filter(item => {
      const key = item.sources.find(source => /^https?:\/\//i.test(source.url)).url;
      if (seen.has(key)) return false;
      seen.add(key);
      return true;
    }).sort((a, b) => b.date.localeCompare(a.date));
    updateFilters(items);
    if (!items.length && feed) messages.push(label("No updates available for this edition.", "ਇਸ ਐਡੀਸ਼ਨ ਲਈ ਕੋਈ ਅਪਡੇਟ ਉਪਲਬਧ ਨਹੀਂ ਹੈ।"));
    const nextStatus = messages.join(" · ");
    if (status.textContent !== nextStatus) status.textContent = nextStatus;
    const visible = limit > 0 ? items.slice(0, limit) : items.filter(item => category === "all" || itemCategory(item) === category);
    const signature = JSON.stringify(visible);
    if (previousRender === signature) return;
    previousRender = signature;
    const fragment = document.createDocumentFragment();
    for (const item of visible) {
      const card = document.createElement("div");
      const type = item.kind === "official" ? label("Official update", "ਅਧਿਕਾਰਤ ਅਪਡੇਟ") : item.kind === "research" ? label("Research record", "ਖੋਜ ਰਿਕਾਰਡ") : label("News brief", "ਸੰਖੇਪ ਖ਼ਬਰ");
      addImage(card, item);
      card.append(element("p", categories[itemCategory(item)][lang] + " · " + storyDate.format(Date.parse(item.date)), "news-meta"),
        element("h3", item.title[lang]), element("p", shortSummary(item.summary[lang])));
      const sources = element("p", type + " · " + label("Sources · ", "ਸਰੋਤ · "), "news-meta");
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
    panel.dataset.newsReady = "";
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
  if (briefs.length) render();
  refresh();
  window.setInterval(refresh, 60000);
  window.addEventListener("online", refresh);
  window.addEventListener("offline", render);
  document.addEventListener("visibilitychange", refresh);
})();
