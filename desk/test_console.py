"""Offline fictional publisher and signed card integration. No live records or network."""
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
import mobile_review as mobile
import safety
import withdraw


def fixture(day):
    pool=[dict(publisher=desk.TRIBUNE,date=day,title="Punjab presents its budget",
               description="Punjab presents its budget today for the fictional example in this test",author="Fiction A",
               url="https://www.tribuneindia.com/fiction/a"),
          dict(publisher=desk.ABP,date=day,title="ਪੰਜਾਬ ਬਜਟ",description="ਪੰਜਾਬ ਦਾ ਬਜਟ ਪੇਸ਼ ਕੀਤਾ",
               author="Fiction B",url="https://punjabi.abplive.com/fiction/b")]
    review=[desk.review_entry(r["publisher"],"economy",day,r["title"],r["url"]) for r in pool]
    date=safety.instant(day+"T00:00:00+05:30")
    p=next(iter(mobile.proposals(review,pool,set(),date.date()).values()))
    issue=dict(number=7,title="[Review] Fictional budget",body=mobile.form(p),
               created_at=date.isoformat(),updated_at=date.isoformat(),state="open",
               assignees=[dict(id=mobile.OWNER_ID)],user=dict(id=41898282,login=mobile.BOT))
    return issue,review,pool


def offline(packet):
    now=datetime.fromtimestamp(packet["time"],desk.IST)
    issue,review,pool=fixture(str(now.date()))
    event_issue=packet["issue"]
    history=packet["previous"]
    health=[dict(ok=True,name=n) for n in [desk.ABP,desk.ABP_STATE,desk.TRIBUNE]]
    def scan(*args,**opts):
        opts["evidence"].extend(pool)
        return [],review,health
    event=dict(action="edited",issue=event_issue,changes=dict(body={"from":history}),
               sender=dict(id=mobile.OWNER_ID),repository=dict(id=handoff.REPO,private=True,
               full_name="fiction/fixture",owner=dict(id=mobile.OWNER_ID,login="fixture")))
    control=packet["control"]
    latest=event_issue.copy()
    def api(path,*args):
        if path=="/issues/"+str(event_issue["number"]):return latest
        if path=="/issues/8":return control
        for chunk in packet.get("chunks",[]):
            if path=="/issues/comments/"+str(chunk["id"]):return chunk
        if path=="":return dict(private=True,subscribers_count=1)
        if path.startswith("/collaborators"):return [dict(id=mobile.OWNER_ID)]
        raise AssertionError("Unexpected fake route")
    with ExitStack() as stack:
        root=Path(stack.enter_context(TemporaryDirectory()))
        (root/"dist").mkdir()
        inventory={"files":{}}
        withdraw.write(root,inventory,desk.FEED,b'window.punjabNews = {"items":[],"withdrawn":[]};')
        (root/"release.json").write_text(json.dumps(inventory))
        (root/"desk-state.json").write_text('{"held":{},"published":{}}')
        (root/"event").write_text(json.dumps(event),encoding="utf8")
        env=dict(GITHUB_REPOSITORY="fiction/fixture",GITHUB_REF="refs/heads/approved-preview",
                 GITHUB_EVENT_NAME="issues",GITHUB_ACTOR="fixture",GITHUB_TRIGGERING_ACTOR="fixture",
                 GITHUB_RUN_ATTEMPT="1",GITHUB_EVENT_PATH=str(root/"event"),
                 CONSOLE_PUBLIC_KEY=packet["publicKey"],CONSOLE_DEVICE_ISSUE="8")
        inbox=mobile.Inbox(api,env)
        stack.enter_context(patch.dict(os.environ,env))
        stack.enter_context(patch.object(desk,"collect",return_value={}))
        stack.enter_context(patch.object(desk,"scan",side_effect=scan))
        probe=stack.enter_context(patch.object(handoff.rechecks,"probe",return_value=None))
        def blocked(fn):
            try:fn()
            except ValueError:return
            raise AssertionError("Fictional invalid command accepted")
        def publish():
            handoff.publish(root,now,inbox,desk)
        control["state"]="closed"
        blocked(publish)
        control["state"]="open"
        original=pool[0]["description"]
        pool[0]["description"]+=" revised"
        blocked(publish)
        pool[0]["description"]=original
        latest["body"]+=" altered"
        blocked(publish)
        latest["body"]=event_issue["body"]
        blocked(lambda:handoff.inspect(inbox,now+timedelta(minutes=16)))
        payload,signature=event_issue["body"].split(handoff.COMMAND)[1][:-4].split(".")
        corrupt=("A" if signature[0]!="A" else "B")+signature[1:]
        blocked(lambda:handoff.signed(payload+"."+corrupt))
        inbox.env["GITHUB_ACTOR"]="other"
        blocked(publish)
        inbox.env["GITHUB_ACTOR"]="fixture"
        blocked(publish)
        probe.return_value="warning"
        blocked(publish)
        probe.return_value=handoff.sha("fictional title")
        publish()
        state=json.loads((root/"desk-state.json").read_bytes())
        assert len(state["checks"])==2 and all(r["last"] for r in state["checks"].values())
        blocked(publish)
        desk.guard(root,now)
        handoff.before_push(root,now,inbox,desk)
        latest["body"]+=" edited"
        blocked(lambda:handoff.before_push(root,now,inbox,desk))
        feed=withdraw.read_js(root/"dist"/desk.FEED)
        assert len(feed["items"])==1
        row=feed["items"][0]
        expected={"desk","kind","category","id","title","summary","sources","date"}
        if packet.get("chunks"):
            expected.add("image")
            photo=row["image"]
            assert photo["alt"]==["Fictional chart","ਕਾਲਪਨਿਕ ਚਿੱਤਰ"]
            assert "consent" not in photo and "person" not in photo
            assert (root/"dist"/photo["src"]).read_bytes()[:2]==b"\xff\xd8"
        assert set(row)==expected
        assert row["title"][0].startswith("Fictional")
        sensitive=event_issue["number"]==9
        assert len(row["sources"])==(3 if sensitive else 2)
        assert state["approvals"][row["id"]]["tier"]==("C" if sensitive else "B")
        if sensitive:
            assert row["sources"][-1]["url"]=="https://example.org/fictional-order"
            assert not any("example.org" in arg.args[0] for arg in probe.call_args_list)
        assert all(x not in str(feed) for x in ("private note","signature","tpi-approve","Chief Editor"))
        row["title"][1]+=" ਬਦਲਿਆ"
        (root/"dist"/desk.FEED).write_text("window.punjabNews = "+json.dumps(feed)+";")
        blocked(lambda:desk.guard(root,now))
        return True


class FictionalConsole(unittest.TestCase):
    def test_private_cues(self):
        words="one two three four five six seven eight nine ten"
        a=dict(title="Example Singh Person 12 seats",description=words)
        b=dict(title="Example Person 13 seats",description="short")
        cues=mobile.review_cues(a,b,desk.measures)
        self.assertEqual(cues["flags"],["name","figures"])
        self.assertEqual(cues["runs"],[handoff.sha(words)[:16]])
        self.assertNotIn(words,json.dumps(cues))

    def test_figures(self):
        self.assertEqual(handoff.figures("1,200 and 7.5"),handoff.figures("੧੨੦੦ ਅਤੇ ੭.੫"))
        self.assertNotEqual(handoff.figures("40"),handoff.figures("੪੧"))

    def test_unsigned_record_is_ineligible(self):
        self.assertFalse(handoff.permitted(dict(id="fixture"),{}))
        with patch.dict(os.environ,{"CONSOLE_PUBLIC_KEY":""}):
            with self.assertRaises(ValueError):handoff.signed("untrusted")


if __name__=="__main__":
    if sys.argv[1:]==["fixture"]:
        print(json.dumps(fixture(str(datetime.now(desk.IST).date()))[0]))
    elif sys.argv[1:]==["verify"]:
        if offline(json.load(sys.stdin)):print("PASS fictional desk release and integrity checks")
    else:unittest.main()
