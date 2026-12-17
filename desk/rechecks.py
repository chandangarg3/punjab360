"""Private evidence history. Fetch only known published records, never links within them."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from html.parser import HTMLParser
from datetime import timedelta
import json
import re
from urllib.error import HTTPError
from urllib.parse import urlsplit, urldefrag
from urllib.request import Request, build_opener, HTTPRedirectHandler

from safety import digest, normal, instant, DENIAL, balance, fingerprint

MEDIA = {"www.tribuneindia.com", "punjabi.abplive.com"}
PDF = {"www.mospi.gov.in", "cms.neva.gov.in"}
ALERT = re.compile(DENIAL + r"|\b(?:updated correction|withdrawal|clarification|revised|revised figures|retraction)\b", re.I)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def target(url):
    p = urlsplit(url)
    if p.scheme != "https" or re.search(r"[\s\\\x00-\x1f]", url):
        return
    if p.netloc in MEDIA and re.fullmatch(r"/[A-Za-z0-9/_-]+", p.path):
        return "title"
    if p.netloc in PDF and p.path.lower().endswith(".pdf"):
        return "pdf"
    if p.netloc == "www.rbi.org.in" and p.path == "/scripts/BS_PressReleaseDisplay.aspx" and re.fullmatch(r"prid=\d+",p.query):
        return "table"
    if p.netloc == "api.mospi.gov.in" and p.path == "/api/cpi/getCPIData":
        return "cpi"


class Title(HTMLParser):
    def __init__(self):
        super().__init__()
        self.active = False
        self.parts = []

    def handle_starttag(self, tag, attrs):
        self.active = tag == "title"

    def handle_endtag(self, tag):
        self.active = False

    def handle_data(self, data):
        if self.active:
            self.parts.append(data)


def snapshot(kind, data):
    if kind == "pdf":
        if not data.startswith(b"%PDF-") or b"%%EOF" not in data[-2048:]:
            raise ValueError("Invalid document")
        return sha256(data).hexdigest()
    if kind == "cpi":
        rows = json.loads(data)["data"]
        if not rows or not isinstance(rows, list):
            raise ValueError("Missing rows")
        return digest(sorted(digest(row) for row in rows))
    text = data.decode("utf-8", "replace")
    if kind == "table":
        tables = re.findall(r"<table\b[^>]*>.*?</table>", text, re.I | re.S)
        relevant = [normal(re.sub("<[^>]+>", " ", t)) for t in tables
                    if re.search(r"\bPunjab\b", t, re.I)]
        if not relevant:
            raise ValueError("Missing auction table")
        return digest(relevant)
    parser = Title()
    parser.feed(text)
    title = normal(" ".join(parser.parts))
    if not title or re.search("access denied|captcha|just a moment|robot check", title, re.I):
        raise ValueError("Title unavailable")
    return "warning" if ALERT.search(title) else digest(title)


def probe(url):
    kind = target(url)
    if not kind:
        return None
    try:
        req = Request(url, headers={"User-Agent":"The Punjab Index/1.0"})
        with build_opener(NoRedirect()).open(req, timeout=7) as res:
            limit = {"title":128_000, "pdf":8_000_000}.get(kind, 2_000_000)
            data = res.read(limit+1)
            if len(data)>limit and kind!="title":
                return None
            return snapshot(kind,data)
    except HTTPError as e:
        return "deleted" if e.code in {404,410} else None
    except (ValueError, OSError, KeyError, TypeError):
        return None


def due(entry, now):
    if not entry.get("last"):
        return True
    start, last = instant(entry["start"]), instant(entry["last"])
    # Extra 12-hour cadence closes the gap between the required checkpoints.
    return now-last >= timedelta(hours=12) or any(
        last < start+timedelta(hours=h) <= now for h in (24,72))


def hold(state, key, now, reason):
    held = state.setdefault("held", {})
    if key not in held:
        held[key] = {"at":now.isoformat(),"reason":reason,"notified":False}


def check(state, rows, incoming, now, disputed, get=probe):
    """Persist only hashes, timestamps, release IDs and aggregate metadata."""
    # A static brief and a rolling record can share an ID but cite different tables.
    known = {}
    links = {}
    for row in rows:
        key = row["id"]
        known[key] = row
        links.setdefault(key, []).extend(s["url"] for s in row["sources"])
    new = {r["id"]:r for r in incoming}
    requests = {}
    for key, card in (new | known).items():
        if key in state.setdefault("held",{}):
            continue
        if card.get("verification"):
            hold(state,key,now,"Paired reports require editorial review")
            continue
        raw = [s["url"] for s in card["sources"]] + links.get(key, [])
        urls = list(dict.fromkeys(urldefrag(u)[0] for u in raw))
        if any(u in disputed for u in urls):
            hold(state,key,now,"Source warning")
            continue
        if key in new and key in known:
            changed = new[key]
            if (card.get("phase")=="agenda" and changed.get("phase")=="close"):
                card = changed
                urls = [urldefrag(s["url"])[0] for s in card["sources"]]
            elif not (card.get("phase")=="close" and changed.get("phase")=="agenda"):
                if any(card.get(f)!=changed.get(f) for f in ("rates","prior","amounts","evidence")):
                    history = state.setdefault("versions",{}).setdefault(key,[])
                    for version in (card,changed):
                        history.append({"observed":now.isoformat(),"dated":version["date"],
                                        **{f:version[f] for f in ("period","rates","prior","amounts","evidence") if f in version}})
                    hold(state,key,now,"Official record revised")
                    continue
        for u in urls:
            kind = target(u)
            if not kind:
                continue
            start = state.get("published",{}).get(key,{}).get("at",now.isoformat())
            entry = state.setdefault("checks",{}).setdefault(digest([key,u]),{"start":start})
            if kind=="title" and not due(entry,now):
                continue
            if kind=="pdf" and u==urls[0] and card.get("evidence"):
                entry.setdefault("hash",card["evidence"])
            requests.setdefault(u,[]).append((key,entry))
    with ThreadPoolExecutor(max_workers=5) as pool:
        for url, value in zip(requests, pool.map(get,requests)):
            for key, entry in requests[url]:
                if value is None:
                    entry["unavailable"] = True
                    continue
                entry.pop("unavailable",None)
                if value in ("deleted","warning") or entry.get("hash",value)!=value:
                    if card_version := known.get(key):
                        state.setdefault("versions",{}).setdefault(key,[]).append({
                            "observed":now.isoformat(),"dated":card_version["date"],
                            "previous":entry.get("hash"),"replacement":value,
                            **{f:card_version[f] for f in ("rates","prior","period","amounts") if f in card_version}})
                    entry["replacement"]=value
                    hold(state,key,now,"Source removed or changed")
                elif target(url)=="title":
                    entry["last"]=now.isoformat()
                entry.setdefault("hash",value)
    return set(state["held"])


def record(state, items, now):
    published=state.setdefault("published",{})
    for item in items:
        key=item["id"]
        if key in published:
            continue
        attrs=state.get("classification",{}).get(key,{})
        published[key]={"month":now.strftime("%Y-%m"),"at":now.isoformat(),"hash":fingerprint(item),
                        "party":attrs.get("party",[]), "region":attrs.get("region",["Statewide"] if item.get("related") in {"assembly","prices","food","borrowing"} else [])}
    state["balance"]=balance(published)
