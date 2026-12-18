"""Apply only a freshly signed change to the existing fixed desk settings."""
import json
from hashlib import sha256
import re
import safety


def require(ok):
    if not ok:
        raise ValueError("Invalid or stale editorial controls")


def dates(value):
    require(type(value) is list and len(value)<=40)
    for t in value:
        require(type(t) is str and re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:00\+05:30",t))
        safety.instant(t)
    return value


def change(path,sig):
    old=json.loads(path.read_bytes())
    require(sig["action"]=="settings" and sig["topic"]=="controls" and not sig["target"])
    require(sig["hash"]==safety.digest({k:old[k] for k in ("pause","polls","exit_windows")}))
    data=sig["settings"]
    require(set(data)=={"pause","polls","exit_windows"} and type(data["pause"]) is bool)
    dates(data["polls"])
    windows=data["exit_windows"]
    require(type(windows) is list and len(windows)<=40)
    for pair in windows:
        require(len(dates(pair))==2 and safety.instant(pair[0])<safety.instant(pair[1]))
    require(any(old[k]!=v for k,v in data.items()))
    path.write_text(json.dumps({**old,**data},indent=2)+"\n",encoding="utf8",newline="\n")
