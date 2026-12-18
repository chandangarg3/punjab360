"""Private drafts and rejections. Only the separate signed console path can approve."""
from base64 import urlsafe_b64encode
from collections import defaultdict
from datetime import date, timedelta
from hashlib import sha256
from pathlib import Path
from urllib.request import Request, build_opener, HTTPRedirectHandler
import json
import os
import re
import sys

import corroborate as facts
import safety
from sources import TRIBUNE, ABP

OWNER_ID = 98130776
BOT = "github-actions[bot]"
PREFIX = "[Review] "
MARKER = re.compile(r"<!-- tpi-review:([a-f0-9]{24}):([a-f0-9]{32}) -->")
APPROVE = "Approve both editions for publication. I checked the sources, rights and sensitive claims."
HOLD = "Hold for more evidence"
REJECT = "Reject this story"
OPTIONS = (APPROVE,HOLD,REJECT)
REPLIES = {"approve":APPROVE, "reject":REJECT}
EMAIL = ("### Reply by email\n"
         "After checking both sources and both editions, reply to this email with just **APPROVE** to publish "
         "the unchanged draft or **REJECT** to decline it. Remove your signature. Keep this email private. "
         "Approval confirms you checked the evidence, rights and sensitive claims. "
         "To edit or hold, open the private review card.\n\n")


def digest(value):
    return sha256(json.dumps(value,sort_keys=True,ensure_ascii=False).encode()).hexdigest()


def topics(row):
    """Private drafts only. Never interpolate a publisher's headline or story text."""
    en = row["publisher"] == TRIBUNE
    t = facts.text(row)
    if safety.premature(t) or re.search(r"\b(?:retracted|correction|fake|false|denied)\b|ਖੰਡਨ|ਸੋਧ|ਝੂਠ",t,re.I):
        return
    for key,values in facts.facts(row):
        category,title,summary = facts.copy(key,values)
        yield (key,values), (category,title,summary,
            "Review both reports. Check dates, original reporting and any dispute before a console decision.")
    # Editorial prompts use only matched facts. Never infer delivery from a proposal.
    if en:
        fiscal = re.search(r"\bPunjab (?:government |govt |finance minister )?(?:presents|tables|presented|tabled) (?:the |its )?(?:state )?budget\b",t,re.I)
        rolls = re.search(r"\bPunjab\b",t) and re.search(r"\b(?:draft electoral rolls?|draft voter lists?) (?:were |have been )?(?:released|published)\b",t,re.I)
    else:
        fiscal = "ਪੰਜਾਬ" in t and re.search(r"ਬਜਟ (?:ਪੇਸ਼|ਪੇਸ਼) ਕੀਤਾ",t)
        rolls = "ਪੰਜਾਬ" in t and re.search(r"(?:ਡਰਾਫਟ|ਮੁੱਢਲੀ) ਵੋਟਰ ਸੂਚੀ (?:ਪ੍ਰਕਾਸ਼ਿਤ|ਜਾਰੀ)",t)
    if fiscal:
        yield ("budget",row["date"]), ("economy",
            ["Punjab presents its state budget","ਪੰਜਾਬ ਦਾ ਬਜਟ ਪੇਸ਼ ਹੋਇਆ"],
            ["Punjab’s budget presentation was reported by The Tribune and ABP Sanjha. The proposals set out planned spending. Actual expenditure will be recorded in the accounts.",
             "ਦਿ ਟ੍ਰਿਬਿਊਨ ਅਤੇ ਏਬੀਪੀ ਸਾਂਝਾ ਮੁਤਾਬਕ ਪੰਜਾਬ ਦਾ ਬਜਟ ਪੇਸ਼ ਹੋਇਆ ਹੈ। ਬਜਟ ਵਿੱਚ ਪ੍ਰਸਤਾਵਿਤ ਖ਼ਰਚੇ ਦਰਸਾਏ ਗਏ ਹਨ। ਅਸਲ ਖ਼ਰਚੇ ਦਾ ਵੇਰਵਾ ਸਰਕਾਰੀ ਖਾਤਿਆਂ ਵਿੱਚ ਮਿਲੇਗਾ।"],
            "Check the fiscal year and original budget. Distinguish allocations from actual expenditure.")
    if rolls:
        yield ("draft-roll",row["date"]), ("elections",
            ["Draft electoral rolls published in Punjab","ਪੰਜਾਬ ਵਿੱਚ ਵੋਟਰ ਸੂਚੀਆਂ ਦਾ ਖਰੜਾ ਜਾਰੀ"],
            ["The release of draft electoral rolls in Punjab was reported by The Tribune and ABP Sanjha. The draft is a preliminary record. Entries can change before final publication.",
             "ਦਿ ਟ੍ਰਿਬਿਊਨ ਅਤੇ ਏਬੀਪੀ ਸਾਂਝਾ ਮੁਤਾਬਕ ਪੰਜਾਬ ਵਿੱਚ ਵੋਟਰ ਸੂਚੀਆਂ ਦਾ ਖਰੜਾ ਜਾਰੀ ਹੋਇਆ ਹੈ। ਅੰਤਿਮ ਸੂਚੀ ਜਾਰੀ ਹੋਣ ਤੋਂ ਪਹਿਲਾਂ ਇਸ ਵਿੱਚ ਤਬਦੀਲੀਆਂ ਹੋ ਸਕਦੀਆਂ ਹਨ।"],
            "Check the issuing authority, jurisdiction and election. Any voter guidance requires separate official verification.")
    if en:
        court = all(x in t.lower() for x in ("waris punjab de","supreme court","registration","refused to entertain","election commission"))
        violence = all(x in t.lower() for x in ("mohali","congress","president","shot dead","chandigarh"))
    else:
        court = all(x in t for x in ("ਵਾਰਿਸ ਪੰਜਾਬ ਦੇ","ਸੁਪਰੀਮ ਕੋਰਟ","ਰਜਿਸਟ੍ਰੇਸ਼ਨ","ਸੁਣਵਾਈ ਕਰਨ ਤੋਂ ਇਨਕਾਰ","ਚੋਣ ਕਮਿਸ਼ਨ"))
        violence = all(x in t for x in ("ਮੋਹਾਲੀ","ਕਾਂਗਰਸ","ਪ੍ਰਧਾਨ","ਗੋਲੀ","ਚੰਡੀਗੜ੍ਹ")) and bool(re.search("ਕਤਲ|ਮ੍ਰਿਤਕ",t))
    if court:
        yield ("registration",row["date"]), ("elections",
            ["Supreme Court declines to hear plea on party registration",
             "ਪਾਰਟੀ ਦੀ ਰਜਿਸਟ੍ਰੇਸ਼ਨ ਬਾਰੇ ਪਟੀਸ਼ਨ ਸੁਣਨ ਤੋਂ ਸੁਪਰੀਮ ਕੋਰਟ ਦਾ ਇਨਕਾਰ"],
            ["As reported by PTI and ABP Sanjha, the Supreme Court declined to hear Akali Dal (Waris Punjab De)’s request for a faster decision by the Election Commission on its registration application. The reports do not establish the outcome of that application.",
             "ਪੀਟੀਆਈ ਅਤੇ ਏਬੀਪੀ ਸਾਂਝਾ ਮੁਤਾਬਕ ਸੁਪਰੀਮ ਕੋਰਟ ਨੇ ਅਕਾਲੀ ਦਲ (ਵਾਰਿਸ ਪੰਜਾਬ ਦੇ) ਦੀ ਰਜਿਸਟ੍ਰੇਸ਼ਨ ਦੀ ਅਰਜ਼ੀ ਬਾਰੇ ਚੋਣ ਕਮਿਸ਼ਨ ਤੋਂ ਛੇਤੀ ਫ਼ੈਸਲਾ ਕਰਵਾਉਣ ਲਈ ਦਾਇਰ ਪਟੀਸ਼ਨ ਸੁਣਨ ਤੋਂ ਇਨਕਾਰ ਕੀਤਾ ਹੈ। ਇਨ੍ਹਾਂ ਰਿਪੋਰਟਾਂ ਤੋਂ ਅਰਜ਼ੀ ਦੇ ਨਤੀਜੇ ਦੀ ਪੁਸ਼ਟੀ ਨਹੀਂ ਹੁੰਦੀ।"],
            "Election and court reporting. Verify the order and the current registration status. Check whether both outlets used the same wire.")
    if violence:
        yield ("mohali",row["date"]), ("politics",
            ["Mohali district Congress president shot dead in Chandigarh",
             "ਚੰਡੀਗੜ੍ਹ ਵਿੱਚ ਮੋਹਾਲੀ ਜ਼ਿਲ੍ਹਾ ਕਾਂਗਰਸ ਦੇ ਪ੍ਰਧਾਨ ਦਾ ਗੋਲੀਆਂ ਮਾਰ ਕੇ ਕਤਲ"],
            ["The fatal shooting of the Mohali district Congress president in Chandigarh was reported by The Tribune and ABP Sanjha. The reports do not establish a motive.",
             "ਦਿ ਟ੍ਰਿਬਿਊਨ ਅਤੇ ਏਬੀਪੀ ਸਾਂਝਾ ਮੁਤਾਬਕ ਚੰਡੀਗੜ੍ਹ ਵਿੱਚ ਗੋਲੀਬਾਰੀ ਦੌਰਾਨ ਮੋਹਾਲੀ ਜ਼ਿਲ੍ਹਾ ਕਾਂਗਰਸ ਦੇ ਪ੍ਰਧਾਨ ਦੀ ਮੌਤ ਹੋ ਗਈ। ਇਨ੍ਹਾਂ ਰਿਪੋਰਟਾਂ ਤੋਂ ਘਟਨਾ ਦਾ ਕਾਰਨ ਸਪਸ਼ਟ ਨਹੀਂ ਹੁੰਦਾ।"],
            "Sensitive reporting. Check official confirmation and location. Do not infer a political motive or identify suspects.")


def review_cues(a,b,measures):
    """Private editing hints. Never store or return the original article text."""
    runs=set()
    for item in (a,b):
        for field in ("title","description"):
            words=safety.normal(item[field]).lower().split()[:53]
            for start in range(len(words)-9):
                phrase=" ".join(words[start:start+10])
                runs.add(sha256(phrase.encode()).hexdigest()[:16])
    flags=[]
    if safety.name_cues(a["title"]) & safety.name_cues(b["title"]):
        flags.append("name")
    if measures:
        # Check quantities separately, even when the title also matches a name.
        left,right=(measures(r["title"]) for r in (a,b))
        if any(left[u]!=right[u] for u in left.keys() & right.keys()):
            flags.append("figures")
    return dict(flags=flags,runs=sorted(runs))


def proposals(review,pool,seen,today,measures=None):
    rows={r["url"]:r for r in review if r["url"] not in seen}
    matches=defaultdict(dict)
    for r in pool:
        url=r["url"]
        if (url not in rows or r["publisher"] not in (TRIBUNE,ABP)
                or not today-timedelta(days=1)<=date.fromisoformat(r["date"])<=today
                or not re.fullmatch(r"https://(?:www\.tribuneindia\.com|punjabi\.abplive\.com)/[a-zA-Z0-9/_-]+",url)):
            continue
        for key,copy in topics(r):
            if key[0]=="registration" and r["publisher"]==TRIBUNE and r["author"]!="PTI":
                continue
            matches[key][url]=(r,copy)
    result={}
    for key,items in matches.items():
        if len(items)!=2:
            continue
        (a,copy),(b,other)=sorted(items.values(),key=lambda pair:pair[0]["publisher"],reverse=True)
        if (copy!=other or (a["publisher"],b["publisher"])!=(TRIBUNE,ABP)
                or a["author"]==b["author"] or not a["author"] or not b["author"]
                or a["description"]==b["description"] or not a["description"] or not b["description"]):
            continue
        category,titles,briefs,reason=copy
        ids=[rows[r["url"]]["ref"] for r in (a,b)]
        links=[(r["publisher"],r["date"],r["url"]) for r in (a,b)]
        # Stable across repeated scans. A changed lead cannot inherit an old decision.
        token=digest([u for _,_,u in links])[:24]
        stamp=digest([ids,[(r["author"],r["description"]) for r in (a,b)],copy])[:32]
        result[token]=dict(key=token,stamp=stamp,topic=category,titles=titles,briefs=briefs,
                           reason=reason,links=links,ids=ids,cues=review_cues(a,b,measures),
                           tier=safety.tier(" ".join([facts.text(a),facts.text(b),*titles,*briefs]),
                                            private_person=key[0] in ("registration","mohali")))
    return result


def form(p,legacy=False):
    links="\n".join(f"- [{name} · {day}]({url})" for name,day,url in p["links"])
    options="\n".join("- [ ] "+option for option in (HOLD,REJECT))
    hints=""
    if p.get("cues"):
        data=urlsafe_b64encode(json.dumps(p["cues"],separators=(",",":")).encode()).decode().rstrip("=")
        hints=f"<!-- tpi-cues:{data} -->\n"
    return (f"**The Punjab Index** · Chief Editor · Tier {p['tier']} · {p['topic'].title()}\n\n{p['reason']}\n\n{links}\n\n"
            f"### English\n{p['titles'][0]}\n\n{p['briefs'][0]}\n\n"
            f"### ਪੰਜਾਬੀ\n{p['titles'][1]}\n\n{p['briefs'][1]}\n\n"
            f"{EMAIL if safety.EMAIL_DECISIONS and not legacy else ''}"
            "### Decision\nEdit the four text lines with **⋯ → Edit** if needed. Keep each brief within 360 characters and 80 words. "
            "Publication requires the authenticated console. Choose one box below. To resume a hold, uncheck it first.\n\n"
            f"{options}\n\n{hints}<!-- tpi-review:{p['key']}:{p['stamp']} -->")


def checked(body):
    return [s for s in OPTIONS if "- [x] "+s in body or "- [X] "+s in body]


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args):
        raise ValueError("Unexpected GitHub redirect")


def api(path,method="GET",data=None):
    request=Request("https://api.github.com/repos/"+os.environ["GITHUB_REPOSITORY"]+path,method=method,
                    data=json.dumps(data).encode() if data else None,
                    headers={"Authorization":"Bearer "+os.environ["REVIEW_TOKEN"],
                             "Accept":"application/vnd.github+json","Content-Type":"application/json",
                             "User-Agent":"Punjab-Index-Editorial"})
    with build_opener(NoRedirect()).open(request,timeout=10) as res:
        return None if res.status==204 else json.load(res)


def bot_card(issue):
    return ("pull_request" not in issue and issue["user"]["login"]==BOT and issue["user"]["id"]==41898282
            and issue["title"].startswith(PREFIX) and issue["state"]=="open")


class Inbox:
    def __init__(self,request=api,env=None):
        self.api=request
        self.env=env if env is not None else os.environ
        self.event=json.loads(Path(self.env["GITHUB_EVENT_PATH"]).read_bytes())
        repo=self.event["repository"]
        if not (repo["private"] and repo["full_name"]==self.env["GITHUB_REPOSITORY"] and repo["id"]==1483152942
                and repo["owner"]["id"]==OWNER_ID and self.env["GITHUB_REF"]=="refs/heads/approved-preview"):
            raise ValueError("Unexpected repository")
        self.owner=repo["owner"]["login"]

    def recent(self):
        # Never make an older rejected pair eligible merely by filling one page.
        rows=[]
        for page in range(1,11):
            batch=self.api(f"/issues?state=all&sort=created&direction=desc&per_page=100&page={page}")
            rows.extend(batch)
            if len(batch)<100:
                return rows
        raise ValueError("Incomplete decision history")

    def invite(self,proposals,recent):
        if not proposals or self.env["GITHUB_EVENT_NAME"] not in ("schedule","push"):
            return
        if not self.restricted():
            return
        self._create(proposals,recent)

    def restricted(self):
        # Never alert a shared or public repository, even after a visibility change.
        repo=self.api("")
        if not repo["private"] or repo["subscribers_count"]>1:
            print("::warning::Review requires a private repository with restricted access")
            return
        people=self.api("/collaborators?per_page=2")
        if any(r["id"]!=OWNER_ID for r in people):
            print("::warning::Review requires owner-only access")
            return
        return True

    def _create(self,proposals,recent):
        seen={s[1] for issue in recent for s in MARKER.finditer(issue.get("body") or "")}
        for key in sorted(set(proposals)-seen)[:2]:
            p=proposals[key]
            issue=self.api("/issues","POST",dict(title=PREFIX+p["titles"][0],body=form(p),assignees=[self.owner]))
            if not bot_card(issue) or [a["login"] for a in issue["assignees"]]!=[self.owner]:
                raise ValueError("Review assignment failed")
            print("Private review requested",issue["number"])

    def current(self):
        event=self.event
        issue=event.get("issue",{})
        if not (self.env["GITHUB_ACTOR"]==self.env["GITHUB_TRIGGERING_ACTOR"]==self.owner
                and self.env["GITHUB_RUN_ATTEMPT"]=="1" and event["sender"]["id"]==OWNER_ID
                and bot_card(issue)):
            return
        self.path="/issues/"+str(int(issue["number"]))
        if self.env["GITHUB_EVENT_NAME"]=="issue_comment":
            if not safety.EMAIL_DECISIONS:
                return
            # GitHub posts an email reply as a comment. Only its original creation
            # may decide a draft. Never parse quoted prose or infer intent.
            c=event["comment"]
            if not (event["action"]=="created" and c["user"]["login"]==self.owner
                    and c["user"]["id"]==OWNER_ID and c["user"]["type"]=="User"
                    and not c.get("performed_via_github_app") and c["created_at"]==c["updated_at"]
                    and c["body"].strip().lower() in REPLIES):
                return
            # Read through this issue's own endpoint to exclude unrelated, edited,
            # superseded and deleted replies. Fail closed on truncated history.
            history=self.api(self.path+"/comments?per_page=100")
            if not history or len(history)>=100:
                return
            last=history[-1]
            if (any(last[k]!=c[k] for k in ("id","body","created_at","updated_at"))
                    or last["user"]["id"]!=OWNER_ID):
                return
        elif not (self.env["GITHUB_EVENT_NAME"]=="issues" and event["action"]=="edited"
                  and "body" in event["changes"]):
            return
        latest=self.api(self.path)
        if not bot_card(latest) or latest["body"]!=issue["body"] or latest["updated_at"]!=issue["updated_at"]:
            return
        return issue["body"].replace("\r\n","\n")

    def finish(self,status):
        body=self.current()
        if not body:
            return
        title=self.event["issue"]["title"][len(PREFIX):]
        self.api(self.path,"PATCH",dict(title=f"[{status}] {title}",
                 body=f"**{status}**\n\n"+body.split("### Decision\n")[0].replace(EMAIL,"")+"\n"+MARKER.search(body)[0]))

    def decide(self, now):
        # The issue channel can hold or reject, never mint an approval.
        body=self.current()
        if not body or not MARKER.search(body):
            return
        if safety.expired(self.event["issue"]["created_at"],now):
            self.finish("Expired")
            return
        if self.env["GITHUB_EVENT_NAME"] != "issues":
            return
        if checked(body)==[REJECT] and REJECT not in checked(self.event["changes"]["body"]["from"] or ""):
            self.finish("Rejected")

    def expire(self, recent, now):
        for issue in recent:
            if (bot_card(issue) and MARKER.search(issue.get("body") or "")
                    and safety.expired(issue["created_at"],now)):
                path="/issues/"+str(int(issue["number"]))
                current=self.api(path)
                if bot_card(current) and current["updated_at"]==issue["updated_at"]:
                    self.api(path,"PATCH",dict(title="[Expired] "+issue["title"][len(PREFIX):]))

    def notify(self, ids):
        if not ids or not self.restricted():
            return False
        self.api("/issues","POST",dict(title="[Under review] Published evidence changed",
                 body="Chief Editor review required. Entries withdrawn.\n\n"+"\n".join(
                     "- "+k for k in sorted(ids) if re.fullmatch("[a-z0-9-]+",k)),assignees=[self.owner]))
        return True
