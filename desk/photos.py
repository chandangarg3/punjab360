"""Private image transport for approved cards. The desk never fetches a URL from a card."""
from base64 import b64decode
from hashlib import sha256
import re

import safety
from mobile_review import BOT, MARKER, OWNER_ID

SOURCE = re.compile(r"assets/editor-([a-f0-9]{64})\.jpg")
MAX_BYTES = 300 * 1024
CHUNK = re.compile(r"<!-- tpi-photo:([a-f0-9]{64}):([0-6]):([A-Za-z0-9+/]{2,60000}={0,2}) -->")


def require(ok):
    if not ok:
        raise ValueError("Invalid or unavailable editorial image")


def check_jpeg(data):
    """Accept only sanitized baseline JPEGs. No metadata, extra scans or trailing bytes."""
    require(len(data) <= MAX_BYTES and data.startswith(b"\xff\xd8"))
    p = 2
    size = None
    tables = set()
    while p + 4 <= len(data):
        code = data[p+1]
        length = int.from_bytes(data[p+2:p+4], "big")
        end = p+2+length
        require(data[p] == 255 and length >= 2 and end <= len(data))
        if code == 192:
            require(size is None and length == 17 and data[p+4] == 8 and data[p+9] == 3)
            size = (int.from_bytes(data[p+7:p+9],"big"), int.from_bytes(data[p+5:p+7],"big"))
            require(0 < min(size) <= max(size) <= 1600)
        elif code in (219,196):
            tables.add(code)
        elif code == 218:
            require(size and len(tables) == 2 and length == 12 and data[p+4] == 3)
            require(end+2 < len(data) and data[-2:] == b"\xff\xd9")
            require(not re.search(b"\xff(?![\x00\xd0-\xd7])", data[end:-2]))
            return size
        else:
            require(code == 221)
        p = end
    raise ValueError("Missing image scan")


def metadata(image):
    def text(value,limit):
        return (isinstance(value,str) and 0 < len(value) <= limit and value == value.strip()
                and not re.search(r"[<>\x00-\x1f\x7f@]",value))
    require(isinstance(image,dict) and isinstance(image.get("src"),str) and SOURCE.fullmatch(image["src"]))
    require(image.get("label") in ("own","archive","ai","licensed"))
    require(text(image.get("credit"),120) and text(image.get("permission"),300))
    alt=image.get("alt")
    require(isinstance(alt,list) and len(alt)==2 and all(text(t,240) for t in alt)
            and re.search("[a-zA-Z]",alt[0]) and re.search("[਀-੿]",alt[1]))
    require(all(type(image.get(field)) is bool for field in ("person","consent")))
    require(image["label"]!="own" or not image["person"] or image["consent"])
    require(all(type(image.get(field)) is int and 0<image[field]<=1600 for field in ("width","height")))
    return {k:image[k] for k in ("src","width","height","label","credit","permission","alt")}


def comment(inbox,number,comment_id):
    require(type(comment_id) is int and comment_id>0)
    path="/issues/comments/"+str(comment_id)
    row=inbox.api(path)
    url="https://api.github.com/repos/"+inbox.env["GITHUB_REPOSITORY"]+"/issues/"+str(number)
    require(row.get("id")==comment_id and row["user"]["id"]==OWNER_ID and row["issue_url"]==url)
    match=CHUNK.fullmatch(row["body"])
    require(match)
    return path, match


def load(inbox,sig,meta,card):
    """Call only after verifying the signed envelope, before fingerprinting the public item."""
    photo=meta.get("image")
    ids=sig.get("photos",[])
    if photo is None:
        require(not ids)
        return None
    image=metadata(photo)
    require(isinstance(ids,list) and 1<=len(ids)<=7 and len(set(ids))==len(ids))
    digest=SOURCE.fullmatch(image["src"])[1]
    pieces=[]
    for i,comment_id in enumerate(ids):
        _,part=comment(inbox,sig["issue"],comment_id)
        require(part[1]==digest and part[2]==str(i) and len(part[3])<=60000)
        pieces.append(part[3])
    data=b64decode("".join(pieces),validate=True)
    require(sha256(data).hexdigest()==digest and check_jpeg(data)==(image["width"],image["height"]))
    card["image"]=image
    return data


def write(root,manifest,card,payload):
    if payload is None:
        require("image" not in card)
        return
    name=card["image"]["src"]
    digest=sha256(payload).hexdigest()
    require(SOURCE.fullmatch(name) and SOURCE.fullmatch(name)[1]==digest)
    assets=root/"dist"/"assets"
    require(not assets.is_symlink())
    assets.mkdir(exist_ok=True)
    path=root/"dist"/name
    require(not path.is_symlink())
    if path.exists():
        require(sha256(path.read_bytes()).hexdigest()==digest)
    else:
        with path.open("xb") as out:
            out.write(payload)
    manifest["files"][name]=digest


def prune(root,manifest,remaining_cards):
    """Remove only verified editorial JPEGs no longer referenced by any retained card."""
    keep={r["image"]["src"] for r in remaining_cards if isinstance(r.get("image"),dict)
          and isinstance(r["image"].get("src"),str)}
    for name,digest in list(manifest["files"].items()):
        match=SOURCE.fullmatch(name)
        if match and name not in keep:
            path=root/"dist"/name
            require(not path.parent.is_symlink() and not path.is_symlink()
                    and match[1]==digest==sha256(path.read_bytes()).hexdigest())
            path.unlink()
            del manifest["files"][name]


def cleanup(inbox,sig):
    """Only delete owner-issued transport chunks on this exact private issue."""
    for i,cid in enumerate(sig.get("photos",[])):
        try:
            path,part=comment(inbox,sig["issue"],cid)
            require(part[2]==str(i))
            inbox.api(path,"DELETE")
        except Exception:
            print("::warning::Private image cleanup pending")


def cleanup_expired(inbox,issues,now):
    """Bounded retry for interrupted transfers after the review deadline."""
    candidates=[issue for issue in issues if issue.get("comments",0)>0
                and issue.get("user",{}).get("login")==BOT and issue["user"].get("id")==41898282
                and not issue.get("pull_request") and MARKER.search(issue.get("body") or "")
                and safety.expired(issue["created_at"],now)]
    if not candidates or not inbox.restricted():
        return
    for issue in candidates[:3]:
        try:
            number=int(issue["number"])
            for row in inbox.api(f"/issues/{number}/comments?per_page=50"):
                if row["user"]["id"]==OWNER_ID and CHUNK.fullmatch(row["body"]):
                    path,_=comment(inbox,number,row["id"])
                    inbox.api(path,"DELETE")
        except Exception:
            print("::warning::Expired image cleanup pending")
