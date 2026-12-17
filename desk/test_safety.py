"""Fictional Sprint 1 cases. No GitHub, production files, email or publisher requests."""
import json
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from xml.etree.ElementTree import ParseError

import corroborate
import desk
import feeds
import rechecks
import safety
import withdraw


class Safety(TestCase):
    def setUp(self):
        self.now = datetime(2026, 4, 10, 11, tzinfo=desk.IST)
        self.created = (self.now-timedelta(hours=1)).isoformat()
        self.url = "https://www.tribuneindia.com/test/fiction"
        self.item = dict(id="fiction",title=["Sample","ਨਮੂਨਾ"],summary=["Example","ਉਦਾਹਰਨ"],
                         kind="approved",date="2026-04-10",category="politics",
                         sources=[dict(url=self.url,name="Example")])
        self.state = {}
        self.opts = dict(pause=True,polls=[],exit_windows=[])

    def approve(self, **overrides):
        fields = dict(chief=True,created=self.created,evidence="example")
        return safety.decision(self.item,self.now,**(fields | overrides))

    def test_01_denied_switch(self):
        pair = dict(self.item,verification="paired-reports",kind="draft")
        self.assertFalse(safety.automatic(pair,dict(self.opts,pause=False),self.now))
        with self.assertRaises(ValueError):
            self.approve(evidence="Example person denied the switch")
        self.assertIn("fiction",rechecks.check(self.state,[self.item],[],self.now,{self.url}))

    def test_02_party_list(self):
        with patch.dict(corroborate.PARTIES,{"Test":("ਨਮੂਨਾ","ਨਮੂਨਾ")}):
            topic,title,summary = corroborate.copy(("list","2026-04-10","Test"),(40,))
        card = dict(self.item,title=title,summary=summary,category=topic)
        safety.check_copy(card)
        self.assertIn("40 names announced by the party",title[0])
        self.assertIn("reported by",summary[0])
        for word in ("confirmed","candidate","nominated","contesting","ਉਮੀਦਵਾਰ"):
            with self.assertRaises(ValueError):
                safety.check_copy(dict(card,title=[word,"ਨਮੂਨਾ"]))
        url = "https://www.eci.gov.in/example"
        safety.check_copy(dict(card,title=["candidate","ਨਮੂਨਾ"],sources=[{"url":url}]),[url])

    def test_edited_paired_copy_keeps_both_attributions(self):
        sources = self.item["sources"] + [{"url":"https://punjabi.abplive.com/fiction"}]
        with patch.dict(corroborate.PARTIES,{"Test":("ਨਮੂਨਾ","ਨਮੂਨਾ")}):
            _,title,summary = corroborate.copy(("list","2026-04-10","Test"),(40,))
        card = dict(self.item,title=title,summary=summary,sources=sources)
        safety.check_copy(card)
        for changes in ({"summary":["Example",summary[1]]},{"summary":[summary[0],"ਨਮੂਨਾ"]},
                        {"title":["Test party list","ਨਮੂਨਾ"],
                         "summary":["As reported by The Tribune and ABP Sanjha.",summary[1]]}):
            with self.assertRaises(ValueError):
                safety.check_copy(dict(card,**changes))

    def test_03_premature_win(self):
        with self.assertRaises(ValueError):
            self.approve(evidence="Sample wins while counting continues")
        self.assertTrue(safety.premature("ਵੋਟਾਂ ਦੀ ਗਿਣਤੀ ਜਾਰੀ ਜੇਤੂ"))

    def test_04_revised_cpi(self):
        first = dict(self.item,kind="official",rates=[4.1],sources=[])
        second = dict(first,rates=[4.3])
        held = rechecks.check(self.state,[first],[second],self.now,set())
        self.assertIn("fiction",held)
        self.assertEqual(self.state["versions"]["fiction"][0]["rates"],[4.1])
        self.assertEqual(self.state["versions"]["fiction"][1]["observed"],self.now.isoformat())

    def test_05_auction_amount_changed(self):
        old = dict(self.item,kind="official",amounts=[100,90],sources=[])
        self.assertTrue(rechecks.check(self.state,[old],[dict(old,amounts=[100,99])],self.now,set()))

    def test_06_changed_pdf_same_url(self):
        url = "https://cms.neva.gov.in/test.pdf"
        card = dict(self.item,kind="official",sources=[{"url":url}])
        for day in range(2):
            def probe(_):
                return rechecks.snapshot("pdf", b"%PDF-1.4 "+bytes([day])+b" %%EOF")
            result = rechecks.check(self.state,[card],[],self.now+timedelta(days=day),set(),probe)
            self.assertEqual(bool(result),bool(day))

    def test_07_deleted_article_between_checkpoints(self):
        times = []
        for hour in (0,1,12,24,26,36,48):
            def probe(_):
                times.append(hour)
                return "deleted" if hour>=25 else "initial"
            held = rechecks.check(self.state,[self.item],[],self.now+timedelta(hours=hour),set(),probe)
            self.assertEqual(bool(held),hour>=36)
        self.assertEqual(times,[0,12,24,36])
        entry = dict(start=self.created,last=(self.now+timedelta(hours=70)).isoformat())
        self.assertTrue(rechecks.due(entry,self.now+timedelta(hours=71)))

    def test_08_foreign_decision(self):
        with self.assertRaises(ValueError):
            self.approve(chief=False)

    def test_09_edit_invalidates_decision(self):
        proof=self.approve()
        self.assertTrue(safety.matches(self.item,proof,"example"))
        self.assertFalse(safety.matches(self.item,proof,"changed"))
        for edits in (dict(title=["Edited","ਨਮੂਨਾ"]),dict(summary=["Example","ਬਦਲਿਆ"]),
                      dict(sources=[]),dict(image={"credit":"Example"})):
            self.assertFalse(safety.matches(dict(self.item,**edits),proof,"example"))
        self.assertFalse(desk.permitted(self.item,dict(approvals={"fiction":proof})))
        safety.save_decision(self.state,self.item,self.now,chief=True,created=self.created,evidence="example")
        self.assertTrue(safety.invalidate_edit(self.state,dict(self.item,image={"alt":"changed"}),"example"))
        self.assertNotIn("fiction",self.state["approvals"])

    def test_10_sensitive_override(self):
        for text in ("court order","FIR","arrest","minor","exit poll","voting instructions"):
            self.assertEqual(safety.tier(text),"C")
        for text in ("giraftar","ਅਦਾਲਤ","ਮੌਤ","ilzaam"):
            self.assertEqual(safety.tier(text,preview=True),"C")
        with self.assertRaises(ValueError):
            self.approve(evidence="Court order")
        with self.assertRaises(ValueError):
            self.approve(evidence="Court order", read_primary=True, primary=[self.url],confirmation="PUBLISH")
        self.url="https://example.org/fictional-order"
        self.item["sources"].append({"url":self.url})
        self.assertEqual(self.approve(evidence="Court order",read_primary=True,
                         primary=[self.url],confirmation="PUBLISH")["tier"],"C")

    def test_11_name_variation_is_only_a_review_cue(self):
        a,b = [desk.review_entry(str(i),"politics","2026-04-10",t,"https://example.org/"+str(i))
               for i,t in enumerate(("Gurpreet Sandhu speaks","Gurpreet Singh Sandhu replies"))]
        self.assertEqual(next(desk.groups([a,b]))[1],[b["ref"]])
        self.assertIn("check identity",desk.compare(a,b))

    def test_12_hostile_discovery_feed(self):
        def read(raw):
            return list(feeds.metadata(raw,{"example.org"},"Example"))
        with self.assertRaises((ValueError,ParseError)):
            read(b"<feed><broken>")
        xml = b"""<rss><channel><title>Example</title><item><title>&lt;script&gt;bad&lt;/script&gt;</title>
        <link>https://example.org/a</link><pubDate>Fri, 10 Apr 2026 12:00:00 GMT</pubDate></item></channel></rss>"""
        self.assertEqual(read(xml),[])
        self.assertIsNone(rechecks.probe("https://example.org/blocked"))

    def test_expiry_silence_pause(self):
        with self.assertRaises(ValueError):
            self.approve(created=(self.now-timedelta(hours=48)).isoformat())
        official = dict(self.item,id="sitting-example",kind="official",related="assembly")
        self.assertTrue(safety.automatic(official,self.opts,self.now))
        self.assertFalse(safety.automatic(self.item,self.opts,self.now))
        poll = self.now+timedelta(hours=48)
        rule = dict(self.opts,polls=[poll.isoformat()],exit_windows=[
            [poll.isoformat(),(poll+timedelta(hours=1)).isoformat()]])
        self.assertFalse(safety.automatic(dict(official,category="elections"),rule,self.now))
        self.assertTrue(safety.silent(rule,poll))
        self.assertFalse(safety.silent(rule,poll+timedelta(hours=1)))

    def test_balance_has_no_double_count(self):
        self.state["classification"]={"fiction":{"party":["Sample"],"region":["Puadh"]}}
        rechecks.record(self.state,[self.item,self.item],self.now)
        self.assertEqual(self.state["balance"]["2026-04"]["party"],{"Sample":1})
        self.assertEqual(self.state["balance"]["2026-04"]["region"]["Puadh"],1)

    def test_withdrawal_removes_lead_and_fallback(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            dist = root/"dist"
            (dist/"assets").mkdir(parents=True)
            (dist/withdraw.BUILTIN).write_text("window.punjabNewsBriefs="+json.dumps([self.item])+";")
            page=dist/"index.html"
            page.write_text('<a class="mast-headline">Sample</a><article id="lead-story">Sample</article>'
                            '<section data-lead="fiction"><div><p class="news-meta"><time>Today</time></p>'
                            '<h3>Sample</h3></div></section>')
            withdraw.remove(root,{"files":{}},{"fiction"})
            self.assertNotIn("Sample",page.read_text())
            self.assertEqual(withdraw.builtin(root),[])

    def test_offline_scan_to_release_and_edit_guard(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            dist = root/"dist"
            dist.mkdir()
            (root/"desk-state.json").write_text("{}")
            inv={"files":{}}
            withdraw.write(root,inv,desk.FEED,b'window.punjabNews = {"items":[],"checked_at":"2026-04-09T00:00:00Z"};')
            (root/"release.json").write_text(json.dumps(inv))
            official = dict(self.item,id="sitting-sample",kind="official",related="assembly",sources=[])
            mock=([official,self.item],[],[dict(name=desk.ASSEMBLY,ok=True)])
            with patch.dict(desk.os.environ,{},clear=True),patch.object(desk,"scan",return_value=mock),patch.object(
                    desk,"collect",return_value={}):
                desk.run(root,self.now)
            desk.guard(root,self.now)
            feed=withdraw.read_js(dist/desk.FEED)
            self.assertEqual([item["id"] for item in feed["items"]],["sitting-sample"])
            feed["items"].append(self.item)
            (dist/desk.FEED).write_text("window.punjabNews = "+json.dumps(feed)+";")
            with self.assertRaises(ValueError):
                desk.guard(root,self.now)

            feed["items"][-1]["kind"]="official"
            (dist/desk.FEED).write_text("window.punjabNews = "+json.dumps(feed)+";")
            with self.assertRaises(ValueError):
                desk.guard(root,self.now)

    def test_all_evidence_for_shared_static_and_rolling_id(self):
        pdf="https://cms.neva.gov.in/example.pdf"
        other="https://cms.neva.gov.in/second.pdf"
        a=dict(self.item,kind="official",sources=[{"url":pdf}])
        b=dict(a,sources=[{"url":other},{"url":other}])
        calls=[]
        def read(url):
            calls.append(url)
            return "deleted" if url==pdf else "sample"
        held=rechecks.check(self.state,[a,b],[],self.now,set(),read)
        self.assertCountEqual(calls,[pdf,other])
        self.assertIn("fiction",held)

    def test_title_change_and_unavailable_evidence(self):
        for hour, value in ((0,"one"),(12,None),(14,"two")):
            result=rechecks.check(self.state,[self.item],[],self.now+timedelta(hours=hour),
                                  set(),lambda u:value)
            self.assertEqual(bool(result),hour==14)
        self.assertEqual(rechecks.snapshot("title", b"<title>Correction from fixture</title>"),"warning")

    def test_scheduled_media_is_only_a_proposal(self):
        from test_desk import Checks
        a,b=Checks().pair()
        a["url"]="https://www.tribuneindia.com/test/a"
        b["url"]="https://punjabi.abplive.com/test/b"
        rows=[desk.review_entry(r["publisher"],"elections",r["date"],r["title"],r["url"]) for r in [a,b]]
        proposals=desk.mobile_review.proposals(rows,[a,b],set(),self.now.date())
        self.assertEqual(len(proposals),1)
        draft=next(iter(proposals.values()))
        self.assertEqual(draft["tier"],"B")
        self.assertIn("announced by the party",draft["titles"][0])
        self.assertNotIn("APPROVE",desk.mobile_review.form(draft))

    def test_official_table_and_pdf_checks(self):
        self.assertEqual(rechecks.snapshot("pdf",b"%PDF-1 %%EOF"),
                         desk.sha256(b"%PDF-1 %%EOF").hexdigest())
        with self.assertRaises(ValueError):
            rechecks.snapshot("table",b"<html>Access denied</html>")
        self.assertNotEqual(rechecks.snapshot("table",b"<table>Punjab 90</table>"),
                            rechecks.snapshot("table",b"<table>Punjab 80</table>"))
