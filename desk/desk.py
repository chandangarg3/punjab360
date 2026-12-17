"""Publish checked public records, narrowly corroborated facts and reviewed copy."""
from datetime import date, datetime, timedelta
from email.utils import parsedate_to_datetime
from hashlib import sha256
from pathlib import Path
from urllib.parse import quote
from xml.etree import ElementTree as ET
import json
import os
import re

from auction import auction_card, reconcile
from feeds import IST, metadata
from notices import NoticeLinks, PDF
from sources import ABP, ABP_STATE, ASSEMBLY, RBI, TRIBUNE, SOURCES, collect, fetch
from sources import GV, DIALOGUE, UKVI, IRCC, MOSPI
import prices
import corroborate
import mobile_review


TOPICS = {
    "elections": r"\b(?:elections?|polls?|ballots?|nomination|voters?|bypolls?|electoral|eci|campaign|candidate)\b|ਚੋਣ|ਵੋਟ|ਉਮੀਦਵਾਰ|ਨਾਮਜ਼ਦ",
    "economy": r"\b(?:budget|revenue|trade|exports?|tax|inflation|procurement|subsidy|debt|borrowing|msp|gst|jobs?|investment|employment|remittances?|wages?|gdp|gsdp)\b|ਬਜਟ|ਕਰਜ਼|ਨਿਵੇਸ਼|ਰੁਜ਼ਗਾਰ|ਮਹਿੰਗਾਈ|ਖ਼ਰੀਦ",
    "politics": r"\b(?:assembly|minister|mla|aap|bjp|congress|akali|cabinet|legislative|vidhan sabha|punjab govt)\b|ਵਿਧਾਨ ਸਭਾ|ਮੰਤਰੀ|ਕਾਂਗਰਸ|ਅਕਾਲੀ|ਭਾਜਪਾ|ਵਿਧਾਇਕ",
    "statistics": r"\b(?:survey|census|statistics|quarterly|literacy rate|unemployment)\b|ਜਨਗਣਨਾ|ਅੰਕੜੇ|ਬੇਰੁਜ਼ਗਾਰੀ",
}
EXCLUDE = re.compile(r"\b(?:pakistan|lahore|weather|fog|sports?|cricket|cinema|bollywood|horoscope)\b|ਧੁੰਦ|ਮੌਸਮ|ਕ੍ਰਿਕਟ|ਲਾਹੌਰ", re.I)
RISK = re.compile(r"alleg|accus|arrest|charges?|court|scam|fraud|death|resign|murder|violence|religio|gurdwara|communal|bribe|corrupt|convict|defam|exit poll|disqualif|hate speech|rumou?r|investigat|rape|minor girl|suicide|ਵਿਵਾਦ|ਮੌਤ|ਇਲਜ਼ਾਮ|ਦੋਸ਼|ਅਸਤੀਫ਼|ਗ੍ਰਿਫ਼ਤਾਰ|ਭ੍ਰਿਸ਼ਟ|ਰਿਸ਼ਵਤ|ਅਦਾਲਤ|ਅਫ਼ਵਾਹ|ਹਿੰਸਾ|ਕਤਲ", re.I)
RBI_LINK = re.compile(r"https://www\.rbi\.org\.in/scripts/BS_PressReleaseDisplay\.aspx\?prid=\d+", re.I)
SHORT = "result of yield/price based auction of state government securities"
FULL = "state government securities - full auction result"
FEED = "newsroom-feed.js"


def recent(iso, today, days=7):
    return 0 <= (today - date.fromisoformat(iso)).days <= days


def review_entry(publisher, topic, day, title, url):
    identity = sha256(json.dumps([publisher, topic, day, title, url]).encode()).hexdigest()[:16]
    return dict(ref=identity, publisher=publisher, topic=topic, date=day, title=title, url=url)


READERS = {
    TRIBUNE: dict(hosts={"www.tribuneindia.com", "tribuneindia.com", "publish.tribuneindia.com"},expected="The Tribune"),
    ABP: dict(hosts={"punjabi.abplive.com"},expected="ਪੰਜਾਬ",punjabi=True,channel_home="https://punjabi.abplive.com/"),
    ABP_STATE: dict(hosts={"punjabi.abplive.com"},expected="ਪੰਜਾਬ",punjabi=True,channel_home="https://punjabi.abplive.com/"),
    GV: dict(hosts={"globalvoices.org"},expected="Global Voices"),
    DIALOGUE: dict(hosts={"dialogue.earth"},expected="Dialogue Earth"),
    UKVI: dict(hosts={"www.gov.uk"},expected="visas",atom=True),
    IRCC: dict(hosts={"www.canada.ca","canada.ca"},expected="Citizenship Canada",atom=True),
}
LOCAL = re.compile(r"\b(?:Amritsar|Ludhiana|Hoshiarpur|Jalandhar|Bathinda|Patiala|Mohali|Sangrur|Indian Punjab|Punjab,? India)\b",re.I)


def media(raw, publisher, today, pool=None):
    records = list(metadata(raw, regional=True, **READERS[publisher]))
    if publisher == ABP_STATE:
        publisher = ABP  # state and district channels have one editorial origin
    if not records:
        raise ValueError("No dated records")
    for row in records:
        title = row["title"]
        if not recent(row["date"], today, 3 if publisher in (TRIBUNE,ABP) else 7) or EXCLUDE.search(title):
            continue
        if (publisher not in (TRIBUNE, ABP) and not LOCAL.search(title)
                and not (publisher == GV and re.search(r"\bPunjab\b",title,re.I))):
            continue
        if re.search(r'[\s<>()"\x00-\x1f\\]', row["url"]) or len(row["url"]) > 550:
            continue
        if pool is not None and publisher in (TRIBUNE,ABP):
            pool.append(dict(row,publisher=publisher))
        topic = next((key for key, pattern in TOPICS.items() if re.search(pattern, title, re.I)), None)
        if topic:
            yield review_entry(publisher, topic, row["date"], title, row["url"])


def notice_card(title, day, url):
    """Describe the listing only. Do not infer an outcome from a title or PDF."""
    match = re.fullmatch(r"(Sine[- ]die|List of Business) (\d{1,2})(?:st|nd|rd|th)? ([A-Za-z]+),? (\d{4})(?: \((?:Punjabi|English)\))?", title, re.I)
    if not match:
        return
    sitting = datetime.strptime(" ".join(match.groups()[1:]), "%d %B %Y").date()
    ending = match[1].lower().startswith("sine")
    if abs((sitting - date.fromisoformat(day)).days) > 7 or (ending and str(sitting) != day):
        return
    en = f"{sitting.day} {sitting:%B %Y}"
    month = "ਜਨਵਰੀ ਫ਼ਰਵਰੀ ਮਾਰਚ ਅਪ੍ਰੈਲ ਮਈ ਜੂਨ ਜੁਲਾਈ ਅਗਸਤ ਸਤੰਬਰ ਅਕਤੂਬਰ ਨਵੰਬਰ ਦਸੰਬਰ".split()[sitting.month-1]
    pa = f"{sitting.day} {month} {sitting.year}"
    if ending:
        headings = ["Punjab Assembly posts adjournment notice", "ਪੰਜਾਬ ਵਿਧਾਨ ਸਭਾ ਨੇ ਬੈਠਕ ਮੁਲਤਵੀ ਕਰਨ ਦਾ ਨੋਟਿਸ ਜਾਰੀ ਕੀਤਾ"]
        summaries = [f"The Punjab Assembly listed a sine die notice for {en}. This means the House adjourns without fixing the next sitting date. The notice alone does not establish which proposals passed.",
                     f"ਪੰਜਾਬ ਵਿਧਾਨ ਸਭਾ ਨੇ {pa} ਲਈ ਅਣਮਿੱਥੇ ਸਮੇਂ ਵਾਸਤੇ ਬੈਠਕ ਮੁਲਤਵੀ ਕਰਨ ਦਾ ਨੋਟਿਸ ਦਰਜ ਕੀਤਾ। ਇਸ ਵਿੱਚ ਅਗਲੀ ਬੈਠਕ ਦੀ ਤਾਰੀਖ਼ ਤੈਅ ਨਹੀਂ ਹੁੰਦੀ। ਕਿਹੜੇ ਮਤੇ ਪਾਸ ਹੋਏ, ਇਸ ਲਈ ਕਾਰਵਾਈ ਦਾ ਰਿਕਾਰਡ ਵੇਖਣਾ ਪਵੇਗਾ।"]
    else:
        headings = [f"Punjab Assembly lists business for {en}", f"ਪੰਜਾਬ ਵਿਧਾਨ ਸਭਾ ਦੀ {pa} ਦੀ ਕਾਰਜ ਸੂਚੀ"]
        summaries = ["The Assembly has posted the agenda for this sitting. The agenda identifies planned business. Debate records and votes are needed to establish what the House decided.",
                     "ਵਿਧਾਨ ਸਭਾ ਨੇ ਇਸ ਬੈਠਕ ਲਈ ਤਜਵੀਜ਼ ਕੀਤੇ ਕੰਮਾਂ ਦੀ ਸੂਚੀ ਜਾਰੀ ਕੀਤੀ ਹੈ। ਸਦਨ ਦੇ ਫ਼ੈਸਲਿਆਂ ਦੀ ਪੁਸ਼ਟੀ ਲਈ ਬਹਿਸ ਅਤੇ ਵੋਟਿੰਗ ਦਾ ਰਿਕਾਰਡ ਵੇਖਣਾ ਪਵੇਗਾ।"]
    return dict(id="sitting-"+str(sitting), date=day, kind="official", category="politics", related="assembly",
                title=headings, summary=summaries, phase="close" if ending else "agenda",
                sources=[dict(name=ASSEMBLY, url=url), dict(name="NeVA", url=SOURCES[ASSEMBLY])])


def assembly(raw, today, review, get):
    listing = NoticeLinks()
    listing.feed(raw.decode("utf8"))
    if not listing.links:
        raise ValueError("No dated Assembly records")
    cards = {}
    for url, title, day in listing.links[:40]:
        if not recent(day, today) or not PDF.fullmatch(url):
            continue
        card = notice_card(title, day, url)
        if not card:
            review.append(review_entry(ASSEMBLY, "politics", day, title, url))
            continue
        existing = cards.get(card["id"])
        if existing and (existing["phase"] == "close" or card["phase"] == "agenda"):
            continue
        cards[card["id"]] = card
    closed = {}
    for card in list(cards.values())[:3]:
        url = card["sources"][0]["url"]
        try:
            pdf = get(url, 5_000_000)
            if not pdf.startswith(b"%PDF-") or b"%%EOF" not in pdf[-2048:]:
                raise ValueError("Invalid notice")
            card["evidence"] = sha256(pdf).hexdigest()
            if card["phase"] == "close":
                closed[card["date"]] = card
            yield card
        except Exception:
            review.append(review_entry(ASSEMBLY, "politics", card["date"], "Check notice PDF", url))
    for url,title,posted in listing.links[:40]:
        match = re.fullmatch(r"ਬੁਲੇ(?:ਵਿ|ਟਿ)ਨ ਨੰ[:.]?\s*(\d{1,3}) ([^\s,]+),? (\d{1,2}) ([^\s,]+),? (\d{4})", title)
        if not match or match[4] not in prices.MONTHS or not recent(posted,today):
            continue
        sitting = f"{match[5]}-{prices.MONTHS.index(match[4])+1:02d}-{int(match[3]):02d}"
        if sitting not in closed or not recent(sitting,date.fromisoformat(posted)):
            continue
        d = date.fromisoformat(sitting)
        if match[2] != "ਸੋਮਵਾਰ ਮੰਗਲਵਾਰ ਬੁੱਧਵਾਰ ਵੀਰਵਾਰ ਸ਼ੁੱਕਰਵਾਰ ਸ਼ਨਿੱਚਰਵਾਰ ਐਤਵਾਰ".split()[d.weekday()]:
            continue
        prior = closed[sitting]
        try:
            pdf = get(url,5_000_000)
            if not pdf.startswith(b"%PDF-") or b"%%EOF" not in pdf[-2048:] or sha256(pdf).hexdigest()==prior["evidence"]:
                raise ValueError("Unverified bulletin")
        except Exception:
            review.append(review_entry(ASSEMBLY,"politics",posted,"Check bulletin PDF",url))
            continue
        yield dict(id="bulletin-"+sitting,category="politics",kind="official",related="assembly",date=posted,
                   title=[f"Punjab Assembly publishes bulletin for the {d.day} {d:%B} sitting",
                          f"ਪੰਜਾਬ ਵਿਧਾਨ ਸਭਾ ਦੀ {d.day} {match[4]} ਦੀ ਬੈਠਕ ਦਾ ਬੁਲੇਟਿਨ ਜਾਰੀ"],
                   summary=[f"Bulletin No. {match[1]} is available in Punjabi. The Assembly also posted a separate adjournment notice for the same sitting, with no date fixed for the next meeting.",
                            f"ਬੁਲੇਟਿਨ ਨੰਬਰ {match[1]} ਪੰਜਾਬੀ ਵਿੱਚ ਪੜ੍ਹਿਆ ਜਾ ਸਕਦਾ ਹੈ। ਇਸੇ ਬੈਠਕ ਦੇ ਵੱਖਰੇ ਨੋਟਿਸ ਮੁਤਾਬਕ ਸਦਨ ਦੀ ਅਗਲੀ ਬੈਠਕ ਲਈ ਕੋਈ ਤਾਰੀਖ ਤੈਅ ਨਹੀਂ ਕੀਤੀ ਗਈ।"],
                   evidence=sha256(pdf).hexdigest(),sources=[dict(name=ASSEMBLY,url=url),dict(name="NeVA · Sine die",url=prior["sources"][0]["url"])])


def auctions(raw, today, review):
    if b"<!DOCTYPE" in raw.upper():
        raise ValueError("Unexpected XML declaration")
    channel = ET.fromstring(raw).find("channel")
    if channel is None or channel.findtext("title", "").strip().upper() != "PRESS RELEASES FROM RBI" or not channel.findall("item"):
        raise ValueError("Unexpected RBI feed")
    groups = {}
    for item in channel.findall("item"):
        title, url = (item.findtext(k, "").strip() for k in ("title", "link"))
        if not RBI_LINK.fullmatch(url):
            continue
        day = parsedate_to_datetime(item.findtext("pubDate")).date().isoformat()
        if not recent(day, today):
            continue
        body = item.findtext("description", "")
        if title.lower() in (SHORT, FULL) and re.search(r"\bPunjab\b", body, re.I):
            groups.setdefault(day, []).append((title.lower(), url, body))
        elif re.search(r"\bPunjab\b", title, re.I) or re.search("corrigendum|revision|correction", title, re.I) and "state government" in title.lower():
            review.append(review_entry(RBI, "economy", day, title, url))
    for day, group in groups.items():
        records = {key: (url, body) for key, url, body in group}
        try:
            if len(group) != 2 or len({r[1] for r in group}) != 2 or any(r["publisher"] == RBI and re.search("corrigendum|revision|correction", r["title"], re.I) for r in review):
                raise ValueError("Needs review")
            (a, summary), (b, full) = records[SHORT], records[FULL]
            values = reconcile(summary, full, date.fromisoformat(day))
            yield auction_card(day, values, (a, b))
        except (ValueError, KeyError):
            for title, url, _ in group:
                review.append(review_entry(RBI, "economy", day, "Check auction records", url))


def scan(raw, today, get=fetch, known=None, disputed=None, evidence=None):
    review, candidates, health, pool = [], [], [], []
    for source in (*SOURCES,MOSPI):
        try:
            payload = raw[source]
            if source == ASSEMBLY:
                candidates.extend(list(assembly(payload, today, review, get)))
            elif source == RBI:
                candidates.extend(list(auctions(payload, today, review)))
            elif source == MOSPI:
                candidates.append(prices.card(payload,today,known or {}))
            else:
                review.extend(list(media(payload, source, today, pool)))
            ok = True
        except Exception as exc:
            print("Source unavailable", source, type(exc).__name__)
            if source == MOSPI and source in raw:
                review.append(review_entry(source,"statistics",today.isoformat(),"Check CPI reconciliation or revision",prices.PORTAL))
            ok = False
        health.append(dict(name=source, ok=ok))
    general = next((r for r in candidates if r.get("related")=="prices"),None)
    if general:
        try:
            candidates.append(prices.food_card(general,get,known or {},today))
            health.append(dict(name=prices.FOOD,ok=True))
        except Exception:
            health.append(dict(name=prices.FOOD,ok=False))
            review.append(review_entry(MOSPI,"economy",today.isoformat(),"Check food price series",prices.PORTAL))
    if all(h["ok"] for h in health if h["name"] in (TRIBUNE,ABP,ABP_STATE)):
        candidates.extend(corroborate.briefs(pool,RISK))
    if disputed is not None:
        disputed.update(row["url"] for row in pool if corroborate.contested(row,RISK))
    if evidence is not None:
        evidence.extend(pool)
    return candidates, list({r["url"]:r for r in review}.values()), health


def groups(entries):
    """Find possible overlaps for a reader. Matching headlines never certify a claim."""
    aliases = {
        "assembly": r"\bassembly\b|vidhan sabha|ਵਿਧਾਨ ਸਭਾ", "budget": "budget|ਬਜਟ",
        "procurement": "procurement|ਖ਼ਰੀਦ", "elections": "election|polls|ਚੋਣ",
        "congress": "congress|ਕਾਂਗਰਸ", "farmers": "farmers|ਕਿਸਾਨ", "debt": "debt|ਕਰਜ਼",
        "ludhiana": "ludhiana|ਲੁਧਿਆਣਾ", "jalandhar": "jalandhar|ਜਲੰਧਰ",
        "amritsar": "amritsar|ਅੰਮ੍ਰਿਤਸਰ", "patiala": "patiala|ਪਟਿਆਲਾ",
        "inflation": "inflation|ਮਹਿੰਗਾਈ", "seats": r"\bseats?\b|ਸੀਟ",
        "turnout": "turnout|ਮਤਦਾਨ",
        "aap": r"\baap\b|ਆਮ ਆਦਮੀ ਪਾਰਟੀ", "bjp": r"\bbjp\b|ਭਾਜਪਾ",
    }
    def terms(row):
        title = row["title"].casefold()
        return ({term for term, pattern in aliases.items() if re.search(pattern, title)}
                | (set(re.findall(r"[a-z]{5,}", title)) - {"punjab", "minister", "after", "about", "under", "state", "punjabi"}))
    tagged = {r["ref"]:terms(r) for r in entries}
    for row in entries:
        matches = []
        for other in entries:
            if row["publisher"] == other["publisher"] or row["topic"] != other["topic"]:
                continue
            if abs((date.fromisoformat(row["date"])-date.fromisoformat(other["date"])).days) > 1:
                continue
            if len(tagged[row["ref"]] & tagged[other["ref"]]) >= 2:
                matches.append(other["ref"])
        yield row, matches


MEASURE = re.compile(r"(?<![\w.,])(\d+(?:,\d{2,3})*(?:\.\d+)?)\s*(%|per cent\b|percent\b|ਫ਼ੀਸਦੀ|ਫੀਸਦੀ|ਪ੍ਰਤੀਸ਼ਤ|crores?\b|ਕਰੋੜ|seats?\b|ਸੀਟਾਂ|ਸੀਟ)",re.I)


def measures(title):
    from decimal import Decimal
    result = {}
    for m in MEASURE.finditer(title.translate(str.maketrans("੦੧੨੩੪੫੬੭੮੯","0123456789"))):
        suffix = m[2].lower()
        # Do not compare incompatible scales, signed rates or percentage points.
        if re.search(r"[-−+]\s*$",m.string[:m.start()]) or re.match(r"\s*(?:points?|ਅੰਕ)",m.string[m.end():],re.I):
            continue
        unit = "crore" if suffix.startswith(("crore","ਕਰੋੜ")) else "seats" if suffix.startswith(("seat","ਸੀਟ")) else "%"
        result.setdefault(unit,set()).add(Decimal(m[1].replace(",","")))
    return result


def compare(a,b):
    left,right = measures(a["title"]),measures(b["title"])
    units = sorted(left.keys() & right.keys())
    if not units:
        return "topic only"
    if any(left[u] != right[u] for u in units):
        return "check differing figures"
    return "same figures, check origin and scope"


def report(review, health, warnings, now):
    path = os.getenv("GITHUB_STEP_SUMMARY")
    if not path:
        return
    lines = [f"## Punjab desk · {now:%d %b %Y, %H:%M} IST",
             " · ".join(h["name"] + (" ✓" if h["ok"] else " unavailable") for h in health),
             *warnings, "### Editorial review",
             "Open the original records. A possible match is a lead. Check independence, dates, geography and conflicting figures. Verify sensitive claims separately before release.",
             "To publish reviewed copy, choose **Run workflow** on the production branch. Enter the record ID(s) and original English and Punjabi copy. Leaving the fields empty runs a check only.",
             "|Published|Topic|Evidence|ID|Review|Possible match|","|---|---|---|---|---|---|"]
    start = len(lines) - 2
    by_id = {r["ref"]:r for r in review}
    attention = 0
    for row, matches in groups(review):
        comparisons = [m+" ("+compare(row,by_id[m])+")" for m in matches]
        url = quote(row["url"], safe=":/?=&%.-_")
        flag = "Sensitive" if RISK.search(row["title"]) else "Read source"
        if row["title"].startswith("Check "):
            flag = "Evidence gap"
        excerpt = " ".join(re.findall(r"[\w\u0a00-\u0a7f]+", row["title"])[:9])[:90].replace("_", " ")
        if any("differing" in m for m in comparisons):
            flag = "Hold · reconcile figures"
        if flag != "Read source":
            attention += 1
        lines.append(f'|{row["date"]}|{row["topic"]}|[{row["publisher"]}]({url}) · {excerpt}|`{row["ref"]}`|{flag}|{", ".join(comparisons)}|')
    if attention:
        print(f"::warning title=Editorial exceptions::{attention} leads require review before use. See private run summary.")
    questions = {
        "politics": ("assembly-members", "Did a proposal reach a vote? Check the proceedings and any commencement notice before reporting a change in law."),
        "elections": ("election-watch", "Check constituency, election type and dates. Separate a party announcement from an accepted nomination and any final result."),
        "economy": ("public-finances", "Compare budget, sanction, disbursement and delivery for the same year. Which costs are recurring? What evidence shows who benefited?"),
        "statistics": ("numbers", "Check sample, geography, units, base year and revisions. Compare the same period and look for district differences before inferring a statewide effect."),
    }
    lines.extend(["", "### Evidence to check before drawing conclusions", ""])
    for topic in sorted({r["topic"] for r in review}):
        page, question = questions[topic]
        lines.append(f"- [{topic.title()}](https://the-punjab-index.cg1.workers.dev/en/{page}) · {question}")
    with open(path, "a", encoding="utf8") as f:
        f.write("\n\n".join(lines[:start])+"\n\n"+"\n".join(lines[start:])+"\n")


def approval(review, env):
    refs = env.get("RECORD_IDS", "").split()
    if not refs:
        return
    if (env.get("GITHUB_EVENT_NAME") != "workflow_dispatch" or env.get("GITHUB_ACTOR") != "chandangarg3"
            or env.get("GITHUB_TRIGGERING_ACTOR") != "chandangarg3" or env.get("VERIFIED") != "true"
            or env.get("GITHUB_RUN_ATTEMPT") != "1"):
        raise ValueError("Owner approval and a fresh verification are required")
    return validate_copy(review,refs,env)


def validate_copy(review, refs, env):
    records = {r["ref"]: r for r in review}
    if not 1 <= len(refs) <= 4 or any(key not in records for key in refs):
        raise ValueError("Evidence changed or expired. Check the newest review list")
    selected = [records[k] for k in sorted(set(refs))]
    if any(r["title"].startswith("Check ") for r in selected):
        raise ValueError("Resolve missing or inconsistent evidence before publishing")
    if len({r["publisher"] for r in selected}) != len(selected):
        raise ValueError("Select distinct sources")
    if len(selected) < 2 and (selected[0]["publisher"] not in (ASSEMBLY, RBI) or RISK.search(selected[0]["title"])):
        raise ValueError("A second source is required")
    topic = env.get("DESK_TOPIC")
    if topic not in TOPICS:
        raise ValueError("Choose a public news topic")
    title = [env.get("TITLE_"+lang, "").strip() for lang in ("EN","PA")]
    summary = [env.get("TEXT_"+lang, "").strip() for lang in ("EN","PA")]
    for pair, max_len in ((title, 130), (summary, 360)):
        if not re.search("[a-zA-Z]", pair[0]) or not re.search("[਀-੿]", pair[1]):
            raise ValueError("Both languages required")
        if any(len(s)>max_len or len(s.split())>80 or re.search(r"[<>\x00-\x1f]|https?://", s) for s in pair):
            raise ValueError("Use concise plain text")
        if measures(pair[0]) != measures(pair[1]):
            raise ValueError("Check figures across language editions")
    if len(selected) < 2 and any(RISK.search(t) for t in title+summary):
        raise ValueError("Sensitive copy needs additional evidence")
    return dict(id="editor-"+sha256("|".join(sorted(set(refs))).encode()).hexdigest()[:20],
                date=max(r["date"] for r in selected), kind="approved", category=topic, title=title, summary=summary,
                sources=[dict(name=r["publisher"],url=r["url"]) for r in selected])


def merge(previous, cards, today, disputed=()):
    known = {r["id"]:r for r in previous if not r.get("desk") or recent(r["date"], today, 45 if r.get("period") else 30)}
    warnings = []
    for key,entry in list(known.items()):
        if entry.get("verification") and any(s["url"] in disputed for s in entry["sources"]):
            del known[key]
            warnings.append("Paused after a source changed · "+key)
    for card in cards:
        old = known.get(card["id"])
        if card.get("verification"):
            urls = {s["url"] for s in card["sources"]}
            if urls.intersection(disputed) or any(k!=card["id"] and any(s["url"] in urls for s in prior["sources"])
                                                  for k,prior in known.items()):
                continue
        entry = dict(card, desk=True)
        if old and old != entry:
            if old.get("phase") == "agenda" and entry.get("phase") == "close":
                pass
            elif old.get("phase") == "close" and entry.get("phase") == "agenda":
                continue
            elif entry["kind"] != "approved" or entry.get("verification"):
                warnings.append("Changed evidence held for review · " + card["id"])
                continue
        known[card["id"]] = entry
    return sorted(known.values(), key=lambda r:r["date"], reverse=True), warnings


def run(root, now):
    file = root/"dist"/FEED
    manifest = root/"release.json"
    inventory = json.loads(manifest.read_bytes())
    if sha256(file.read_bytes()).hexdigest() != inventory["files"][FEED]:
        raise ValueError("Unexpected release inventory")
    prev = json.loads(file.read_text(encoding="utf8").partition("=")[2].strip().removesuffix(";"))
    known = {r["id"]: r["date"] for r in prev["items"]}
    disputed, evidence = set(), []
    cards, review, health = scan(collect({MOSPI:prices.query(now.date())}), now.date(),
                                 known=known, disputed=disputed, evidence=evidence)
    approved = approval(review, os.environ)
    if os.getenv("REVIEW_TOKEN"):
        inbox = mobile_review.Inbox()
        recent_issues=[]
        try:
            recent_issues=inbox.recent()
            # A pending, held or rejected draft cannot later slip into the automated lane.
            blocked={s["url"] for c in cards if c.get("verification") for s in c["sources"]
                     if any(i["user"]["login"]==mobile_review.BOT and
                            mobile_review.MARKER.search(i.get("body") or "") and s["url"] in i["body"]
                            for i in recent_issues)}
            cards=[c for c in cards if not c.get("verification") or not any(s["url"] in blocked for s in c["sources"])]
        except Exception as exc:
            cards=[c for c in cards if not c.get("verification")]
            recent_issues=None
            print("::warning::Unable to verify previous decisions",type(exc).__name__,getattr(exc,"code",""))
        seen = {s["url"] for c in prev["items"]+cards for s in c["sources"]}
        proposals = mobile_review.proposals(review,evidence,seen,now.date())
        if os.getenv("GITHUB_EVENT_NAME") in ("issues","issue_comment"):
            approved = inbox.decide(proposals,review,validate_copy)
            if not approved:
                return
        elif recent_issues is not None and not approved and all(h["ok"] for h in health if h["name"] in (TRIBUNE,ABP,ABP_STATE)):
            try:
                inbox.invite(proposals,recent_issues)
            except Exception as exc:
                print("::warning::Private editorial inbox unavailable",type(exc).__name__,getattr(exc,"code",""))
    if approved:
        cards.insert(0, approved)
    items, warnings = merge(prev["items"], cards, now.date(), disputed)
    seen = {s["url"] for card in items for s in card["sources"]}
    review = [r for r in review if r["url"] not in seen]
    report(review, health, warnings, now)
    print("RESULT", len(cards), "qualified records,", len(review), "private review leads,", len(warnings), "held changes")
    if not any(h["ok"] for h in health if h["name"] in (ASSEMBLY,RBI,MOSPI)) and not approved:
        raise RuntimeError("Official sources unavailable. Preserving last edition.")
    last = datetime.fromisoformat(prev["checked_at"]).astimezone(IST)
    if items != prev["items"] or (now-last) >= timedelta(hours=12):
        data = dict(cloud=True, checked_at=now.isoformat(timespec="seconds"), sources=health, items=items)
        payload = "window.punjabNews = " + json.dumps(data, ensure_ascii=True, separators=(",",":")).replace("<","\\u003c") + ";\n"
        file.write_bytes(payload.encode("ascii"))
        inventory["files"][FEED] = sha256(file.read_bytes()).hexdigest()
        manifest.write_bytes((json.dumps(inventory,indent=2)+"\n").encode())
    if warnings:
        print("::warning::Revised evidence requires editorial review")


if __name__ == "__main__":
    run(Path(__file__).resolve().parents[1], datetime.now(IST))
