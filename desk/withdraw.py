"""Remove a withdrawn item from the public feed, built-in copy and no-script edition."""
from hashlib import sha256
from html import escape
import json
import re

BUILTIN = "assets/news-briefs.js"


def read_js(path):
    return json.loads(path.read_text(encoding="utf8").partition("=")[2].strip().removesuffix(";"))


def builtin(root):
    file = root/"dist"/BUILTIN
    return read_js(file) if file.is_file() else []


def write(root, inventory, name, payload):
    (root/"dist"/name).write_bytes(payload)
    inventory["files"][name] = sha256(payload).hexdigest()


def remove(root, inventory, held):
    old = builtin(root)
    removed = [r for r in old if r["id"] in held]
    if not removed:
        return
    kept = [r for r in old if r["id"] not in held]
    data = json.dumps(kept, ensure_ascii=True).replace("<", "\\u003c")
    write(root,inventory,BUILTIN,("window.punjabNewsBriefs="+data+";\n").encode())
    for page in ["index.html","en/index.html","pa/index.html","en/newsroom.html","pa/newsroom.html"]:
        path = root/"dist"/page
        if not path.is_file():
            continue
        html = path.read_text(encoding="utf8")
        lang = int(page.startswith("pa/"))
        for row in removed:
            title = escape(row["title"][lang])
            if 'data-lead="'+row["id"]+'"' in html:
                html = html.replace('data-lead="'+row["id"]+'"','data-lead=""')
                html = re.sub(r'<article id="lead-story"[^>]*>.*?</article>',
                              '<div id="lead-story"></div>',html,flags=re.S)
                html = re.sub(r'<a class="mast-headline"[^>]*>.*?</a>', '', html,flags=re.S)
            html = re.sub(r'<div><p class="news-meta">[^<]*<time[^>]*>[^<]*</time></p><h3>'
                          +re.escape(title)+r'</h3>.*?</div>', '', html,flags=re.S)
            if "<h3>"+title+"</h3>" in html or "<h2>"+title+"</h2>" in html:
                raise ValueError("Unexpected static news markup")
        write(root,inventory,page,html.encode("utf8"))
