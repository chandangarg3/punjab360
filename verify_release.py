"""Verify the inventory and all local links in the static public review release."""
import hashlib
from html import unescape
import re
import posixpath
import json
import os
from pathlib import Path
from urllib.parse import unquote,urlsplit
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent
INTERNAL_COPY = re.compile(
    r"\b(?:development preview|local editorial preview|editorial review (?:edition|draft)|"
    r"briefings for editorial review|(?:awaits?|awaiting) editorial approval|newsroom draft)\b"
    r"|data-editorial-review|ਸਥਾਨਕ ਸੰਪਾਦਕੀ ਝਲਕ|ਸੰਪਾਦਕੀ ਸਮੀਖਿਆ (?:ਅਧੀਨ|ਲਈ)",
    re.IGNORECASE,
)


class References:
    def __init__(self):
        self.urls = []
        self.ids = set()

    def feed(self, html):
        # SVG path attributes are very large. Scan just the attributes required
        # for navigation rather than parsing geometry through HTMLParser.
        for match in re.finditer(r"""(?<![-\w:])(href|src|data-index|data-directory|data-news-feed|id)=(["'])(.*?)\2""", html):
            key, _, value = match.groups()
            if key == "id":
                self.ids.add(unescape(value))
            else:
                self.urls.append(unescape(value))


def public_url(name):
    base = 'https://the-punjab-index.cg1.workers.dev/'
    if name.endswith('index.html'):
        return base + name.removesuffix('index.html')
    return base + name.removesuffix('.html')


def language_alternates(name):
    filename = Path(name).name
    return {
        "en": public_url("index.html" if filename == "index.html" else "en/" + filename),
        "pa": public_url("pa/" + filename),
    }


def verify(root):
    output = root/"dist"
    indexable = set(json.loads((root/"indexable.json").read_text(encoding="utf8")))
    expected = json.loads((root/"release.json").read_text(encoding="utf8"))["files"]
    actual = {}
    pages = {}
    for path in output.rglob("*"):
        if path.is_symlink():
            raise ValueError("Symlink in release")
        if not path.is_file():
            continue
        name = path.relative_to(output).as_posix()
        actual[name] = hashlib.sha256(path.read_bytes()).hexdigest()
        if path.suffix==".html":
            html = path.read_text(encoding="utf8")
            if path.name in {"about.html", "sources-corrections.html", "editorial-policy.html"}:
                role = "ਮੁੱਖ ਸੰਪਾਦਕ" if name.startswith("pa/") else "Chief Editor"
                policy = path.name == "editorial-policy.html"
                if (role in html) != policy or re.search(r"mailto:|linkedin\.com/in/", html, re.I):
                    raise ValueError(f"Unexpected editorial disclosure on {name}")
                if policy and (name in indexable or "data-founder-note" in html):
                    raise ValueError(f"Policy indexing or byline error on {name}")
            if "editorial-policy.txt" in html:
                raise ValueError(f"Legacy policy link on {name}")
            if INTERNAL_COPY.search(html):
                raise ValueError(f"Internal publication language on {name}")
            noindex = bool(re.search(r'<meta\b[^>]*\bcontent="[^"]*\bnoindex\b', html, re.I))
            if noindex == (name in indexable):
                raise ValueError(f"Unexpected indexing policy on {name}")
            if name in indexable:
                canonical = re.findall(r'<link rel="canonical" href="([^"]+)">', html)
                alternate_pairs = re.findall(r'<link rel="alternate" hreflang="(en|pa)" href="([^"]+)">', html)
                if (canonical != [public_url(name)] or len(alternate_pairs) != 2
                        or dict(alternate_pairs) != language_alternates(name)
                        or len(re.findall(r'<meta name="description" content="[^"]+">', html)) != 1):
                    raise ValueError(f"Invalid canonical, language links or description on {name}")
                structured = re.search(r'<script type="application/ld\+json" id="publication-search-data">(.*?)</script>', html)
                if structured:
                    data = json.loads(structured[1])
                    if data.get("@context") != "https://schema.org" or not data.get("@graph"):
                        raise ValueError(f"Invalid structured data on {name}")
            parsed = References()
            parsed.feed(html)
            pages[name] = parsed
    if actual!=expected or not {"index.html","pa/index.html","404.html","_headers","robots.txt","en/editorial-policy.html","pa/editorial-policy.html"} <= actual.keys():
        raise ValueError("Static release differs from reviewed inventory")
    if "editorial-policy.txt" in actual or "/editorial-policy.txt /en/editorial-policy 301" not in (output/"_redirects").read_text().splitlines():
        raise ValueError("Missing legacy policy redirect")
    if not indexable <= actual.keys():
        raise ValueError("An indexable page is missing")
    sitemap = ET.parse(output/'sitemap.xml').getroot()
    urls = {node.text for node in sitemap.findall('{http://www.sitemaps.org/schemas/sitemap/0.9}url/{http://www.sitemaps.org/schemas/sitemap/0.9}loc')}
    if urls != {public_url(name) for name in indexable}:
        raise ValueError('Sitemap differs from the indexable page list')
    if 'X-Robots-Tag: noindex' in (output/'_headers').read_text(encoding='utf8'):
        raise ValueError('A global noindex header would block approved pages')
    forbidden = {"editorial","newsroom-local","content","data","design-review",".git","functions"}
    if (root/"functions").exists() or any(Path(n).parts[0] in forbidden or n.startswith("_worker.js") for n in actual):
        raise ValueError("Private or executable content in public inventory")
    branch = os.environ.get("CF_PAGES_BRANCH") or os.environ.get("WORKERS_CI_BRANCH")
    if branch and branch!="approved-preview":
        raise ValueError("Only approved-preview may deploy")
    for name,page in pages.items():
        for url in page.urls:
            ref = urlsplit(url)
            if ref.scheme or ref.netloc:
                continue
            relative = unquote(ref.path)
            key = posixpath.normpath(relative.lstrip("/") if relative.startswith("/")
                                     else posixpath.join(posixpath.dirname(name),relative))
            if key == ".":
                key = "index.html"
            if key not in actual and key+"/index.html" in actual:
                key += "/index.html"
            if key not in actual and not relative.endswith("/") and key + ".html" in actual:
                key += ".html"
            if key not in actual:
                raise ValueError(f"Broken link {name} -> {url}")
            if ref.fragment and key in pages and unquote(ref.fragment) not in pages[key].ids:
                raise ValueError(f"Broken anchor {name} -> {url}")


if __name__=="__main__":
    verify(ROOT)
    print("Verified static release inventory, local links and anchors")
