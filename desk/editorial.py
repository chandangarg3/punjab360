"""Private Chief Editor requests. No publication command travels through this route."""
from base64 import urlsafe_b64encode
from hashlib import sha256
from pathlib import Path
from urllib.parse import urlsplit, urldefrag
import json
import os
import re

import console_review as handoff
from console_review import require
import mobile_review as mobile
import rechecks
import safety
import withdraw

REQUEST = "[Console requests]"
SNAPSHOT = "[Console snapshot]"
CONTEXT = re.compile(r"\n<!-- tpi-context:([\w-]{1,9000}) -->\n")
ROOT = Path(__file__).parent
CACHE = ".console-leads.json"
TOPICS = {"politics", "elections", "statistics", "economy"}


def epoch(value):
    return int(safety.instant(value).timestamp()) if value else None


def safe_link(url):
    try:
        p=urlsplit(url)
        return (len(url)<=550 and not re.search(r'[\s<>"\\\x00-\x1f]',url)
                and p.scheme=="https" and p.hostname and not p.username and not p.password
                and not p.port and p.path.strip("/"))
    except ValueError:
        return False


def leads(review,disputed,seen):
    found={}
    for row in review:
        url=row["url"]
        if (url in seen or url in disputed or not safe_link(url) or row["topic"] not in TOPICS
                or row["title"].startswith("Check ") or rechecks.ALERT.search(row["title"])):
            continue
        title=" ".join(re.findall(r"[\w\u0a00-\u0a7f]+",row["title"])[:9])[:90]
        if title:
            found[row["ref"]]=dict(id=row["ref"],hash=safety.digest(row),title=title,url=url,
                                  date=row["date"],name=row["publisher"],topic=row["topic"],
                                  tier=safety.tier(row["title"]))
    return sorted(found.values(),key=lambda x:x["date"],reverse=True)[:60]


def journal(state,event,card,at,content="",note=""):
    key=safety.digest([event,str(card),at,content])
    history=state.setdefault("editor_events",[])
    if not any(e["id"]==key for e in history):
        history.append(dict(id=key,at=at,event=event,card=str(card),hash=content,note=note))
        del history[:-240]


def books(root,desk):
    feed=withdraw.read_js(root/"dist"/desk.FEED)
    # Built-in text can take precedence over rolling text sharing its ID.
    rows={r["id"]:r for r in feed["items"]+withdraw.builtin(root)}
    return feed,rows


def published(state,rows):
    out=[]
    for key,row in rows.items():
        checks=[state.get("checks",{}).get(safety.digest([key,urldefrag(s["url"])[0]]),{})
                for s in row.get("sources",[])]
        last=max((epoch(c["last"]) for c in checks if c.get("last")),default=None)
        if any(c.get("unavailable") for c in checks):
            status="unavailable"
        elif last and all(c.get("last") for c in checks):
            status="checked"
        else:
            status="unchecked"
        out.append(dict(id=key,hash=safety.fingerprint(row),title=row["title"],date=row["date"],
                        topic=row["category"],status=status,last=last))
    return sorted(out,key=lambda r:r["date"],reverse=True)


def changes(state,rows,now):
    at=int(now.timestamp())
    for key,data in state.get("published",{}).items():
        if epoch(data.get("at"))==at:
            journal(state,"published",key,at,data["hash"])
    for key,data in state.get("held",{}).items():
        if epoch(data.get("at"))==at and not data["reason"].startswith("Chief Editor"):
            journal(state,"recheck_fail",key,at,state.get("published",{}).get(key,{}).get("hash",""))
    for row in published(state,rows):
        if row["last"]==at and row["status"]=="checked":
            journal(state,"recheck_pass",row["id"],at,row["hash"])


def collect_index(root,state,review,disputed,items,health,now):
    if not os.getenv("CONSOLE_REQUEST_ISSUE"):
        return
    rows={r["id"]:r for r in items+withdraw.builtin(root)}
    state["editor_scan_failed"]=not health or any(not r["ok"] for r in health)
    changes(state,rows,now)
    seen={s["url"] for row in rows.values() for s in row["sources"]}
    private=leads(review,disputed,seen)
    (root/CACHE).write_text(json.dumps(private),encoding="utf8")


def page_body(data):
    value=json.dumps(data,ensure_ascii=False,separators=(",",":"))
    return value.replace("@",r"\u0040").replace("<",r"\u003c").replace(">",r"\u003e")


def pages(index):
    keys=("published","leads","events")
    head={k:v for k,v in index.items() if k not in keys}
    empty={**head,**{k:[] for k in keys}}
    chunks=[]
    for k in keys:
        for row in index[k]:
            if not chunks or len(page_body(chunks[-1]).encode())+len(page_body(row).encode())>54000:
                chunks.append({**head,**{t:[] for t in keys}})
            chunks[-1][k].append(row)
    for i,chunk in enumerate(chunks or [empty],1):
        body=page_body(dict(chunk,page=i,pages=max(1,len(chunks))))
        require(len(body.encode())<=55000)
        yield body


def snapshot(root,now,inbox,desk):
    """Only publish this private index after the release push succeeds."""
    if not os.getenv("CONSOLE_REQUEST_ISSUE") or not inbox.restricted():
        return
    recent=inbox.recent()
    existing={}
    for i in recent:
        title=i.get("title","")
        if (re.fullmatch(r"\[Console snapshot\](?: [0-9]+)?",title) and i.get("state")=="open"
                and i["user"]["id"]==41898282 and i["user"]["login"]==mobile.BOT and "pull_request" not in i):
            require(title not in existing)
            existing[title]=i
    state=json.loads((root/"desk-state.json").read_bytes())
    controls=json.loads((ROOT/"controls.json").read_bytes())
    _,rows=books(root,desk)
    cache=root/CACHE
    private=[]
    if cache.is_file():
        private=json.loads(cache.read_bytes())
        cache.unlink()
    else:
        # A request between scans must not discard the last known leads.
        for i in existing.values():
            private.extend(json.loads(i["body"]).get("leads",[]))
    seen={s["url"] for row in rows.values() for s in row["sources"]}
    private=[r for r in private if r["url"] not in seen and desk.recent(r["date"],now.date(),7)]
    for i in recent:
        if (i.get("user",{}).get("id")!=41898282 or i["user"].get("login")!=mobile.BOT
                or "pull_request" in i or not mobile.MARKER.search(i.get("body") or "")):
            continue
        if i["title"].startswith("[Expired] "):
            journal(state,"expired",i["number"],epoch(i["created_at"])+172800)
        elif mobile.bot_card(i):
            label="sensitive" if " · Tier C · " in i["body"] else "routine"
            journal(state,"created",i["number"],epoch(i["created_at"]),note=label)
    index=dict(at=int(now.timestamp()),leads=private,published=published(state,rows),
               scanFailed=state.get("editor_scan_failed",False),
               events=sorted(state.get("editor_events",[]),key=lambda r:r["at"])[-160:],
               pause=controls["pause"],polls=controls["polls"],exit_windows=controls["exit_windows"])
    chunks=list(pages(index))
    # Write the first page last. Readers reject incomplete batches.
    for n in reversed(range(1,len(chunks)+1)):
        name=SNAPSHOT if n==1 else f"{SNAPSHOT} {n}"
        old=existing.pop(name,None)
        if old:
            inbox.api("/issues/"+str(old["number"]),"PATCH",dict(body=chunks[n-1]))
        else:
            inbox.api("/issues","POST",dict(title=name,body=chunks[n-1]))
    for old in existing.values():
        inbox.api("/issues/"+str(old["number"]),"PATCH",dict(state="closed"))


def inspect(inbox,now):
    env=inbox.env
    require(env["GITHUB_EVENT_NAME"]=="issues" and env["GITHUB_ACTOR"]==env["GITHUB_TRIGGERING_ACTOR"]==inbox.owner
            and env["GITHUB_RUN_ATTEMPT"]=="1" and inbox.event["action"]=="edited"
            and inbox.event["sender"]["id"]==mobile.OWNER_ID and inbox.restricted())
    number=int(os.environ["CONSOLE_REQUEST_ISSUE"])
    path="/issues/"+str(number)
    current=inbox.api(path)
    for row in [inbox.event["issue"],current]:
        require(row["number"]==number and row["user"]["id"]==mobile.OWNER_ID and row["title"]==REQUEST
                and row["state"]=="open" and "pull_request" not in row)
    require("body" in inbox.event["changes"] and current["body"]==inbox.event["issue"]["body"]
            and current["updated_at"]==inbox.event["issue"]["updated_at"])
    marker=re.fullmatch(r"<!-- tpi-request:(\S+) -->",current["body"])
    require(marker)
    sig=handoff.signed(marker[1])
    require(sig["type"]=="request" and sig["repo"]==handoff.REPO and sig["issue"]==number
            and sig["action"] in ("draft","correct","pull","remove","new","settings")
            and re.fullmatch(r"[\w-]{32,64}",sig["op"],re.ASCII)
            and sig["at"]<=now.timestamp()<sig["until"]<=sig["at"]+900)
    handoff.device(inbox,sig)
    return sig


def context(sig,now,sources):
    key=safety.digest([sig["action"],sig["op"],sig["target"],sig["hash"]])[:24]
    ctx=dict(action=sig["action"],target=sig["target"],topic=sig["topic"],date=str(now.date()),
             key=key,sources=sources)
    ctx["stamp"]=safety.digest([ctx,sig["hash"]])[:32]
    return ctx


def form(ctx,previous=None):
    data=urlsafe_b64encode(json.dumps(ctx,ensure_ascii=False,separators=(",",":")).encode()).decode().rstrip("=")
    require(len(data)<=9000)
    reasons={"new":"Add original evidence and independent support.",
             "draft":"Check the lead against the primary record.",
             "correct":"Check the previous version and explain the correction in both editions.",
             "pull":"The original was pulled back for review. Check the replacement and explain the change."}
    old=previous or {}
    title=old.get("title",["—","—"])
    brief=old.get("summary",["—","—"])
    return (f"**The Punjab Index** · Chief Editor · Tier C · {ctx['topic'].title()}\n\n{reasons[ctx['action']]}\n\n"
            f"<!-- tpi-context:{data} -->\n\n### English\n{title[0]}\n\n{brief[0]}\n\n"
            f"### ਪੰਜਾਬੀ\n{title[1]}\n\n{brief[1]}\n\n### Decision\nChief Editor console only.\n\n"
            f"<!-- tpi-review:{ctx['key']}:{ctx['stamp']} -->")


def find_lead(desk,now,target,digest,seen):
    disputed=set()
    readers=set(desk.READERS)
    _,review,_=desk.scan(desk.collect(only=readers),now.date(),disputed=disputed,only=readers)
    row=next((r for r in leads(review,disputed,seen) if r["id"]==target),None)
    require(row and row["hash"]==digest)
    return row


def suppress(root,manifest,state,feed,row,now,action):
    key=row["id"]
    rechecks.hold(state,key,now,"Chief Editor "+action)
    state["held"][key]["notified"]=True
    journal(state,"withdrawn",key,int(now.timestamp()),safety.fingerprint(row))
    feed["items"]=[r for r in feed["items"] if r["id"]!=key]
    feed["withdrawn"]=sorted(state["held"])
    withdraw.remove(root,manifest,set(state["held"]))


def original_sources(old):
    # The exact original stays in release history. Current primary/supporting links
    # must be supplied again by the editor, including on a second correction.
    named={}
    for s in old["sources"]:
        name=s["name"]
        if name in ("Primary record","Supporting record") or not safe_link(s["url"]):
            continue
        named.setdefault(name,dict(name=name,url=s["url"],date=s.get("date",old["date"])))
    return list(named.values())[:3]


def request(root,now,inbox,desk):
    sig=inspect(inbox,now)
    op,action,target=sig["op"],sig["action"],sig["target"]
    state_path=root/"desk-state.json"
    state=json.loads(state_path.read_bytes())
    requests=state.setdefault("editor_requests",{})
    require(op not in requests)
    entry=requests[op]=dict(action=action,target=target,hash=sig["hash"],at=int(now.timestamp()))
    feed,rows=books(root,desk)
    manifest=json.loads((root/"release.json").read_bytes())
    require(sha256((root/"dist"/desk.FEED).read_bytes()).hexdigest()==manifest["files"][desk.FEED])
    old=None
    sources=[]
    if action=="settings":
        import desk_controls
        desk_controls.change(ROOT/"controls.json",sig)
        journal(state,"pause","controls",int(now.timestamp()),note="on" if sig["settings"]["pause"] else "off")
    elif action=="draft":
        seen={s["url"] for row in rows.values() for s in row["sources"]}
        row=find_lead(desk,now,target,sig["hash"],seen)
        require(sig["topic"]==row["topic"])
        sources=[{k:row[k] for k in ("name","url","date")}]
    elif action=="new":
        require(not target and not sig["hash"] and sig["topic"] in TOPICS)
    else:
        old=rows.get(target)
        require(old and target not in state["held"] and safety.fingerprint(old)==sig["hash"])
        if action in ("pull","remove"):
            suppress(root,manifest,state,feed,old,now,action)
            state["election_changes"]=[]
            handoff.write_feed(root,manifest,feed,desk)
        sources=original_sources(old)
    if action not in ("settings","remove"):
        try:
            require(sig["topic"] in TOPICS and (not old or old["category"]==sig["topic"]))
            ctx=context(sig,now,sources)
            body=form(ctx,old)
            require(len(body)<13000)
            issue=inbox.api("/issues","POST",dict(title=mobile.PREFIX+"Editorial draft "+ctx["key"],body=body,
                                                  assignees=[inbox.owner]))
            require(mobile.bot_card(issue) and [a["id"] for a in issue["assignees"]]==[mobile.OWNER_ID])
            entry.update(issue=issue["number"],context=safety.digest(ctx),key=ctx["key"])
            journal(state,"created",issue["number"],epoch(issue["created_at"]),note="sensitive")
        except Exception:
            if action!="pull":
                raise
            print("::warning::Withdrawal prepared. Could not open a replacement card.")
    state_path.write_text(json.dumps(state,sort_keys=True,indent=2)+"\n",encoding="utf8",newline="\n")


def finish(root,now,inbox,desk,pushed):
    sig=inspect(inbox,now)
    record=json.loads((root/"desk-state.json").read_bytes())["editor_requests"][sig["op"]]
    require(all(record[k]==sig[k] for k in ("action","target","hash")))
    if pushed:
        inbox.api("/issues/"+str(sig["issue"]),"PATCH",dict(body="Processed "+sig["op"]))
    else:
        desk.guard(root,now)


def replacement(root,manifest,state,feed,records,now,desk,sig,front,meta,fields):
    """Verify the immutable source context and allowlist the new public copy."""
    marker=CONTEXT.search(front)
    require(marker and sig["tier"]=="C")
    ctx=handoff.unpack(marker[1])
    entry=next((v for v in state.get("editor_requests",{}).values() if v.get("issue")==sig["issue"]),None)
    require(entry and entry["context"]==safety.digest(ctx) and ctx["key"]==sig["key"] and ctx["stamp"]==sig["stamp"])
    old=next((r for r in records if r["id"]==ctx["target"]),None)
    if ctx["action"]=="draft":
        seen={s["url"] for r in records for s in r["sources"]}
        find_lead(desk,now,entry["target"],entry["hash"],seen)
    elif ctx["action"]=="correct":
        require(old and safety.fingerprint(old)==entry["hash"] and old["id"] not in state["held"])
    elif ctx["action"]=="pull":
        require(old is None and entry["target"] in state["held"])
    else:
        require(ctx["action"]=="new")
    primary=meta.get("primary","")
    source_list=list(ctx["sources"])
    require(safe_link(primary))
    support=meta.get("supporting","")
    if not source_list:
        require(safe_link(support) and urlsplit(support).hostname!=urlsplit(primary).hostname)
    else:
        require(not support)
    refs=[*source_list,dict(name="Primary record",url=primary)]
    if support:
        refs.append(dict(name="Supporting record",url=support))
    require(len({s["url"] for s in refs})>=2)
    topic=ctx["topic"]
    # The evidence checklist is mandatory. User-entered URLs are references only.
    fields["DESK_TOPIC"]=topic
    evidence=[desk.review_entry(s["name"],topic,ctx["date"],"Editorial record",s["url"]) for s in refs]
    card=desk.validate_copy(evidence,[r["ref"] for r in evidence],fields)
    card.update(id="editor-"+sig["key"],sources=refs)
    if ctx["action"] in ("correct","pull"):
        note=meta.get("correction")
        require(isinstance(note,list) and len(note)==2 and all(isinstance(t,str) and t.strip()==t and
                0<len(t)<=360 and len(t.split())<=80 and not re.search(r"[<>\x00-\x1f]|https?://",t) for t in note)
                and re.search("[a-zA-Z]",note[0]) and re.search("[਀-੿]",note[1])
                and handoff.figures(note[0])==handoff.figures(note[1]))
        require(not safety.premature(" ".join(note)))
        card["correction"]=dict(date=ctx["date"],text=note)
    # Establish only allowed automated baselines. Never probe arbitrary editor URLs.
    source_card=dict(card,sources=source_list)
    require(card["id"] not in rechecks.check(state,[],[source_card],now,set(),get=rechecks.probe))
    for source in source_list:
        url=urldefrag(source["url"])[0]
        if rechecks.target(url):
            baseline=state["checks"][safety.digest([card["id"],url])]
            require(baseline.get("hash") and not baseline.get("unavailable"))
    return card,ctx


def accepted(root,manifest,state,feed,records,now,card,ctx):
    at=int(now.timestamp())
    if ctx and ctx["action"] in ("correct","pull"):
        original=ctx["target"]
        if ctx["action"]=="correct":
            old=next(r for r in records if r["id"]==original)
            suppress(root,manifest,state,feed,old,now,"correct")
        require(original not in state.setdefault("superseded",{}))
        state["superseded"][original]=card["id"]
        journal(state,"corrected",card["id"],at,safety.fingerprint(card))
    journal(state,"published",card["id"],at,safety.fingerprint(card))
