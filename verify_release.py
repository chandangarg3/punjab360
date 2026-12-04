"""Cloudflare Pages build check for the dedicated static review repository."""
import hashlib
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def verify(root):
    output = root / "dist"
    manifest = json.loads((root / "release.json").read_text(encoding="utf8"))
    expected = manifest["files"]
    actual = {}
    for path in output.rglob("*"):
        if path.is_symlink():
            raise ValueError("Symlink in release")
        if path.is_file():
            actual[path.relative_to(output).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    if actual != expected or not {"index.html", "pa/index.html", "404.html", "_headers", "robots.txt"} <= actual.keys():
        raise ValueError("Static release differs from the reviewed inventory")
    if (root / "functions").exists() or any(n.startswith("_worker.js") for n in actual):
        raise ValueError("Static Pages project cannot contain executable handlers")
    if os.environ.get("CF_PAGES") and os.environ.get("CF_PAGES_BRANCH") != "approved-preview":
        raise ValueError("Only approved-preview may deploy")
    for name in actual:
        if name.endswith(".html"):
            html = (output / name).read_text(encoding="utf8")
            if 'name="robots" content="noindex, nofollow"' not in html or "Development preview" not in html:
                raise ValueError(f"Missing preview controls on {name}")


if __name__ == "__main__":
    verify(ROOT)
    print("Verified static review release")
