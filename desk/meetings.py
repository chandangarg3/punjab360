"""Strict event matching for completed administrative meetings. No predictions or decisions."""
from collections import defaultdict
from datetime import date
from hashlib import sha256
import re

import corroborate
from sources import TRIBUNE, ABP

TOPICS = {
    "cabinet-review": (
        "politics", ["Punjab ministers meet in Chandigarh", "ਚੰਡੀਗੜ੍ਹ ਵਿੱਚ ਪੰਜਾਬ ਮੰਤਰੀ ਮੰਡਲ ਦੀ ਮੀਟਿੰਗ"],
        ["The Tribune and ABP Sanjha both report a Punjab cabinet meeting in Chandigarh. The meeting itself establishes no new spending commitment. Expenditure figures require a separate sanction.",
         "ਦਿ ਟ੍ਰਿਬਿਊਨ ਤੇ ਏਬੀਪੀ ਸਾਂਝਾ ਨੇ ਚੰਡੀਗੜ੍ਹ ਵਿੱਚ ਪੰਜਾਬ ਮੰਤਰੀ ਮੰਡਲ ਦੀ ਮੀਟਿੰਗ ਹੋਣ ਦੀ ਜਾਣਕਾਰੀ ਦਿੱਤੀ। ਕਿਸੇ ਨਵੇਂ ਖ਼ਰਚੇ ਦੀ ਪੁਸ਼ਟੀ ਲਈ ਵੱਖਰੀ ਮਨਜ਼ੂਰੀ ਦਾ ਰਿਕਾਰਡ ਲੋੜੀਂਦਾ ਹੈ।"]),
    "eci-review": (
        "elections", ["Election Commission reviews Punjab’s Assembly poll preparations",
                      "ਚੋਣ ਕਮਿਸ਼ਨ ਨੇ ਪੰਜਾਬ ਵਿਧਾਨ ਸਭਾ ਚੋਣਾਂ ਦੀਆਂ ਤਿਆਰੀਆਂ ਦਾ ਜਾਇਜ਼ਾ ਲਿਆ"],
        ["The Tribune and ABP Sanjha report that the Election Commission of India reviewed preparations for Punjab’s 2027 Assembly election in Chandigarh. A preparedness review is separate from a notification of polling dates.",
         "ਦਿ ਟ੍ਰਿਬਿਊਨ ਤੇ ਏਬੀਪੀ ਸਾਂਝਾ ਮੁਤਾਬਕ ਭਾਰਤੀ ਚੋਣ ਕਮਿਸ਼ਨ ਨੇ ਚੰਡੀਗੜ੍ਹ ਵਿੱਚ ਪੰਜਾਬ ਦੀਆਂ 2027 ਦੀਆਂ ਵਿਧਾਨ ਸਭਾ ਚੋਣਾਂ ਦੀਆਂ ਤਿਆਰੀਆਂ ਦਾ ਜਾਇਜ਼ਾ ਲਿਆ। ਵੋਟਾਂ ਦੀ ਤਾਰੀਖ਼ ਲਈ ਵੱਖਰਾ ਨੋਟੀਫ਼ਿਕੇਸ਼ਨ ਹੁੰਦਾ ਹੈ।"]),
}
STOP = re.compile(r"\b(?:due|scheduled|ahead of|before|tomorrow|former|next|last week|earlier|postpone\w*|proposal|urges?|demands?|seek\w*|calls for|slams?|questions?|avoids?|skips?|claims?|failed|targets?|promises?|UT polls|Haryana|Pakistan)\b|ਤਜਵੀਜ਼|ਸੱਦਾ|ਹੋਵੇਗੀ|ਭਲਕ|ਪਹਿਲਾਂ|ਦਾਅਵ|ਮੁਲਤਵੀ|ਮੰਗ ਕੀਤੀ|ਹਰਿਆਣਾ|ਪਾਕਿਸਤਾਨ",re.I)


def classify(row):
    title, lead = (corroborate.normal(row[k]).lower() for k in ("title","description"))
    if "2027" in title+" "+lead and ("chandigarh" in lead or "ਚੰਡੀਗੜ੍ਹ" in lead):
        if row["publisher"] == TRIBUNE:
            if (re.search(r"\b(?:eci|election commission(?: of india)?) (?:team )?(?:reviews|reviewed|assesses|assessed)\b",title)
                    and re.search(r"\b(?:eci|election commission of india)\b.{0,110}\b(?:reviewed|assessed)\b",lead)
                    and all(re.search(r"punjab.{0,30}assembly (?:polls?|elections?)",s) for s in (title,lead))
                    and "prepar" in lead):
                return "eci-review"
        elif ("ਚੋਣ ਕਮਿਸ਼ਨ" in title and "ਭਾਰਤ" in lead
              and all("ਪੰਜਾਬ" in s and "ਚੋਣ" in s and "ਤਿਆਰੀ" in s and "ਜਾਇਜ਼ਾ ਲਿਆ" in s for s in (title,lead))
              and "ਵਿਧਾਨ ਸਭਾ" in lead):
            return "eci-review"
    if row["publisher"] == TRIBUNE:
        if (re.search(r"\bpunjab cabinet (?:meeting|meet)\b",title)
                and re.search(r"(?:punjab cabinet met|meeting of the punjab cabinet (?:was held|took place)|punjab cabinet meeting (?:was held|took place)) in chandigarh\b",lead)):
            return "cabinet-review"
    elif re.search("ਪੰਜਾਬ (ਕੈਬਨਿਟ|ਮੰਤਰੀ ਮੰਡਲ)",title) and re.search(
            r"ਪੰਜਾਬ (?:ਕੈਬਨਿਟ|ਮੰਤਰੀ ਮੰਡਲ) ਦੀ (?:ਬੈਠਕ|ਮੀਟਿੰਗ) ਚੰਡੀਗੜ੍ਹ (?:ਵਿੱਚ|’ਚ) ਹੋਈ",lead):
        return "cabinet-review"
    return None


def pairs(pool, today, risk, blocked, valid_source, elections):
    groups = defaultdict(dict)
    for row in pool:
        if row["publisher"] not in (TRIBUNE,ABP) or not 0 <= (today-date.fromisoformat(row["date"])).days <= 1:
            continue
        key = classify(row)
        if not key or (not elections and TOPICS[key][0]=="elections"):
            continue
        groups[key,row["date"]][row["url"]] = row
    for (key,day),rows in groups.items():
        if len(rows)!=2 or {r["publisher"] for r in rows.values()}!={TRIBUNE,ABP}:
            continue
        if len({r["author"].casefold().strip() for r in rows.values()})!=2:
            continue
        pattern = ("cabinet|ਕੈਬਨਿਟ|ਮੰਤਰੀ ਮੰਡਲ" if key=="cabinet-review" else
                   r"\beci\b|election commission|ਚੋਣ ਕਮਿਸ਼ਨ")
        relevant = [r for r in pool if r["url"] in rows or
                    (r["date"]==day and re.search(pattern,corroborate.text(r),re.I)
                     and re.search(r"punjab|ਪੰਜਾਬ",corroborate.text(r),re.I))]
        if any(blocked(r,risk) or STOP.search(corroborate.text(r)+" "+r.get("context",""))
               or (r["url"] in rows and r!=rows[r["url"]]) for r in relevant):
            continue
        if any(not valid_source(r) or not corroborate.attributed(r) for r in rows.values()):
            continue
        if len({r["description"].casefold().strip() for r in rows.values()})!=2:
            continue
        category,title,summary = TOPICS[key]
        identity = ("cabinet|"+day+"|Punjab Cabinet" if key=="cabinet-review" else "eci-review|"+day+"|Punjab")
        slug = "paired-"+sha256(identity.encode()).hexdigest()[:20]
        yield dict(id=slug,category=category,kind="corroborated",date=day,desk=True,title=title,summary=summary,
                   sources=[dict(name=r["publisher"],url=r["url"]) for r in sorted(rows.values(),key=lambda r:r["publisher"])])
