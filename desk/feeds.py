"""RSS/Atom identity, date and URL checks shared by both desks."""
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from html import unescape
import re
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET

IST = timezone(timedelta(hours=5, minutes=30))


def metadata(payload, hosts, expected, *, atom=False, regional=False, punjabi=False, channel_home=None, region_check=None):
    if b"<!DOCTYPE" in payload.upper():
        raise ValueError("Unexpected XML declaration")
    root = ET.fromstring(payload)
    channel = root if atom else root.find("channel")
    if channel is None:
        raise ValueError("Unexpected publisher feed")
    title_matches = expected.casefold() in channel.findtext("{*}title", "").casefold()
    home_matches = channel_home is not None and channel.findtext("link", "").strip() == channel_home
    if not (title_matches or home_matches):
        raise ValueError("Unexpected publisher feed")
    entries = channel.findall("{*}entry" if atom else "item")
    if not entries:
        raise ValueError("Publisher feed has no entries")
    for item in entries:
        title = " ".join(unescape(item.findtext("{*}title", "")).split())
        link = item.find("{*}link")
        url = next((a.get("href", "") for a in item.findall("{*}link")
                    if a.get("rel", "alternate") == "alternate"), "") if atom else (link.text or "" if link is not None else "")
        if re.search(r"[<>\\\x00-\x1f]",title+url):
            continue
        parts = urlsplit(url)
        valid = title and parts.scheme == "https" and parts.netloc.lower() in hosts
        if not valid:
            continue
        if not regional and not region_check(title, india_feed=True):
            continue
        if punjabi and not any("\u0a00" <= c <= "\u0a7f" for c in title):
            continue
        try:
            if atom:
                raw = item.findtext("{*}published") or item.findtext("{*}updated", "")
                issued = datetime.fromisoformat(raw.replace("Z", "+00:00"))
            else:
                issued = parsedate_to_datetime(item.findtext("pubDate", ""))
        except (TypeError, ValueError, OverflowError):
            continue
        if issued.tzinfo:
            # Only used in memory for narrowly matched facts. Never export feed copy.
            summary = unescape(item.findtext("description", ""))
            lead = re.split(r"</p\s*>",summary,maxsplit=1,flags=re.I)[0]
            def clean(s):
                return " ".join(re.sub(r"<[^>]*>", " ", s).split())
            author = " ".join(item.findtext("{*}creator", "").split())
            yield dict(title=title, url=url, date=issued.astimezone(IST).date().isoformat(), text=title,
                       author=author, description=clean(lead)[:1000], context=clean(summary))
