"""Run once. Only fixed official templates and explicit owner approvals enter the bulletin."""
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
from sources import ABP, ASSEMBLY, RBI, TRIBUNE, SOURCES, collect, fetch


TOPICS = {
    "elections": r"\b(?:elections?|polls?|ballots?|nomination|voters?|bypolls?|electoral|eci|campaign|candidate)\b|ਚੋਣ|ਵੋਟ|ਉਮੀਦਵਾਰ|ਨਾਮਜ਼ਦ",
    "economy": r"\b(?:budget|revenue|trade|exports?|tax|inflation|procurement|subsidy|debt|borrowing|msp|gst|jobs?|investment|employment)\b|ਬਜਟ|ਕਰਜ਼|ਨਿਵੇਸ਼|ਰੁਜ਼ਗਾਰ|ਮਹਿੰਗਾਈ|ਖ਼ਰੀਦ",
    "politics": r"\b(?:assembly|minister|mla|aap|bjp|congress|akali|cabinet|legislative|vidhan sabha|punjab govt)\b|ਵਿਧਾਨ ਸਭਾ|ਮੰਤਰੀ|ਕਾਂਗਰਸ|ਅਕਾਲੀ|ਭਾਜਪਾ|ਵਿਧਾਇਕ",
    "statistics": r"\b(?:survey|census|statistics|quarterly|literacy rate|unemployment)\b|ਜਨਗਣਨਾ|ਅੰਕੜੇ|ਬੇਰੁਜ਼ਗਾਰੀ",
}
EXCLUDE = re.compile(r"\b(?:pakistan|lahore|weather|fog|sports?|cricket|cinema|bollywood|horoscope)\b|ਧੁੰਦ|ਮੌਸਮ|ਕ੍ਰਿਕਟ|ਲਾਹੌਰ", re.I)
RISK = re.compile(r"alleg|accus|arrest|charges?|court|scam|fraud|death|resign|murder|violence|religio|gurdwara|communal|ਵਿਵਾਦ|ਮੌਤ|ਇਲਜ਼ਾਮ|ਦੋਸ਼|ਅਸਤੀਫ਼|ਗ੍ਰਿਫ਼ਤਾਰ", re.I)
RBI_LINK = re.compile(r"https://www\.rbi\.org\.in/scripts/BS_PressReleaseDisplay\.aspx\?prid=\d+", re.I)
SHORT = "result of yield/price based auction of state government securities"
FULL = "state government securities - full auction result"
FEED = "newsroom-feed.js"


def recent(iso, today, days=7):
    return 0 <= (today - date.fromisoformat(iso)).days <= days


def review_entry(publisher, topic, day, title, url):
    identity = sha256(json.dumps([publisher, topic, day, title, url]).encode()).hexdigest()[:16]
    return dict(ref=identity, publisher=publisher, topic=topic, date=day, title=title, url=url)


def media(raw, publisher, today):
    options = (dict(hosts={"www.tribuneindia.com", "tribuneindia.com", "publish.tribuneindia.com"}, expected="The Tribune")
               if publisher == TRIBUNE else dict(hosts={"punjabi.abplive.com"}, expected="ਪੰਜਾਬ",
                                                punjabi=True, channel_home="https://punjabi.abplive.com/"))
    records = list(metadata(raw, regional=True, **options))
    if not records:
        raise ValueError("No dated records")
    for row in records:
        title = row["title"]
        if not recent(row["date"], today, 3) or EXCLUDE.search(title):
            continue
        if re.search(r'[\s<>()"\x00-\x1f\\]', row["url"]) or len(row["url"]) > 550:
            continue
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
    for card in list(cards.values())[:3]:
        url = card["sources"][0]["url"]
        try:
            pdf = get(url, 5_000_000)
            if not pdf.startswith(b"%PDF-") or b"%%EOF" not in pdf[-2048:]:
                raise ValueError("Invalid notice")
            card["evidence"] = sha256(pdf).hexdigest()
            yield card
        except Exception:
            review.append(review_entry(ASSEMBLY, "politics", card["date"], "Check notice PDF", url))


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


def scan(raw, today, get=fetch):
    review, candidates, health = [], [], []
    for source in SOURCES:
        try:
            payload = raw[source]
            if source == ASSEMBLY:
                candidates.extend(list(assembly(payload, today, review, get)))
            elif source == RBI:
                candidates.extend(list(auctions(payload, today, review)))
            else:
                review.extend(list(media(payload, source, today)))
            ok = True
        except Exception as exc:
            print("Source unavailable", source, type(exc).__name__)
            ok = False
        health.append(dict(name=source, ok=ok))
    return candidates, list({r["url"]:r for r in review}.values()), health


def groups(entries):
    """Find possible overlaps for a reader. Matching headlines never certify a claim."""
    aliases = {
        "assembly": r"\bassembly\b|vidhan sabha|ਵਿਧਾਨ ਸਭਾ", "budget": "budget|ਬਜਟ",
        "procurement": "procurement|ਖ਼ਰੀਦ", "elections": "election|polls|ਚੋਣ",
        "congress": "congress|ਕਾਂਗਰਸ", "farmers": "farmers|ਕਿਸਾਨ", "debt": "debt|ਕਰਜ਼",
        "ludhiana": "ludhiana|ਲੁਧਿਆਣਾ", "jalandhar": "jalandhar|ਜਲੰਧਰ",
        "amritsar": "amritsar|ਅੰਮ੍ਰਿਤਸਰ", "patiala": "patiala|ਪਟਿਆਲਾ",
    }
    def terms(row):
        title = row["title"].casefold()
        return ({term for term, pattern in aliases.items() if re.search(pattern, title)}
                | (set(re.findall(r"[a-z]{5,}", title)) - {"punjab", "minister", "after", "about", "under", "state", "punjabi"}))
    for i, row in enumerate(entries):
        matches = []
        for other in entries[:i]:
            if row["publisher"] == other["publisher"] or row["topic"] != other["topic"]:
                continue
            if abs((date.fromisoformat(row["date"])-date.fromisoformat(other["date"])).days) > 1:
                continue
            if len(terms(row) & terms(other)) >= 2:
                matches.append(other["ref"])
        yield row, matches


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
    for row, matches in groups(review):
        url = quote(row["url"], safe=":/?=&%.-_")
        flag = "Sensitive" if RISK.search(row["title"]) else "Read source"
        if row["title"].startswith("Check "):
            flag = "Evidence gap"
        excerpt = " ".join(re.findall(r"[\w\u0a00-\u0a7f]+", row["title"])[:9])[:90].replace("_", " ")
        lines.append(f'|{row["date"]}|{row["topic"]}|[{row["publisher"]}]({url}) · {excerpt}|`{row["ref"]}`|{flag}|{", ".join(matches)}|')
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
    return dict(id="editor-"+sha256("|".join(sorted(set(refs))).encode()).hexdigest()[:20],
                date=max(r["date"] for r in selected), kind="approved", category=topic, title=title, summary=summary,
                sources=[dict(name=r["publisher"],url=r["url"]) for r in selected])


def merge(previous, cards, today):
    known = {r["id"]:r for r in previous if not r.get("desk") or recent(r["date"], today, 30)}
    warnings = []
    for card in cards:
        old = known.get(card["id"])
        entry = dict(card, desk=True)
        if old and old != entry:
            if old.get("phase") == "agenda" and entry.get("phase") == "close":
                pass
            elif old.get("phase") == "close" and entry.get("phase") == "agenda":
                continue
            elif entry["kind"] != "approved":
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
    cards, review, health = scan(collect(), now.date())
    approved = approval(review, os.environ)
    if approved:
        cards.insert(0, approved)
    items, warnings = merge(prev["items"], cards, now.date())
    seen = {s["url"] for card in items for s in card["sources"]}
    review = [r for r in review if r["url"] not in seen]
    report(review, health, warnings, now)
    print("RESULT", len(cards), "qualified records,", len(review), "private review leads,", len(warnings), "held changes")
    if not any(h["ok"] for h in health[:2]) and not approved:
        raise RuntimeError("Both official sources unavailable. Preserving last edition.")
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
