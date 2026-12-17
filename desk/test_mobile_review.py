"""Synthetic private-inbox tests. Never contact GitHub or send an email."""
import json
import io
from contextlib import redirect_stdout
import tempfile
import unittest
from pathlib import Path
from datetime import date
from unittest.mock import patch
import desk
import mobile_review as m


class Mobile(unittest.TestCase):
    def setUp(self):
        silence=redirect_stdout(io.StringIO())
        silence.__enter__()
        self.addCleanup(silence.__exit__,None,None,None)
        self.today=date(2026,4,10)
        self.pool=[dict(publisher=desk.TRIBUNE,date="2026-04-10",title="Punjab presents its budget",
                        description="Punjab presents its budget today",author="Test A",
                        url="https://www.tribuneindia.com/test/a"),
                   dict(publisher=desk.ABP,date="2026-04-10",title="ਪੰਜਾਬ ਬਜਟ",description="ਪੰਜਾਬ ਦਾ ਬਜਟ ਪੇਸ਼ ਕੀਤਾ",
                        author="Test B",url="https://punjabi.abplive.com/test/b")]
        self.review=[desk.review_entry(r["publisher"],"economy",r["date"],r["title"],r["url"]) for r in self.pool]
        self.proposals=m.proposals(self.review,self.pool,set(),self.today)
        self.proposal=next(iter(self.proposals.values()))
        self.body=m.form(self.proposal)
        self.file=tempfile.TemporaryDirectory()
        self.addCleanup(self.file.cleanup)
        self.env=dict(GITHUB_EVENT_PATH=str(Path(self.file.name)/"event.json"),
                      GITHUB_REF="refs/heads/approved-preview",GITHUB_EVENT_NAME="issues",GITHUB_ACTOR=m.OWNER,
                      GITHUB_TRIGGERING_ACTOR=m.OWNER,GITHUB_RUN_ATTEMPT="1")
        self.issue=dict(number=1,body=self.body,user=dict(login=m.BOT,id=41898282),updated_at="now",
                        title=m.PREFIX+"Test",state="open",assignees=[{"login":m.OWNER}])
        self.event=dict(repository=dict(private=True,id=1483152942,owner=dict(id=m.OWNER_ID),full_name=m.REPO),
                        action="edited",sender=dict(id=m.OWNER_ID),issue=self.issue,changes={"body":{"from":self.body}})
        self.writes=[]
        self.people=[dict(id=m.OWNER_ID)]

    def request(self,path,method="GET",data=None):
        if method!="GET":
            self.writes.append((method,data))
            return self.issue
        if not path:
            return dict(private=True,subscribers_count=0)
        if path.startswith("/collaborators"):
            return self.people
        if path.startswith("/issues?"):
            return []
        if path=="/issues/1/comments?per_page=100":
            return self.history
        self.assertEqual(path,"/issues/1")
        return self.issue

    def inbox(self):
        Path(self.env["GITHUB_EVENT_PATH"]).write_text(json.dumps(self.event))
        return m.Inbox(self.request,self.env)

    def choose(self,action):
        self.issue["body"]=self.body.replace("- [ ] "+action,"- [x] "+action)
        return self.inbox()

    def decide(self,inbox):
        return inbox.decide(self.proposals,self.review,desk.validate_copy)

    def reply(self,body="APPROVE",**edits):
        self.env["GITHUB_EVENT_NAME"]="issue_comment"
        c=dict(id=101,body=body,user=dict(id=m.OWNER_ID,login=m.OWNER,type="User"),
               created_at="now",updated_at="now")
        c.update(edits)
        self.history=[c]
        self.event.update(action="created",comment=c)
        self.event.pop("changes",None)
        return self.inbox()

    def test_exact_reply_accepts_original_bilingual_copy_only(self):
        for legacy in (True,False):
            self.issue["body"]=m.form(self.proposal,legacy=legacy).replace("\n","\r\n")
            card=self.decide(self.reply("Approve\n"))
            self.assertEqual(card["title"],self.proposal["titles"])
            self.assertEqual(card["summary"],self.proposal["briefs"])
            self.assertNotIn("APPROVE",json.dumps(card))
        self.issue["body"]=self.body.replace(self.proposal["titles"][0],"Changed")
        self.assertIsNone(self.decide(self.reply()))
        self.issue["body"]=self.body.replace("- [ ] Hold","- [x] Hold")
        self.assertIsNone(self.decide(self.reply()))
        self.assertFalse(self.writes)

    def test_reject_by_email_or_decline_expired_approval(self):
        self.assertIsNone(self.decide(self.reply("Reject")))
        self.assertIn("Rejected",self.writes[-1][1]["title"])
        self.assertNotIn(m.EMAIL,self.writes[-1][1]["body"])
        self.proposals.clear()
        self.assertIsNone(self.decide(self.reply()))
        self.assertIn("expired",self.writes[-1][1]["title"])

    def test_unsafe_and_ambiguous_replies_are_inert(self):
        for msg in ("", "I approve","APPROVE\nREJECT","> APPROVE","APPROVE?","REJECT later",
                    "approve\n--\nSent by phone","Approved","APPROVE\n> quoted text"):
            self.assertIsNone(self.decide(self.reply(msg)))
        for changes in (dict(user=dict(login="other",id=9,type="User")),dict(updated_at="later"),
                        dict(performed_via_github_app={"id":1})):
            self.assertIsNone(self.decide(self.reply(**changes)))
        for field in ("GITHUB_ACTOR","GITHUB_TRIGGERING_ACTOR","GITHUB_RUN_ATTEMPT"):
            with patch.dict(self.env,{field:"other"}):
                self.assertIsNone(self.decide(self.reply()))
        inbox=self.reply()
        self.history.append(dict(self.history[0],id=102,body="REJECT"))
        self.assertIsNone(self.decide(inbox))
        self.history.clear()
        self.assertIsNone(self.decide(inbox))
        inbox=self.reply()
        self.issue["title"]="[Rejected] Test"
        self.assertIsNone(self.decide(inbox))
        self.assertFalse(self.writes)

    def test_owner_can_edit_and_approve(self):
        self.body=self.body.replace("Punjab presents its state budget","Edited headline")
        inbox=self.choose(m.APPROVE)
        card=self.decide(inbox)
        self.assertEqual(card["title"][0],"Edited headline")
        self.assertEqual(len(card["sources"]),2)
        self.assertNotIn("tpi-review",json.dumps(card))
        self.assertNotIn("author",json.dumps(card))
        self.assertFalse(self.writes)
        self.event["changes"]["body"]["from"]=self.issue["body"]
        self.assertIsNone(self.decide(self.inbox()))

    def test_no_replay_foreign_actor_or_late_edit(self):
        for field in ("GITHUB_ACTOR","GITHUB_TRIGGERING_ACTOR","GITHUB_RUN_ATTEMPT","GITHUB_EVENT_NAME"):
            with patch.dict(self.env,{field:"other"}):
                self.assertIsNone(self.decide(self.choose(m.APPROVE)))
        self.assertIsNone(self.decide(self.choose(m.HOLD)))
        inbox=self.choose(m.APPROVE)
        self.issue["updated_at"]="later"
        self.assertIsNone(self.decide(inbox))
        self.event["repository"]["private"]=False
        with self.assertRaises(ValueError):
            self.inbox()

    def test_reject_and_expiry_never_publish(self):
        self.assertIsNone(self.decide(self.choose(m.REJECT)))
        self.assertIn("Rejected",self.writes[-1][1]["title"])
        self.proposals.clear()
        self.assertIsNone(self.decide(self.choose(m.APPROVE)))
        self.assertIn("expired",self.writes[-1][1]["title"])

    def test_bad_edits_and_conflicting_decisions(self):
        for bad in (self.body.replace("its state budget","30 crore"),self.body.replace("/test/a","/other"),
                    self.body.replace("- [ ] Reject","- [x] Reject")):
            with patch.object(self,"body",bad):
                self.assertIsNone(self.decide(self.choose(m.APPROVE)))

    def test_one_alert_only_for_new_actionable_drafts(self):
        self.env["GITHUB_EVENT_NAME"]="schedule"
        inbox=self.inbox()
        inbox.invite({},[])
        inbox.invite(self.proposals,[dict(self.issue,state="closed")])
        self.people.append(dict(id=1))
        inbox.invite(self.proposals,[])
        self.assertFalse(self.writes)
        self.people.pop()
        inbox.invite(self.proposals,[])
        self.assertEqual(len(self.writes),1)
        self.assertEqual(self.writes[0][1]["assignees"],[m.OWNER])
        self.assertNotIn("Test A",self.writes[0][1]["body"])
        self.assertFalse(m.proposals(self.review,self.pool[:1],set(),self.today))
        self.assertFalse(m.proposals(self.review,self.pool,{self.pool[1]["url"]},self.today))
        self.assertFalse(m.proposals(self.review,self.pool,set(),date(2026,4,12)))

    def test_draft_to_public_bulletin(self):
        self.reply()
        self.inbox()
        root=Path(self.file.name)
        (root/"dist").mkdir()
        page=root/"dist"/desk.FEED
        page.write_bytes(b'window.punjabNews = {"items":[],"checked_at":"2026-04-10T10:00:00+05:30"};\n')
        (root/"release.json").write_text(json.dumps(dict(files={desk.FEED:desk.sha256(page.read_bytes()).hexdigest()})))
        def scan(*args,evidence,**kwargs):
            evidence.extend(self.pool)
            return [],self.review,[dict(name=desk.ASSEMBLY,ok=True)]
        inbox=self.inbox()
        with patch.dict(desk.os.environ,dict(self.env,REVIEW_TOKEN="synthetic"),clear=True), patch.object(
                desk,"scan",scan),patch.object(desk,"collect",return_value={}),patch.object(m,"Inbox",return_value=inbox):
            desk.run(root,desk.datetime(2026,4,10,11,tzinfo=desk.IST))
        data=json.loads(page.read_text().split(" = ")[1].strip()[:-1])
        self.assertEqual(len(data["items"]),1)
        self.assertNotIn("Review",page.read_text())
        self.assertEqual(json.loads((root/"release.json").read_bytes())["files"][desk.FEED],desk.sha256(page.read_bytes()).hexdigest())
