"""Read-only publication checks. No credentials, model calls or public writes."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
import json
import os
from pathlib import Path
from time import sleep

from sources import ASSEMBLY, MOSPI, RBI, fetch

SITE = "https://the-punjab-index.cg1.workers.dev/"
IST = timezone(timedelta(hours=5, minutes=30))
TOPICS = ("politics", "economy", "elections", "statistics")


def feed(raw):
    prefix = b"window.punjabNews = "
    if not raw.startswith(prefix) or not raw.rstrip().endswith(b";"):
        raise ValueError("Invalid public bulletin")
    return json.loads(raw[len(prefix):].rstrip()[:-1])


def inspect(desk, edge, now):
    today = now.astimezone(IST).date()
    lines, faults = [], []
    if edge.get("trigger") != "cloudflare-alarm" or not desk.get("cloud"):
        raise ValueError("Unknown publication channel")
    for name, data, hours in (("Cloudflare", edge, 5), ("Published desk", desk, 6)):
        checked = datetime.fromisoformat(data["checked_at"].replace("Z", "+00:00"))
        if checked.tzinfo is None or not -timedelta(minutes=5) <= now-checked <= timedelta(hours=hours):
            faults.append(f"{name} check outside its {hours}-hour window")
        health = data.get("health", data["sources"])
        ok = {s["name"] for s in health if s.get("ok") is True}
        if not ok.intersection({ASSEMBLY, RBI, MOSPI}):
            faults.append(f"{name} has no healthy official source")
        lines.append(f"{name} checked {checked.astimezone(IST):%d %b %Y %H:%M} IST · {len(ok)}/{len(health)} sources healthy")

    held = set(desk.get("withdrawn", [])) | set(edge.get("withdrawn", []))
    rows = desk["items"] + [r for r in edge["items"] if r.get("desk") and r.get("kind") == "official"
                            and r.get("related") in ("prices", "borrowing", "assembly")]
    dates = {}
    for row in rows:
        if (row["id"] in held or row.get("verification") or row.get("observed") or row.get("seats")
                or row["kind"] not in ("official", "approved", "corroborated") or row.get("category") not in TOPICS):
            continue
        if not all(len(row[k]) == 2 and all(row[k]) for k in ("title", "summary")) or not any(
                s["url"].startswith("https://") for s in row["sources"]):
            faults.append("Incomplete bilingual story or citation")
            continue
        day = date.fromisoformat(row["date"])
        if day > today:
            faults.append("Future publication date")
            continue
        topic = row["category"]
        dates[topic] = max(dates.get(topic, day), day)
    newest = max(dates.values(), default=None)
    lines.append("Most recent eligible story · " + (str(newest) if newest else "none"))
    lines.append("Bulletin dates · " + " · ".join(f"{k} {dates.get(k, '—')}" for k in TOPICS))
    stale = newest is None or (today - newest).days >= 2
    if stale:
        lines.append("Editorial attention needed. Check private leads and original records. Never redate older stories.")
    return lines, faults, stale


def published(expected=None):
    """Give a just-pushed release a short window to propagate. Only trust live data."""
    for delay in (0, 5, 10, 15):
        if delay:
            sleep(delay)
        try:
            desk = feed(fetch(SITE+"newsroom-feed.js"))
            if expected is None or datetime.fromisoformat(desk["checked_at"]) >= expected:
                return desk
        except (ValueError, KeyError, OSError):
            if delay == 15:
                raise
    # Return the live snapshot even during a rollout. Its own age, holds and
    # official-source health must still pass the same checks.
    return desk


def delivery(desk, expected, now):
    if expected is None or datetime.fromisoformat(desk["checked_at"]) >= expected:
        return [], []
    if now - expected < timedelta(minutes=5):
        return ["::warning::Cloudflare deployment pending. Verify the live snapshot on the next check."], []
    return [], ["Cloudflare is behind an earlier published bulletin"]


def main():
    now = datetime.now(IST)
    try:
        expected = None
        if os.getenv("GITHUB_ACTIONS") == "true" and os.getenv("GITHUB_WORKSPACE"):
            target = Path(os.environ["GITHUB_WORKSPACE"])/"dist"/"newsroom-feed.js"
            expected = datetime.fromisoformat(feed(target.read_bytes())["checked_at"])
        with ThreadPoolExecutor(max_workers=2) as pool:
            edge = pool.submit(fetch, SITE+"newsroom-live.json")
            desk = published(expected)
            now = datetime.now(IST)
            lines, faults, stale = inspect(desk, json.loads(edge.result()), now)
            notes, errors = delivery(desk, expected, now)
            lines.extend(notes)
            faults.extend(errors)
    except Exception as exc:
        lines, faults, stale = [], ["Unable to verify the live bulletin and cloud scan ("+type(exc).__name__+")"], False
    report = "### Live publication check\n\n" + "\n\n".join(lines + faults)
    print(report)
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf8") as out:
            out.write("\n"+report+"\n")
    for fault in faults:
        print("::error::"+fault)
    # Only the backup check goes red for ageing copy, once in the morning.
    # Never block publication or invalidate a primary scan over a quiet day.
    alert = stale and os.getenv("BACKUP_CHECK") == "true" and 7 <= now.hour < 9
    if stale:
        print(("::error::" if alert else "::warning::")+"No fresh public story for two or more IST calendar days")
    return int(bool(faults) or alert)


if __name__ == "__main__":
    raise SystemExit(main())
