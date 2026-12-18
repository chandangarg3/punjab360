"""Authenticated issue handoff. Story copy remains in the private card until release."""
from base64 import urlsafe_b64decode
from datetime import datetime
from functools import lru_cache
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess

import mobile_review as mobile
import photos
import rechecks
import safety
import withdraw
from feeds import IST

COMMAND = "\n<!-- tpi-approve:"
REPO = 1483152942
VERIFY = """
const {verify,createPublicKey}=require('node:crypto');
const {key,packet}=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
const pk=createPublicKey({format:'der',type:'spki',key:Buffer.from(key,'base64url')});
const [data,sig]=packet.split('.');
if(Buffer.from(sig,'base64url').toString('base64url')!==sig)process.exit(1);
if(pk.asymmetricKeyType!=='ed25519'|| !verify(null,Buffer.from(data),pk,Buffer.from(sig,'base64url')))process.exit(1);
"""


def require(test):
    if not test:
        raise ValueError("Console decision unavailable, stale or inconsistent")


def unpack(data):
    return json.loads(urlsafe_b64decode(data+"="*(-len(data)%4)))


def signed(packet):
    key=os.getenv("CONSOLE_PUBLIC_KEY","")
    require(key and re.fullmatch(r"[\w-]{1,4000}\.[\w-]{86}",packet,re.ASCII))
    verify(key,packet)
    return unpack(packet.split(".")[0])


@lru_cache(maxsize=128)
def verify(key,packet):
    # One verification per unique signed packet in this desk process.
    result=subprocess.run(["node","-e",VERIFY],input=json.dumps(dict(key=key,packet=packet)),
                          text=True,capture_output=True,timeout=6,check=False)
    require(result.returncode==0)


def sha(s):
    return sha256(s.encode()).hexdigest()


def normalized(text):
    return text.replace("\r\n","\n")


def inspect(inbox,now):
    body=inbox.current()
    require(body and inbox.env["GITHUB_EVENT_NAME"]=="issues" and inbox.restricted())
    front,packet=body.split(COMMAND)
    require(packet.endswith(" -->"))
    packet=packet[:-4]
    sig=signed(packet)
    issue=inbox.event["issue"]
    require([a["id"] for a in issue["assignees"]]==[mobile.OWNER_ID])
    before=normalized(inbox.event["changes"]["body"]["from"])
    require(sig["type"]=="approve" and sig["repo"]==REPO and sig["issue"]==issue["number"]
            and sig["body"]==sha(front) and sig["revision"]==sha(before)
            and sig["checked"]==[True]*8 and all(v is True for v in sig["checked"])
            and sig["tier"] in ("B","C") and re.fullmatch("[a-zA-Z0-9_-]{32,64}",sig["op"])
            and sig["at"]<=now.timestamp()<sig["until"]<=sig["at"]+900
            and not safety.expired(issue["created_at"],now))
    device(inbox,sig)
    # The exact saved revision must be the one that was presented for confirmation.
    saved=before.split("\n<!-- tpi-edit:")
    require(len(saved)==2 and saved[1].endswith(" -->") and front.split("\n<!-- tpi-edit:")[0]==saved[0])
    meta=unpack(saved[1][:-4])
    require(meta["mode"]=="saved")
    marker=mobile.MARKER.search(front)
    require(marker and (marker[1],marker[2])==(sig["key"],sig["stamp"]))
    return front,packet,sig,meta


def device(inbox,sig):
    control_number=int(os.environ["CONSOLE_DEVICE_ISSUE"])
    control=inbox.api("/issues/"+str(control_number))
    require(control["number"]==control_number and control["state"]=="open" and not control.get("pull_request")
            and control["user"]["id"]==mobile.OWNER_ID and control["title"]=="[Console device]")
    match=re.fullmatch(r"<!-- tpi-device:(\S+) -->",control["body"])
    require(match and signed(match[1])==dict(type="device",repo=REPO,issue=control_number,generation=sig["generation"]))


def permitted(card,state):
    key=card["id"]
    receipt=state.get("receipts",{}).get(key)
    if not receipt:
        return False
    sig=signed(receipt)
    return (sig["type"]=="approve" and sig["repo"]==REPO and "editor-"+sig["key"]==key
            and sig["content"]==safety.fingerprint(card)
            and safety.matches(card,state["approvals"][key],sig["stamp"]))


def figures(s):
    text=re.sub(r"(?<=\d),(?=\d)","",s.translate(str.maketrans("੦੧੨੩੪੫੬੭੮੯","0123456789")))
    return sorted(re.findall(r"[+-]?[0-9]+(?:\.[0-9]+)?",text))


def publish(root,now,inbox,desk):
    import editorial
    front,packet,sig,meta=inspect(inbox,now)
    feed=withdraw.read_js(root/"dist"/desk.FEED)
    manifest=json.loads((root/"release.json").read_bytes())
    require(sha256((root/"dist"/desk.FEED).read_bytes()).hexdigest()==manifest["files"][desk.FEED])
    state_path=root/"desk-state.json"
    state=json.loads(state_path.read_bytes())
    controls=json.loads((Path(__file__).parent/"controls.json").read_bytes())
    records=withdraw.builtin(root)+feed["items"]
    key="editor-"+sig["key"]
    require(key not in state.get("published",{}) and key not in state.get("held",{}))
    match=re.search(r"\n### English\n([^\n]+)\n\n([^\n]+)\n\n### ਪੰਜਾਬੀ\n([^\n]+)\n\n([^\n]+)\n\n### Decision\n",front)
    require(match)
    fields=dict(TITLE_EN=match[1],TEXT_EN=match[2],TITLE_PA=match[3],TEXT_PA=match[4])
    ctx=None
    if editorial.CONTEXT.search(front):
        card,ctx=editorial.replacement(root,manifest,state,feed,records,now,desk,sig,front,meta,fields)
        sensitive=True
    else:
        card,sensitive=paired(desk,records,sig,now,fields,state,meta)
    require(card["category"]!="elections" or not safety.silent(controls,now))
    require(all(figures(a)==figures(b) for a,b in [card["title"],card["summary"]]))
    primary=meta.get("primary","")
    payload=photos.load(inbox,sig,meta,card)
    require(sig["content"]==safety.fingerprint(card))
    proof=safety.save_decision(state,card,datetime.fromtimestamp(sig["at"],IST),chief=True,
        created=inbox.event["issue"]["created_at"],evidence=sig["stamp"],primary=[primary] if primary else [],
        sensitive=sensitive,read_primary=sig["read"] is True,confirmation="PUBLISH" if sig["typed"] is True else "")
    require(proof["tier"]==sig["tier"])
    state.setdefault("receipts",{})[key]=packet
    require(permitted(card,state))
    editorial.accepted(root,manifest,state,feed,records,now,card,ctx)
    feed["items"].insert(0,dict(card,desk=True))
    state["election_changes"]=[key] if card["category"]=="elections" else []
    rechecks.record(state,[card],now)
    photos.write(root,manifest,card,payload)
    write_feed(root,manifest,feed,desk)
    state_path.write_text(json.dumps(state,sort_keys=True,indent=2)+"\n",encoding="utf8",newline="\n")


def paired(desk,records,sig,now,fields,state,meta):
    key="editor-"+sig["key"]
    # Reconstruct the proposal with the same permitted readers. No user-supplied URL is fetched.
    pool,disputed=[],set()
    readers={desk.TRIBUNE,desk.ABP,desk.ABP_STATE}
    _,review,health=desk.scan(desk.collect(only=readers),now.date(),evidence=pool,disputed=disputed,only=readers)
    require({h["name"] for h in health if h["ok"]}>={desk.TRIBUNE,desk.ABP,desk.ABP_STATE})
    seen={s["url"] for r in records for s in r["sources"]}
    p=mobile.proposals(review,pool,seen,now.date()).get(sig["key"])
    require(p and p["stamp"]==sig["stamp"] and not any(u in disputed for _,_,u in p["links"]))
    fields["DESK_TOPIC"]=p["topic"]
    card=desk.validate_copy(review,p["ids"],fields)
    card.update(id=key,sources=[dict(name=n,date=d,url=u) for n,d,u in p["links"]])
    # Start both known publisher baselines before handoff. User-entered URLs are
    # excluded from this network step. Subsequent checks use the existing schedule.
    require(key not in rechecks.check(state,[],[card],now,disputed,get=rechecks.probe))
    for source in card["sources"]:
        baseline=state["checks"][safety.digest([key,source["url"]])]
        require(baseline.get("hash") and not baseline.get("unavailable"))
    primary=meta.get("primary","")
    if primary:
        require(len(primary)<=550 and primary.startswith("https://") and not re.search(r'[\s<>"\\]',primary))
        card["sources"].append(dict(name="Primary record",url=primary))
    return card,p["tier"]=="C" or meta.get("privatePerson") is True or sig["tier"]=="C"


def write_feed(root,manifest,feed,desk):
    photos.prune(root,manifest,feed["items"]+withdraw.builtin(root))
    payload="window.punjabNews = "+json.dumps(feed,ensure_ascii=True,separators=(",",":")).replace("<","\\u003c")+";\n"
    withdraw.write(root,manifest,desk.FEED,payload.encode("ascii"))
    (root/"release.json").write_bytes((json.dumps(manifest,indent=2)+"\n").encode())


def before_push(root,now,inbox,desk):
    _,packet,sig,_=inspect(inbox,now)
    state=json.loads((root/"desk-state.json").read_bytes())
    key="editor-"+sig["key"]
    require(state["receipts"].get(key)==packet and key not in state["held"])
    desk.guard(root,now)
    require(any(r["id"]==key and permitted(r,state) for r in withdraw.read_js(root/"dist"/desk.FEED)["items"]))


def acknowledge(inbox):
    # Acknowledgement follows a successful push. The CDN may still be serving the previous release.
    body=inbox.current()
    if body and COMMAND in body:
        sig=signed(body.split(COMMAND)[1][:-4])
        inbox.api(inbox.path,"PATCH",dict(title="[Released] "+mobile.MARKER.search(body)[1]))
        photos.cleanup(inbox,sig)
