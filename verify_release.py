"""Verify the inventory and all local links in the static public review release."""
import hashlib
from html import unescape
import re
import posixpath
import json
import os
from pathlib import Path
from urllib.parse import unquote,urlsplit

ROOT = Path(__file__).resolve().parent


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


def verify(root):
    output = root/"dist"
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
            if 'name="robots" content="noindex, nofollow"' not in html or "Development preview" not in html:
                raise ValueError(f"Missing preview controls on {name}")
            parsed = References()
            parsed.feed(html)
            pages[name] = parsed
    if actual!=expected or not {"index.html","pa/index.html","404.html","_headers","robots.txt"} <= actual.keys():
        raise ValueError("Static release differs from reviewed inventory")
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
            if key not in actual:
                raise ValueError(f"Broken link {name} -> {url}")
            if ref.fragment and key in pages and unquote(ref.fragment) not in pages[key].ids:
                raise ValueError(f"Broken anchor {name} -> {url}")


if __name__=="__main__":
    verify(ROOT)
    print("Verified static release inventory, local links and anchors")
