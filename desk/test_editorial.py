"""Fictional offline desk for console requests. Never sends a real issue or reads live news."""
from base64 import urlsafe_b64encode
from contextlib import ExitStack
from datetime import datetime, timedelta
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import console_review as handoff
import desk
import editorial as ed
import mobile_review as mobile
import safety
import withdraw


def fixture(now):
    day=str(now.date())
    lead=desk.review_entry(desk.TRIBUNE,"economy",day,"Fictional local budget",
                           "https://www.tribuneindia.com/fictional/lead")
    record=dict(id="example-1",category="economy",date=day,kind="approved",
                title=["Fictional budget","ਕਾਲਪਨਿਕ ਬਜਟ"],
                summary=["A fictional report for testing.","ਜਾਂਚ ਲਈ ਕਾਲਪਨਿਕ ਰਿਪੋਰਟ।"],
                sources=[dict(name="Example source",url="https://example.org/bulletin")])
    lead_row=ed.leads([lead],set(),set())[0]
    records=ed.published({},{"example-1":record})
    snapshot=dict(page=1,pages=1,at=int(now.timestamp()),pause=True,polls=[],exit_windows=[],
                  leads=[lead_row],published=records,events=[])
    cases=[]
    for num,action in enumerate(["draft","correct","pull","new"],21):
        target=lead_row if action=="draft" else {} if action=="new" else records[0]
        sig=dict(action=action,op=str(num)*16,topic="economy",target=target.get("id",""),hash=target.get("hash",""))
        previous=record if action in ("correct","pull") else None
        sources=[dict(name="Example source",url="https://example.org/bulletin",date=day)] if previous else []
        if action=="draft":
            sources=[{k:lead_row[k] for k in ("date","url","name")}]
        ctx=ed.context(sig,now,sources)
        row=dict(number=num,title="[Review] Editorial draft "+ctx["key"],body=ed.form(ctx,previous),
                 created_at=now.isoformat(),updated_at=now.isoformat(),state="open",
                 user=dict(id=41898282,login=mobile.BOT),assignees=[dict(id=mobile.OWNER_ID)])
        cases.append((row,sig,ctx))
    return snapshot,cases,record,lead


def setup(stack,now,record):
    root=Path(stack.enter_context(TemporaryDirectory()))
    (root/"dist").mkdir()
    inventory={"files":{}}
    data=dict(items=[record],withdrawn=[])
    withdraw.write(root,inventory,desk.FEED,("window.punjabNews = "+json.dumps(data)+";").encode())
    (root/"release.json").write_text(json.dumps(inventory))
    state={"held":{},"published":{},"legacy":{record["id"]:safety.fingerprint(record)}}
    ed.rechecks.record(state,[record],now)
    (root/"desk-state.json").write_text(json.dumps(state))
    return root


class FakeInbox:
    def __init__(self,root,issue,control,before,owner=True):
        self.root=root
        self.owner="fixture"
        self.event=dict(issue=issue,action="edited",changes={"body":{"from":before}},sender={"id":mobile.OWNER_ID})
        self.env=dict(GITHUB_EVENT_NAME="issues",GITHUB_ACTOR="fixture" if owner else "other",
                      GITHUB_TRIGGERING_ACTOR="fixture",GITHUB_RUN_ATTEMPT="1")
        self.items=[issue.copy(),control.copy()]
        self.calls=[]

    def api(self,path,method="GET",data=None):
        self.calls.append((path,method))
        if method=="POST" and path=="/issues":
            row=dict(data,number=len(self.items)+40,state="open",created_at=self.items[0]["updated_at"],
                     updated_at=self.items[0]["updated_at"],
                     user={"id":41898282,"login":mobile.BOT},assignees=[{"id":mobile.OWNER_ID}])
            self.items.append(row)
            return row
        for row in self.items:
            if path=="/issues/"+str(row["number"]):
                if method=="PATCH":
                    row.update(data)
                return row
        raise AssertionError("Unrecognised mock endpoint")

    def restricted(self):
        return True

    def recent(self):
        return self.items

    def current(self):
        return mobile.Inbox.current(self)


def verify(packet):
    now=datetime.fromtimestamp(packet["time"],desk.IST)
    issue=packet["issue"]
    created=safety.instant(issue["created_at"])
    snapshot,cases,record,lead=fixture(created)
    row,sig,ctx=next(c for c in cases if c[0]["number"]==issue["number"])
    with ExitStack() as stack:
        root=setup(stack,now,record)
        path=root/"desk-state.json"
        state=json.loads(path.read_bytes())
        state["editor_requests"]={sig["op"]:dict(sig,issue=row["number"],context=safety.digest(ctx))}
        if sig["action"]=="pull":
            feed,rows=ed.books(root,desk)
            manifest=json.loads((root/"release.json").read_bytes())
            ed.suppress(root,manifest,state,feed,record,now,"pull")
            handoff.write_feed(root,manifest,feed,desk)
        path.write_text(json.dumps(state))
        control=packet["control"]
        inbox=FakeInbox(root,issue,control,packet["previous"])
        stack.enter_context(patch.dict(os.environ,dict(CONSOLE_PUBLIC_KEY=packet["publicKey"],
                                                      CONSOLE_DEVICE_ISSUE=str(control["number"]))))
        stack.enter_context(patch.object(desk,"collect",return_value={}))
        stack.enter_context(patch.object(desk,"scan",return_value=([],[lead],[])))
        stack.enter_context(patch.object(ed.rechecks,"probe",return_value=handoff.sha("fixture")))
        handoff.publish(root,now,inbox,desk)
        handoff.before_push(root,now,inbox,desk)
        feed,rows=ed.books(root,desk)
        card=rows["editor-"+ctx["key"]]
        assert "correction" not in card or "example-1" in feed["withdrawn"]
        assert card["kind"]=="approved"
        assert "private note" not in str(card)
        return True


class EditorialTests(unittest.TestCase):
    def setUp(self):
        self.stack=ExitStack()
        self.addCleanup(self.stack.close)
        self.now=safety.instant("2026-06-21T12:34:56+05:30")
        self.snapshot,self.cases,self.old,self.lead=fixture(self.now)
        self.root=setup(self.stack,self.now,self.old)
        self.stack.enter_context(patch.dict(os.environ,dict(CONSOLE_REQUEST_ISSUE="11",CONSOLE_DEVICE_ISSUE="8")))
        self.stack.enter_context(patch.object(desk,"collect",return_value={}))
        self.stack.enter_context(patch.object(desk,"scan",return_value=([],[self.lead],[])))
        self.stack.enter_context(patch.object(ed.rechecks,"probe",return_value=handoff.sha("fixture")))
        self.control=dict(type="device",repo=handoff.REPO,issue=8,generation="fiction")
        self.stack.enter_context(patch.object(handoff,"signed",side_effect=self.unpack))

    def unpack(self,value):
        if value=="fixture":
            return self.sig
        if value=="control":
            return self.control
        if value=="receipt":
            return self.decision
        raise ValueError("Invalid fictional packet")

    def start(self,action):
        at=int(self.now.timestamp())
        sig=self.cases[1 if action=="remove" else ["draft","correct","pull","new"].index(action)][1]
        self.sig=dict(sig,type="request",repo=handoff.REPO,issue=11,generation="fiction",at=at,until=at+900)
        self.sig["action"]=action
        owner={"id":mobile.OWNER_ID}
        issue=dict(number=11,user=owner,title=ed.REQUEST,body="<!-- tpi-request:fixture -->",
                   updated_at=self.now.isoformat(),state="open")
        control=dict(number=8,user=owner,title="[Console device]",body="<!-- tpi-device:control -->",state="open")
        self.inbox=FakeInbox(self.root,issue,control,"Ready")

    def run_request(self):
        ed.request(self.root,self.now,self.inbox,desk)
        ed.finish(self.root,self.now,self.inbox,desk,False)

    def test_request_actor_revocation_expiry_and_revision(self):
        self.start("remove")
        for field,value in (("generation","other"),("until",0),("hash","stale")):
            with patch.dict(self.sig,{field:value}):
                with self.assertRaises(ValueError):
                    self.run_request()
        self.inbox.env["GITHUB_ACTOR"]="other"
        with self.assertRaises(ValueError):
            self.run_request()
        self.assertIn("example-1",ed.books(self.root,desk)[1])

    def test_withdrawal_persists_without_replacement(self):
        self.start("pull")
        original=self.inbox.api
        def unavailable(path,method="GET",data=None):
            if method=="POST":
                raise OSError("Mock card failure")
            return original(path,method,data)
        self.inbox.api=unavailable
        self.run_request()
        feed,rows=ed.books(self.root,desk)
        self.assertEqual(feed["withdrawn"],["example-1"])
        self.assertFalse(rows)
        with self.assertRaises(ValueError):
            self.run_request()
        ed.finish(self.root,self.now,self.inbox,desk,True)
        self.assertEqual(self.inbox.items[0]["body"],"Processed "+self.sig["op"])

    def test_remove_body_never_carries_copy(self):
        self.start("remove")
        self.run_request()
        self.assertEqual(len(self.inbox.items),2)
        self.assertNotIn("Fictional budget",(self.root/"desk-state.json").read_text())

    def test_draft_and_snapshot_are_private(self):
        self.start("draft")
        self.run_request()
        row=self.inbox.items[-1]
        self.assertTrue(mobile.bot_card(row))
        self.assertIn("tpi-context:",row["body"])
        self.assertNotIn("Fictional local budget",row["body"])
        state=json.loads((self.root/"desk-state.json").read_bytes())
        ed.collect_index(self.root,state,[self.lead],set(),[self.old],[{"ok":True}],self.now)
        ed.snapshot(self.root,self.now,self.inbox,desk)
        self.assertEqual(self.inbox.items[-1]["title"],ed.SNAPSHOT)
        index=json.loads(self.inbox.items[-1]["body"])
        self.assertEqual(index["leads"],self.snapshot["leads"])
        self.assertEqual(index["published"],self.snapshot["published"])
        self.assertIn("created",{r["event"] for r in index["events"]})
        self.assertFalse((self.root/"dist"/ed.CACHE).exists())
        self.assertFalse((self.root/ed.CACHE).exists())

    def test_paged_index_bounded(self):
        sample=self.snapshot["published"][0]
        index=dict(self.snapshot,published=[dict(sample,id="example-"+str(i)) for i in range(300)])
        bodies=list(ed.pages(index))
        self.assertGreater(len(bodies),1)
        for n,body in enumerate(bodies,1):
            self.assertLessEqual(len(body.encode()),55000)
            self.assertEqual((json.loads(body)["page"],json.loads(body)["pages"]),(n,len(bodies)))

    def test_repeated_correction_context_drops_old_primary(self):
        other=dict(self.old,sources=[{"name":name,"url":"https://example.org/source"}
                                     for name in ("Primary record","Supporting record")])
        self.assertEqual(ed.original_sources(other),[])
        self.assertEqual(len(ed.original_sources(dict(self.old,sources=self.old["sources"]*4))),1)

    def test_corrected_revision_must_be_approved(self):
        self.start("correct")
        self.run_request()
        item=self.inbox.items[-1]
        ctx=handoff.unpack(ed.CONTEXT.search(item["body"])[1])
        self.assertEqual(ed.books(self.root,desk)[1]["example-1"],self.old)
        meta=dict(mode="saved",privatePerson=False,primary="https://primary.example.org/record",
                  correction=["Revised example","ਬਦਲੀ ਮਿਸਾਲ"])
        public=dict(self.old,id="editor-"+ctx["key"],sources=ctx["sources"]+[
            dict(name="Primary record",url=meta["primary"])],correction=dict(date=ctx["date"],text=meta["correction"]))
        def edit(data):
            enc=urlsafe_b64encode(json.dumps(data).encode()).decode().rstrip("=")
            return item["body"]+"\n<!-- tpi-edit:"+enc+" -->"
        front=edit(dict(meta,mode="queued"))
        issue=dict(item,body=front+handoff.COMMAND+"receipt -->")
        before=edit(meta)
        at=int(self.now.timestamp())
        self.decision=dict(type="approve",issue=issue["number"],repo=handoff.REPO,revision=handoff.sha(before),
             op="r"*32,generation="fiction",at=at,until=at+600,checked=[True]*8,read=True,typed=True,tier="C",
             body=handoff.sha(front),key=ctx["key"],stamp=ctx["stamp"],content=safety.fingerprint(public))
        inbox=FakeInbox(self.root,issue,self.inbox.items[1],before)
        for field,value in (("content","stale"),("typed",False),("read",False),("tier","B")):
            with patch.dict(self.decision,{field:value}):
                with self.assertRaises(ValueError):
                    handoff.publish(self.root,self.now,inbox,desk)
        self.assertIn("example-1",ed.books(self.root,desk)[1])
        handoff.publish(self.root,self.now,inbox,desk)
        handoff.before_push(self.root,self.now,inbox,desk)
        feed,rows=ed.books(self.root,desk)
        self.assertEqual(feed["withdrawn"],["example-1"])
        self.assertEqual(rows[public["id"]],dict(public,desk=True))
        with self.assertRaises(ValueError):
            handoff.publish(self.root,self.now,inbox,desk)


if __name__=="__main__":
    if sys.argv[1:]==["fixture"]:
        snapshot,cases,_,_=fixture(datetime.now(desk.IST).replace(microsecond=0))
        print(json.dumps(dict(snapshot=snapshot,cards=[c[0] for c in cases])))
    elif sys.argv[1:]==["verify"]:
        if verify(json.load(sys.stdin)):
            print("PASS fictional editorial release")
    else:
        unittest.main()
