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
    politics: ["Politics", "ਸਿਆਸਤ"],
    economy: ["Economy", "ਅਰਥਚਾਰਾ"],
    elections: ["Elections", "ਚੋਣਾਂ"],
    statistics: ["Statistics", "ਅੰਕੜੇ"],
  };
  const contextLinks = {
    "price-trend": ["numbers.html#prices", "See the five-month comparison", "ਪੰਜ ਮਹੀਨਿਆਂ ਦੀ ਤੁਲਨਾ ਵੇਖੋ"],
    borrowing: ["state-debt.html", "How Punjab’s debt is measured", "ਪੰਜਾਬ ਦੇ ਕਰਜ਼ੇ ਦਾ ਹਿਸਾਬ"],
    assembly: ["assembly-members.html", "Assembly records", "ਵਿਧਾਨ ਸਭਾ ਦੇ ਰਿਕਾਰਡ"],
    prices: ["numbers.html#prices", "Compare inflation rates", "ਮਹਿੰਗਾਈ ਦਰਾਂ ਦੀ ਤੁਲਨਾ ਕਰੋ"],
    "flood-housing": ["public-services.html#flood-housing", "Compare the housing targets", "ਘਰਾਂ ਦੇ ਟੀਚਿਆਂ ਦੀ ਤੁਲਨਾ ਕਰੋ"],
    "rupnagar-screening": ["public-services.html#rupnagar-screening", "View the screening record", "ਜਾਂਚ ਦੇ ਵੇਰਵੇ ਵੇਖੋ"]
  };
  const edition = new URL((pa ? "pa/" : "en/"), new URL(panel.dataset.newsFeed, document.baseURI));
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
  let supplement;
  let nextCheck = 0;
  let busy = false;
  let failed = false;
  let previousRender;
  const timestamp = new Intl.DateTimeFormat("en-IN", {
    dateStyle: "medium", timeStyle: "short", timeZone: "Asia/Kolkata"
  });
  const storyDate = new Intl.DateTimeFormat("en-IN", {
    dateStyle: "long", timeZone: "UTC"
  });
  // Some browsers ship a minimal Punjabi locale with placeholder month names.
  const months = "ਜਨਵਰੀ ਫ਼ਰਵਰੀ ਮਾਰਚ ਅਪ੍ਰੈਲ ਮਈ ਜੂਨ ਜੁਲਾਈ ਅਗਸਤ ਸਤੰਬਰ ਅਕਤੂਬਰ ਨਵੰਬਰ ਦਸੰਬਰ".split(" ");
  const indiaTime = new Intl.DateTimeFormat("en-GB", {
    timeZone: "Asia/Kolkata", day: "numeric", month: "numeric", year: "numeric",
    hour: "2-digit", minute: "2-digit", hourCycle: "h23"
  });
  function dateLabel(value, withTime = false) {
    if (!pa) return (withTime ? timestamp : storyDate).format(value);
    const parts = Object.fromEntries(indiaTime.formatToParts(value).map(p => [p.type, p.value]));
    return [parts.day, months[Number(parts.month)-1], parts.year].join(" ") +
      (withTime ? " · " + parts.hour + ":" + parts.minute : "");
  }
  function element(tag, value, className) {
    const node = document.createElement(tag);
    node.textContent = value;
    if (className) node.className = className;
    return node;
  }
  function shortSummary(value) {
    const words = value.trim().split(/\s+/u).slice(0, 80).join(" ");
    if (words.length <= 360 && words === value.trim()) return words;
    const clipped = words.slice(0, 359);
    const breakAt = clipped.lastIndexOf(" ");
    return (words.length > 359 && breakAt > 0 ? clipped.slice(0, breakAt) : clipped) + "…";
  }

  function priceChart(item) {
    if (!/^\d{4}-(0[1-9]|1[0-2])$/.test(item.period) ||
        ![item.rates,item.prior].every(a => Array.isArray(a) && a.length === 4 &&
          a.every(v => Number.isFinite(v) && Math.abs(v) < 100))) return;
    const [year, month] = item.period.split("-").map(Number);
    const period = delta => {
      const d = new Date(Date.UTC(year,month-1+delta,1));
      return pa ? months[d.getUTCMonth()] + " " + d.getUTCFullYear()
        : d.toLocaleDateString("en-IN",{month:"short",year:"numeric",timeZone:"UTC"});
    };
    const chart = element("figure","","cpi-shift");
    chart.append(element("figcaption",label("Annual inflation · change in percentage points",
      "ਸਾਲਾਨਾ ਮਹਿੰਗਾਈ ਦਰ · ਪ੍ਰਤੀਸ਼ਤ ਅੰਕਾਂ ਵਿੱਚ ਬਦਲਾਅ")));
    const note = element("small",period(-1) + " → " + period(0) + " · ");
    const link = element("a","MoSPI");
    link.href = "https://esankhyiki.mospi.gov.in/macroindicators?product=cpi&tab=api";
    note.append(link," · 2024 = 100");
    chart.append(note);
    const names = [label("Punjab","ਪੰਜਾਬ"),label("India","ਭਾਰਤ"),label("Rural Punjab","ਪੇਂਡੂ ਪੰਜਾਬ"),label("Urban Punjab","ਸ਼ਹਿਰੀ ਪੰਜਾਬ")];
    const deltas = item.rates.map((v,i) => Math.round(v*100)-Math.round(item.prior[i]*100));
    const max = Math.max(1,...deltas.map(Math.abs));
    deltas.forEach((v,i) => {
      const row = element("div","","cpi-row");
      const reading = element("span",names[i]);
      reading.append(element("small",item.prior[i].toFixed(2)+"% → "+item.rates[i].toFixed(2)+"%"));
      const rail = element("span","","cpi-axis");
      rail.setAttribute("aria-hidden","true");
      const bar = document.createElement("i");
      bar.style.width = 50*Math.abs(v)/max+"%";
      bar.style[v < 0 ? "right":"left"] = "50%";
      rail.append(bar);
      row.append(reading,rail,element("strong",(v>0?"+":"")+(v/100).toFixed(2)));
      chart.append(row);
    });
    return chart;
  }
  function addImage(card, item) {
    if (item.related === "prices") {
      const graphic = priceChart(item);
      if (graphic) card.append(graphic);
      return;
    }
    if (item.related === "borrowing" && item.amounts?.length === 2) {
      const [total, allotted] = item.amounts;
      if (!Number.isFinite(total) || !Number.isFinite(allotted) || total <= 0 || allotted < 0 || allotted > total) return;
      const graphic = document.createElement("figure");
      graphic.className = "auction-chart";
      graphic.append(element("figcaption", label("Punjab securities · ₹ crore · RBI", "ਪੰਜਾਬ ਦੀਆਂ ਪ੍ਰਤੀਭੂਤੀਆਂ · ₹ ਕਰੋੜ · RBI")));
      const format = new Intl.NumberFormat("en-IN", {maximumFractionDigits: 4});
      for (const [text,value] of [[label("Notified","ਐਲਾਨੀ ਰਕਮ"),total],[label("Allotted","ਅਲਾਟਮੈਂਟ"),allotted]]) {
        const row = element("div",text);
        row.append(element("strong",format.format(value)));
        const bar = document.createElement("span");
        bar.setAttribute("aria-hidden","true");
        const fill = document.createElement("i");
        fill.style.width = (100 * value / total) + "%";
        bar.append(fill);
        graphic.append(row,bar);
      }
      const share = (100 * allotted / total).toFixed(1);
      const gap = format.format(total - allotted);
      graphic.append(element("small", label(
        share + "% allotted · ₹" + gap + " crore difference",
        share + "% ਅਲਾਟਮੈਂਟ · ₹" + gap + " ਕਰੋੜ ਦਾ ਫ਼ਰਕ")));
      card.append(graphic);
      return;
    }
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
    const topics = new Set(["all", ...Object.keys(categories).filter(key => items.some(item => item.category === key))]);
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

  function sourceLine(item, prefix, className) {
    const line = element("p", prefix + " · ", className);
    let count = 0;
    for (const source of item.sources) {
      if (!/^https?:\/\//i.test(source.url)) continue;
      const link = element("a", source.name.replace(/\s*·\s*\d{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*(?:\s+20\d\d)?$/i,""));
      link.href = source.url;
      if (count++) line.append(" · ");
      line.append(link);
    }
    return line;
  }

  // Keep the static edition without JavaScript. With a feed, the front link and
  // its destination must select the same dated, public, bilingual story.
  const mast = panel.dataset.lead && document.querySelector(".mast-headline");
  const article = panel.dataset.lead && document.querySelector("#lead-story");
  const leadNode = mast || article;
  const original = leadNode ? [...leadNode.childNodes] : [];
  let lastLead;
  function showLead(items) {
    if (!leadNode) return panel.dataset.lead;
    const fallback = items.find(i => i.id === panel.dataset.lead);
    const current = items.find(i => i.desk && !i.seats?.length && !i.observed &&
      i.title[0] && i.title[1] && i.summary[0] && i.summary[1] &&
      (!fallback || i.date > fallback.date)) || fallback;
    leadNode.hidden = !current;
    const signature = JSON.stringify(current);
    if (signature === lastLead) return current?.id;
    lastLead = signature;
    if (!current) {
      leadNode.replaceChildren();
      return;
    }
    if (current === fallback) {
      leadNode.replaceChildren(...original);
    } else if (mast) {
      const arrow = element("span", "↗");
      arrow.setAttribute("aria-hidden", "true");
      mast.replaceChildren(current.title[lang] + " ", arrow);
    } else {
      const copy = element("div", "");
      const type = current.kind === "official" ? label("Official update","ਅਧਿਕਾਰਤ ਜਾਣਕਾਰੀ") : current.kind === "corroborated" ?
        label("News brief", "ਸੰਖੇਪ ਖ਼ਬਰ") : label("Newsroom","ਖ਼ਬਰਘਰ");
      const line = element("p", type + " · ", "news-dateline");
      const day = element("time", dateLabel(Date.parse(current.date)));
      day.dateTime = current.date;
      line.append(day);
      copy.append(line, element("h2", current.title[lang]), element("p", shortSummary(current.summary[lang])),
        sourceLine(current, label("Sources","ਸਰੋਤ"), "lead-sources"));
      article.replaceChildren(copy);
      if (["prices","borrowing"].includes(current.related)) addImage(article, current);
    }
    return current.id;
  }

  function render() {
    const messages = [];
    if (navigator.onLine === false) messages.push(label("Offline", "ਇੰਟਰਨੈੱਟ ਬੰਦ ਹੈ"));
    if (failed) messages.push(label("Could not refresh the bulletin.", "ਬੁਲੇਟਿਨ ਅਪਡੇਟ ਨਹੀਂ ਹੋ ਸਕਿਆ।"));
    const latest = Date.parse(supplement?.checked_at) > (Date.parse(feed?.checked_at) || 0) ? supplement : feed;
    const checked = Date.parse(latest?.checked_at);
    if (Number.isFinite(checked)) {
      messages.push(label("Sources checked","ਸਰੋਤਾਂ ਦੀ ਜਾਂਚ") + " · " + dateLabel(checked, true) + " IST");
      const days = Math.floor((Date.now() - checked) / 86400000);
      if (days > 0) messages.push(label(days === 1 ? "1 day ago" : days + " days ago", days + " ਦਿਨ ਪਹਿਲਾਂ"));
      else if (Date.now() - checked > 4*3600000) messages.push(label("Over four hours ago", "ਚਾਰ ਘੰਟਿਆਂ ਤੋਂ ਵੱਧ ਪਹਿਲਾਂ"));
      const unavailable = latest.sources.filter(source => !source.ok);
      if (unavailable.length) messages.push(label("Unavailable at last check", "ਆਖ਼ਰੀ ਜਾਂਚ ਵੇਲੇ ਅਣਉਪਲਬਧ") + " · " + unavailable.map(s => s.name).join(", "));
    }
    const withdrawn = new Set([...(feed?.withdrawn || []), ...(supplement?.withdrawn || [])]);
    const seen = new Set();
    const updates = [...(feed?.items || [])];
    for (const extra of supplement?.items || []) {
      const matched = extra.kind === "corroborated" && /^paired-[0-9a-f]{20}$/.test(extra.id) &&
        ["elections","politics"].includes(extra.category) && supplement.comparison_ready &&
        extra.sources?.length===2 && extra.sources.some(s=>/^https:\/\/(?:www\.)?tribuneindia\.com\/news\//.test(s.url)) &&
        extra.sources.some(s=>/^https:\/\/punjabi\.abplive\.com\/news\//.test(s.url));
      if (!extra.desk || extra.verification || (!matched && (extra.kind!=="official" || !["assembly","borrowing","prices"].includes(extra.related)))) continue;
      const index = updates.findIndex(i => i.id === extra.id);
      if (index < 0) updates.push(extra);
      else if (updates[index].kind === "official" && updates[index].phase === "agenda" && extra.phase === "close") updates[index] = extra;
    }
    const series = updates.find(r => r.desk && r.kind === "official" && r.related === "prices" && r.id === panel.dataset.lead);
    const lead = document.querySelector("#lead-story .price-comparison");
    if (lead && series && !lead.querySelector(".cpi-shift")) {
      const graphic = priceChart(series);
      if (graphic) {
        lead.querySelector("dl").after(graphic);
      }
    }
    const items = [...briefs.map(b => series && b.id === series.id ? series : b),
      ...updates.filter(i => !briefs.some(b => b.id === i.id))].filter(item =>
      !withdrawn.has(item.id) && !item.verification &&
      (["official", "approved"].includes(item.kind) || (item.kind === "corroborated" && item.desk && item.sources?.length === 2)) && Object.hasOwn(categories, item.category) && item.title?.[lang] && item.summary?.[lang] &&
      item.sources?.some(source => /^https?:\/\//i.test(source.url)) && Number.isFinite(Date.parse(item.date))
    ).filter(item => {
      const key = item.sources.find(source => /^https?:\/\//i.test(source.url)).url;
      if (seen.has(key)) return false;
      seen.add(key);
      return true;
    }).sort((a, b) => b.date.localeCompare(a.date));
    const leadId = showLead(items);
    const newest = items.find(item => !item.observed && (!limit || !item.seats?.length));
    if (newest) messages.unshift(label("Latest story", "ਤਾਜ਼ਾ ਖ਼ਬਰ") + " · " + dateLabel(Date.parse(newest.date)));
    updateFilters(items);
    if (!items.length && feed) messages.push(label("No updates available for this edition.", "ਇਸ ਐਡੀਸ਼ਨ ਲਈ ਕੋਈ ਅਪਡੇਟ ਉਪਲਬਧ ਨਹੀਂ ਹੈ।"));
    const nextStatus = messages.join(" · ");
    if (status.textContent !== nextStatus) status.textContent = nextStatus;
    // The edition already carries the lead above the list. A topic filter must
    // still find it, even if that is the only record in its category.
    const remaining = items.filter(item => !leadId || item.id !== leadId);
    const visible = limit > 0 ? remaining.filter(item => !item.seats?.length).slice(0, limit)
      : category === "all" ? remaining : items.filter(item => item.category === category);
    const signature = JSON.stringify(visible);
    if (previousRender === signature) return;
    previousRender = signature;
    const fragment = document.createDocumentFragment();
    for (const item of visible) {
      const card = document.createElement("div");
      const type = item.kind === "official" ? label("Official update", "ਅਧਿਕਾਰਤ ਅਪਡੇਟ") : item.kind === "corroborated" ?
        label("News brief", "ਸੰਖੇਪ ਖ਼ਬਰ") : label("News brief", "ਸੰਖੇਪ ਖ਼ਬਰ");
      addImage(card, item);
      const observed = item.observed ? label("First checked ","ਪਹਿਲੀ ਜਾਂਚ ") : "";
      card.append(element("p", categories[item.category][lang] + " · " + observed + dateLabel(Date.parse(item.date)), "news-meta news-dateline"),
        element("h3", item.title[lang]), element("p", shortSummary(item.summary[lang])));
      card.append(sourceLine(item, type, "news-meta news-sources"));
      if (Object.hasOwn(contextLinks, item.related)) {
        const [target, english, punjabi] = contextLinks[item.related];
        const context = element("a", label(english, punjabi) + " →", "news-context");
        context.href = new URL(target, edition).href;
        card.append(context);
      }
      for (const seat of item.seats || []) {
        if (!Number.isInteger(seat) || seat < 1 || seat > 117) continue;
        const link = element("a", label("Constituency ", "ਹਲਕਾ ") + seat);
        link.href = new URL("ac-" + seat + ".html", edition).href;
        const line = document.createElement("p");
        line.append(link);
        card.append(line);
      }
      fragment.append(card);
    }
    list.replaceChildren(fragment);
    panel.dataset.newsReady = "";
  }
  async function refreshSupplement() {
    if (!window.fetch || !document.baseURI.startsWith("https://") || Date.now() < nextCheck) return;
    nextCheck = Date.now() + 60000;
    try {
      const response = await window.fetch(new URL("newsroom-live.json", new URL(panel.dataset.newsFeed, document.baseURI)),
        {credentials:"omit", signal:AbortSignal.timeout(12000)});
      if (!response.ok) return;
      const data = await response.json();
      if (data.trigger !== "cloudflare-alarm" || !Array.isArray(data.sources) || !Array.isArray(data.items) ||
          !Number.isFinite(Date.parse(data.checked_at)) || Date.parse(data.checked_at) < Date.now()-86400000) return;
      supplement = data;
      nextCheck = Math.min(Date.now()+900000, Date.parse(data.next_check) || nextCheck);
      render();
    } catch { /* The approved static edition is always available independently. */ }
  }
  function refresh() {
    if (busy || document.hidden) return;
    refreshSupplement();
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
