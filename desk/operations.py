"""Publish only narrowly corroborated public facts, never raw feed copy or editorial drafts."""
from datetime import date, timedelta
from hashlib import sha256
import re
from urllib.parse import urlsplit

import corroborate
import meetings
from sources import ABP, ABP_STATE, TRIBUNE


# Publish the check on a normal two-hour scan, allowing for scheduler jitter.
# A changed record always ships immediately, independently of this interval.
REFRESH = timedelta(minutes=100)
HOSTS = {TRIBUNE: {"www.tribuneindia.com", "tribuneindia.com"}, ABP: {"punjabi.abplive.com"}}
EXTRA_HOLD = re.compile(
    r"\b(?:suspended|controvers\w*|concern\w*|nominee|alliance|seat.sharing|clashes|boycott|"
    r"voting|counting|winner|wins?|defeat|defect\w*|defianc\w*|opinion|exit.poll|"
    r"replac\w*|drops?|quit\w*|joins?|yesterday|tomorrow|agency|wire|syndicated)\b|"
    r"ਛੱਡ|ਵਿਵਾਦ|ਗਠਜੋੜ|ਜਿੱਤ|ਹਾਰਿਆ|ਖ਼ਿਲਾਫ਼|ਸ਼ਾਮਲ|ਬਦਲਿਆ|ਬਦਲੇ|ਭਲਕੇ|ਕੱਲ੍ਹ|ਏਜੰਸੀ", re.I)


def blocked(row, risk):
    text = corroborate.normal(" ".join((row["title"], row["description"], row.get("context", ""))))
    return bool(risk.search(text) or EXTRA_HOLD.search(text) or corroborate.HOLD.search(text))


def facts(pool, health, today, risk, held, *, elections=True):
    """Completed meetings and numbered party lists only. No names, switches or campaign copy."""
    if not {TRIBUNE, ABP, ABP_STATE} <= {h["name"] for h in health if h["ok"]}:
        return
    for item in meetings.pairs(pool,today,risk,blocked,valid_source,elections):
        if item["id"] not in held:
            yield item
    by_url = {row["url"]: row for row in pool}
    for match in corroborate.briefs(pool, risk):
        if match["id"] in held or not 0 <= (today-date.fromisoformat(match["date"])).days <= 1:
            continue
        pair = [by_url[s["url"]] for s in match["sources"]]
        if any(not valid_source(r) or blocked(r, risk) for r in pair):
            continue
        if any(len({corroborate.normal(x["title"]) for x in pool if x["url"]==r["url"]}) != 1 for r in pair):
            continue
        # Reconstruct the shared fact from both reports. No draft fields, reporter
        # names, photographs or arbitrary publisher text are copied into the site.
        common = set(corroborate.facts(pair[0])) & set(corroborate.facts(pair[1]))
        if len(common) != 1:
            continue
        key, values = common.pop()
        action, day, subject = key
        slug = "paired-" + sha256("|".join(key).encode()).hexdigest()[:20]
        if slug != match["id"] or day != match["date"]:
            continue
        if action == "cabinet":
            topic = "politics"
            title = ["Punjab Cabinet meets in Chandigarh", "ਪੰਜਾਬ ਮੰਤਰੀ ਮੰਡਲ ਦੀ ਚੰਡੀਗੜ੍ਹ ਵਿੱਚ ਮੀਟਿੰਗ ਹੋਈ"]
            summary = ["The Tribune and ABP Sanjha reported that the Punjab Cabinet met in Chandigarh. A decision to spend public money would need a separate record of approval and the amount authorised.",
                       "ਦਿ ਟ੍ਰਿਬਿਊਨ ਅਤੇ ਏਬੀਪੀ ਸਾਂਝਾ ਮੁਤਾਬਕ ਪੰਜਾਬ ਮੰਤਰੀ ਮੰਡਲ ਦੀ ਮੀਟਿੰਗ ਚੰਡੀਗੜ੍ਹ ਵਿੱਚ ਹੋਈ। ਕਿਸੇ ਵੀ ਸਰਕਾਰੀ ਖ਼ਰਚੇ ਦੀ ਮਨਜ਼ੂਰੀ ਅਤੇ ਰਕਮ ਲਈ ਵੱਖਰਾ ਰਿਕਾਰਡ ਲੋੜੀਂਦਾ ਹੈ।"]
        elif action == "list" and elections and values[1] and subject in corroborate.PARTIES:
            topic = "elections"
            n = values[0]
            party = corroborate.PARTIES[subject][0]
            title = [f"{subject} releases a list of {n} names for the Punjab Assembly election",
                     f"{party} ਨੇ ਪੰਜਾਬ ਵਿਧਾਨ ਸਭਾ ਚੋਣਾਂ ਲਈ {n} ਨਾਵਾਂ ਦੀ ਸੂਚੀ ਜਾਰੀ ਕੀਤੀ"]
            summary = ["The Tribune and ABP Sanjha reported the party’s announcement for 2027. The figure covers this list alone. Election officials decide which nominations are accepted after scrutiny.",
                       "ਦਿ ਟ੍ਰਿਬਿਊਨ ਅਤੇ ਏਬੀਪੀ ਸਾਂਝਾ ਨੇ ਪਾਰਟੀ ਦੇ ਇਸ ਐਲਾਨ ਦੀ ਖ਼ਬਰ ਦਿੱਤੀ। ਇਹ ਗਿਣਤੀ ਸਿਰਫ਼ ਇਸ ਸੂਚੀ ਦੀ ਹੈ। 2027 ਦੀਆਂ ਚੋਣਾਂ ਲਈ ਕਾਗਜ਼ਾਂ ਦੀ ਪੜਤਾਲ ਮਗਰੋਂ ਚੋਣ ਅਧਿਕਾਰੀ ਫ਼ੈਸਲਾ ਕਰਨਗੇ ਕਿ ਕਿਹੜੇ ਕਾਗਜ਼ ਪ੍ਰਵਾਨ ਹਨ।"]
        else:
            continue
        yield dict(id=slug, date=day, kind="corroborated", desk=True, category=topic,
                   title=title, summary=summary, sources=[dict(name=r["publisher"],url=r["url"]) for r in pair])


def valid_source(row):
    url = row["url"]
    parsed = urlsplit(url)
    return (parsed.scheme == "https" and parsed.netloc in HOSTS.get(row["publisher"], ())
            and parsed.path.startswith("/news/") and not parsed.query and not parsed.fragment
            and not re.search(r'[\s<>\\"]', url))


def publish(items, pool, health, today, risk, held, warnings, *, elections=True):
    """A revised report can withdraw a story. It cannot silently rewrite it."""
    index = {r["id"]: r for r in items if r["id"] not in held}
    fresh = {r["id"]: r for r in facts(pool, health, today, risk, held, elections=elections)}
    for key, row in list(index.items()):
        if row["kind"] != "corroborated":
            continue
        sources = {s["url"] for s in row["sources"]}
        related = [r for r in pool if r["url"] in sources]
        if (any(blocked(r,risk) or r["date"] != row["date"] for r in related)
                or (key in fresh and fresh[key] != row)
                or (len({r["url"] for r in related}) == 2 and key not in fresh
                    and all(h["ok"] for h in health) and row["date"] == today.isoformat())):
            held.add(key)
            del index[key]
            warnings.append("Changed reporting removed for review · "+key)
    seen = {s["url"] for r in index.values() for s in r["sources"]}
    for key, row in fresh.items():
        if key in index or key in held or any(s["url"] in seen for s in row["sources"]):
            continue
        index[key] = row
        seen.update(s["url"] for s in row["sources"])
    return sorted(index.values(), key=lambda r:r["date"], reverse=True)
