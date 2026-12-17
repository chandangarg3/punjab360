"""Publication rules. No HTTP or UI authority lives in this module."""
from datetime import datetime, timedelta
from hashlib import sha256
from hmac import compare_digest
import json
import re
import unicodedata
from urllib.parse import urlsplit

from feeds import IST

ROLE = "Chief Editor"
EMAIL_DECISIONS = False
# Deliberately unconnected. Only the authenticated console may supply a decision.
CONSOLE_CONNECTED = False
ENGLISH = r"\b(?:alleg\w*|accus\w*|arrest\w*|f\.?\s*i\.?\s*r|court\w*|violence|violent|shooting|communal|religio\w*|death\w*|died|killed|dead|murder\w*|minors?|child\w*|private person|results?|wins?|won|exit[- ]?polls?|how to vote|voting instructions|polling booth|counting)\b"
# Draft only. Run with preview=True in fictional tests until reviewed.
GURMUKHI = r"ਦੋਸ਼|ਦੋਸ਼|ਇਲਜ਼ਾਮ|ਗ੍ਰਿਫ਼ਤਾਰ|ਗ੍ਰਿਫਤਾਰ|ਐਫ[਼. ]*ਆਈ[. ]*ਆਰ|ਹਿੰਸਾ|ਅਦਾਲਤ|ਫ਼ਿਰਕੂ|ਧਰਮ|ਧਾਰਮਿਕ|ਮੌਤ|ਕਤਲ|ਨਾਬਾਲਗ|ਬੱਚੇ|ਨਤੀਜ|ਜਿੱਤ|ਐਗਜ਼ਿਟ ਪੋਲ|ਵੋਟ ਕਿਵੇਂ"
ROMAN = r"\b(?:ilzaam|dosh|giraftar|griftar|hinsa|adalat|adalt|firku|dharam|maut|katal|qatl|nabaalig|nabalig|nateeje|natije|jitt|vot kiven|vote kive)\b"
RESTRICTED = r"\b(?:nominated|contesting|candidates?)\b|ਨਾਮਜ਼ਦ|ਨਾਮਜ਼ਦ|ਉਮੀਦਵਾਰ|ਚੋਣ ਲੜ"
DENIAL = r"\b(?:deni(?:ed|es|al)|retract\w*|withdrawn|correction|false|disputed|clarification)\b|ਖੰਡਨ|ਸੋਧ|ਝੂਠ"
RESULT = r"\b(?:wins?|won|declared (?:winner|elected))\b|ਜਿੱਤਿਆ|ਜੇਤੂ"
COUNTING = r"\bcounting\b|ਵੋਟਾਂ ਦੀ ਗਿਣਤੀ"


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"),
                             allow_nan=False).encode()).hexdigest()


def normal(value):
    return " ".join(unicodedata.normalize("NFKC", value).split())


def tier(text, *, private_person=False, preview=False):
    patterns = [ENGLISH, DENIAL]
    if preview:
        patterns.extend([GURMUKHI, ROMAN])
    if private_person or any(re.search(p, normal(text), re.I) for p in patterns):
        return "C"
    return "B"


def premature(text):
    return bool(re.search(RESULT, text, re.I) and re.search(COUNTING, text, re.I))


def person_key(name):
    # A possible shared name is a review cue only, never proof of identity.
    bits = normal(name).casefold().split()
    if len(bits) == 3 and bits[1] in {"singh", "kaur"}:
        del bits[1]
    return tuple(bits)


def name_cues(title):
    return {person_key(name) for name in re.findall(
        r"\b[A-Z][a-z]+ (?:Singh |Kaur )?[A-Z][a-z]+\b", title)}


def official_link(url, allowed):
    p = urlsplit(url)
    return p.scheme == "https" and p.netloc in allowed and p.path.strip("/") != ""


def check_copy(card, primary=(), returning_officers=()):
    words = normal(" ".join(card["title"] + card["summary"]))
    urls = {s["url"] for s in card["sources"]}
    links = urls.intersection(primary)
    hosts = {urlsplit(url).hostname for url in urls}
    paired = "punjabi.abplive.com" in hosts and hosts.intersection(
        {"www.tribuneindia.com", "tribuneindia.com"})
    if paired and not links:
        if not re.search(r"\breported by (?:The Tribune|PTI) and ABP Sanjha\b", words, re.I):
            raise ValueError("Both outlets must be attributed")
        if not re.search(r"(?:ਟ੍ਰਿਬਿਊਨ|ਪੀਟੀਆਈ) ਅਤੇ ਏਬੀਪੀ ਸਾਂਝਾ", words):
            raise ValueError("Punjabi attribution required")
        if (re.search(r"\b(?:list|names)\b|ਸੂਚੀ", words, re.I)
                and re.search(r"\bparty\b|ਪਾਰਟੀ", words, re.I)
                and "announced by the party" not in words.casefold()):
            raise ValueError("Party announcement wording required")
    if premature(words) or re.search(DENIAL, words, re.I):
        raise ValueError("Disputed or premature claim")
    if re.search(r"\bconfirmed\b|ਪੁਸ਼ਟੀ|ਤਸਦੀਕ", words, re.I) and not links:
        raise ValueError("Primary evidence required")
    official = {"eci.gov.in", "www.eci.gov.in", "elections.punjab.gov.in", *returning_officers}
    if re.search(RESTRICTED, words, re.I) and not any(official_link(u, official) for u in links):
        raise ValueError("Election authority record required")


def instant(value):
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        raise ValueError("Timezone required")
    return dt.astimezone(IST)


def expired(created, now):
    age = now - instant(created)
    return age < timedelta(0) or age >= timedelta(hours=48)


def silent(settings, now):
    """Polling timestamps are instants with offsets. Exit intervals are [start,end)."""
    for poll in settings["polls"]:
        end = instant(poll)
        if end - timedelta(hours=48) <= now < end:
            return True
    for start, end in settings["exit_windows"]:
        a, b = instant(start), instant(end)
        if b <= a:
            raise ValueError("Invalid election window")
        if a <= now < b:
            return True
    return False


def automatic(card, settings, now):
    if card.get("category") == "elections" and silent(settings, now):
        return False
    if settings["pause"] and (card.get("kind") != "official" or card.get("verification")):
        return False
    # Lifting PAUSE cannot override mandatory editorial approval.
    if card.get("kind") != "official" or card.get("verification"):
        return False
    family = card.get("related")
    allowed = {"assembly": ("sitting-", "bulletin-"), "prices": ("punjab-prices-",),
               "borrowing": ("sgs-",), "food": ("pb-food-",)}
    return family in allowed and card["id"].startswith(allowed[family])


def fingerprint(card):
    # Includes both editions, ordered links, image identity and metadata and topic.
    return digest({k:v for k,v in card.items() if k != "desk"})


def decision(card, now, *, chief, created, evidence, primary=(), sensitive=False,
             read_primary=False, confirmation="", returning_officers=()):
    """Called only after authentication. Store the return value privately."""
    if not chief or expired(created, now):
        raise ValueError("Ineligible decision")
    for values,limit in ((card["title"],130),(card["summary"],360)):
        if (len(values)!=2 or not re.search("[a-zA-Z]",values[0]) or not re.search("[਀-੿]",values[1])
                or any(len(v)>limit or len(v.split())>80 or re.search(r"[<>\x00-\x1f]|https?://",v) for v in values)):
            raise ValueError("Invalid bilingual copy")
    # Only the authenticated editor can mark an actual original document as primary.
    reports = {"www.tribuneindia.com", "punjabi.abplive.com", "tribuneindia.com"}
    if any(urlsplit(u).scheme!="https" or not urlsplit(u).hostname or
           urlsplit(u).hostname in reports for u in primary):
        raise ValueError("Independent primary record required")
    check_copy(card, primary, returning_officers)
    words = " ".join(card["title"] + card["summary"]) + " " + evidence
    if premature(words) or re.search(DENIAL, evidence, re.I):
        raise ValueError("Check later evidence")
    level = tier(words, private_person=sensitive)
    if level == "C" and not (read_primary and confirmation == "PUBLISH" and
                             set(primary).intersection(s["url"] for s in card["sources"])):
        raise ValueError("Sensitive confirmation required")
    return dict(role=ROLE, approved_at=now.isoformat(), content=fingerprint(card),
                evidence=digest(evidence), tier=level)


def matches(card, proof, evidence):
    return (proof.get("role") == ROLE and bool(proof.get("approved_at")) and
            compare_digest(proof.get("content",""), fingerprint(card)) and
            compare_digest(proof.get("evidence",""), digest(evidence)))


def balance(publications):
    """Count each released ID once per publication month. Never infer a region."""
    totals = {}
    for item in publications.values():
        month = item["month"]
        out = totals.setdefault(month, {"party": {}, "region": dict.fromkeys(
            ["Majha","Malwa","Doaba","Puadh","Statewide","Unassigned"], 0)})
        for field in ("party", "region"):
            for value in set(item.get(field) or ["Unassigned"]):
                out[field][value] = out[field].get(value, 0) + 1
    return totals


def save_decision(state, card, now, **args):
    """Private console contract. No transport is authorised to call this in Sprint 1."""
    key = card["id"]
    approval = decision(card, now, **args)
    state.setdefault("approvals", {})[key] = approval
    return approval


def invalidate_edit(state, card, evidence):
    key = card["id"]
    proofs = state.get("approvals", {})
    if key in proofs and not matches(card, proofs[key], evidence):
        del proofs[key]
        return True
    return False
