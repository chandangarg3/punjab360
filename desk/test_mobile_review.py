"""Synthetic private-inbox tests. Never contact GitHub or send an email."""
import json
import io
from contextlib import redirect_stdout
import tempfile
import unittest
from pathlib import Path
from datetime import date, datetime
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
                      GITHUB_REPOSITORY="fiction/fixture",GITHUB_REF="refs/heads/approved-preview",GITHUB_EVENT_NAME="issues",GITHUB_ACTOR="fiction-editor",
                      GITHUB_TRIGGERING_ACTOR="fiction-editor",GITHUB_RUN_ATTEMPT="1")
        self.issue=dict(number=1,body=self.body,user=dict(login=m.BOT,id=41898282),updated_at="now",created_at="2026-04-10T00:00:00+05:30",
                        title=m.PREFIX+"Test",state="open",assignees=[{"login":"fiction-editor"}])
        self.event=dict(repository=dict(private=True,id=1483152942,owner=dict(id=m.OWNER_ID,login="fiction-editor"),full_name="fiction/fixture"),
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
        return inbox.decide(datetime(2026,4,10,12,tzinfo=desk.IST))

    def reply(self,body="APPROVE",**edits):
        self.env["GITHUB_EVENT_NAME"]="issue_comment"
        c=dict(id=101,body=body,user=dict(id=m.OWNER_ID,login="fiction-editor",type="User"),
               created_at="now",updated_at="now")
        c.update(edits)
        self.history=[c]
        self.event.update(action="created",comment=c)
        self.event.pop("changes",None)
        return self.inbox()

    def test_no_reply_or_checkbox_publication(self):
        self.assertNotIn("Reply by email",self.body)
        self.assertNotIn(m.APPROVE,self.body)
        for value in ("APPROVE","REJECT"):
            inbox=self.reply(value)
            self.assertIsNone(inbox.current())
            self.assertIsNone(self.decide(inbox))
        self.assertFalse(self.writes)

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

    def test_old_approval_checkbox_is_inert(self):
        self.body+="\n- [ ] "+m.APPROVE
        self.assertIsNone(self.decide(self.choose(m.APPROVE)))
        self.assertFalse(self.writes)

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
        self.inbox().expire([self.issue],datetime(2026,4,12,tzinfo=desk.IST))
        self.assertIn("Expired",self.writes[-1][1]["title"])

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
        self.assertEqual(self.writes[0][1]["assignees"],["fiction-editor"])
        self.assertNotIn("Test A",self.writes[0][1]["body"])
        self.assertFalse(m.proposals(self.review,self.pool[:1],set(),self.today))
        self.assertFalse(m.proposals(self.review,self.pool,{self.pool[1]["url"]},self.today))
        self.assertFalse(m.proposals(self.review,self.pool,set(),date(2026,4,12)))

    def test_untrusted_actor_cannot_reject(self):
        self.event["sender"]["id"]=99
        self.assertIsNone(self.decide(self.choose(m.REJECT)))
        self.assertFalse(self.writes)

    def test_private_alert_requires_restricted_repository(self):
        self.env["GITHUB_EVENT_NAME"]="schedule"
        inbox=self.inbox()
        self.people.append(dict(id=2))
        self.assertFalse(inbox.notify(["fiction-1"]))
        self.assertEqual(self.writes,[])
        self.people.pop()
        self.assertTrue(inbox.notify(["fiction-1"]))
        self.assertEqual(self.writes[-1][1]["assignees"],["fiction-editor"])
        self.assertNotIn("https",self.writes[-1][1]["body"])
