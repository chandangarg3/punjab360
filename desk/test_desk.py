"""Synthetic offline desk checks. Fixtures never enter dist."""
import unittest
import calendar
import json
from datetime import date
from desk import approval, assembly, merge, notice_card, reconcile, review_entry, TRIBUNE, ABP, groups, compare, media, GV
import prices
import corroborate
from desk import RISK


class Checks(unittest.TestCase):
    def pair(self):
        return [
            dict(publisher=TRIBUNE,author="Example Writer",date="2026-04-10",url="https://one.example.org/a",
                 title="Punjab Assembly elections 2027: Congress releases first list of 12 candidates",
                 description="Congress announced 12 candidates in its first list."),
            dict(publisher=ABP,author="ਨਮੂਨਾ ਲੇਖਕ",date="2026-04-10",url="https://two.example.org/b",
                 title="ਪੰਜਾਬ ਵਿਧਾਨ ਸਭਾ ਚੋਣਾਂ 2027: ਕਾਂਗਰਸ ਨੇ ੧੨ ਉਮੀਦਵਾਰਾਂ ਦੀ ਪਹਿਲੀ ਸੂਚੀ ਜਾਰੀ ਕੀਤੀ",
                 description="ਕਾਂਗਰਸ ਨੇ 12 ਉਮੀਦਵਾਰ ਐਲਾਨੇ।")]

    def test_synthetic_list_crosscheck(self):
        a,b=self.pair()
        cards=list(corroborate.briefs([a,b,b],RISK))
        self.assertEqual(len(cards),1)
        self.assertEqual(cards[0]["category"],"elections")
        self.assertEqual(len(cards[0]["sources"]),2)
        self.assertNotIn("Example Writer",str(cards))
        for change in (dict(date="2026-04-11"),dict(author="PTI"),dict(author=a["author"]),
                       dict(publisher=TRIBUNE),dict(description="ਕਾਂਗਰਸ ਨੇ 13 ਉਮੀਦਵਾਰ ਐਲਾਨੇ"),
                       dict(title=b["title"].replace("ਪਹਿਲੀ","ਦੂਜੀ")),dict(context="Correction"),
                       dict(title=b["title"]+" ਕਤਲ"),dict(title=b["title"]+" ਨਹੀਂ"),
                       dict(title=b["title"].replace("੧੨","੧੩")),dict(title=b["title"].replace("2027","2022"))):
            self.assertFalse(list(corroborate.briefs([a,dict(b,**change)],RISK)),change)
        for hold in ("rumour","results","voter turnout","allegation","corruption","withdrawal","PTI","?"):
            self.assertFalse(list(corroborate.briefs([a,b,dict(a,title=a["title"]+" "+hold)],RISK)))
        self.assertFalse(list(corroborate.briefs([a],RISK)))
        prev,_=merge([],cards,date(2026,4,10))
        unchanged,warning=merge(prev,[dict(cards[0],title=["Changed","ਬਦਲਿਆ"])],date(2026,4,10))
        self.assertEqual(prev,unchanged)
        self.assertTrue(warning)
        paused,warning=merge(prev,cards,date(2026,4,10),{a["url"]})
        self.assertEqual(paused,[])
        self.assertTrue(warning)
        self.assertEqual(merge(prev,[dict(cards[0],id="next-day")],date(2026,4,11))[0],prev)

    def test_synthetic_rally_and_cabinet(self):
        a,b=self.pair()
        a.update(title="Punjab polls 2027: BJP holds a rally in Ludhiana",description="BJP held a rally in Ludhiana")
        b.update(title="ਪੰਜਾਬ ਚੋਣਾਂ 2027: ਭਾਜਪਾ ਨੇ ਲੁਧਿਆਣਾ ਵਿੱਚ ਰੈਲੀ ਕੀਤੀ",description="ਲੁਧਿਆਣਾ ਵਿੱਚ ਭਾਜਪਾ ਦੀ ਰੈਲੀ")
        self.assertEqual(next(corroborate.briefs([a,b],RISK))["category"],"elections")
        self.assertFalse(list(corroborate.briefs([a,dict(b,title=b["title"].replace("ਲੁਧਿਆਣਾ","ਮੋਗਾ"))],RISK)))
        a.update(title="Punjab Cabinet meets in Chandigarh",description="Punjab Cabinet met today")
        b.update(title="ਪੰਜਾਬ ਕੈਬਨਿਟ ਦੀ ਚੰਡੀਗੜ੍ਹ ਵਿੱਚ ਮੀਟਿੰਗ ਹੋਈ",description="ਪੰਜਾਬ ਕੈਬਨਿਟ ਦੀ ਮੀਟਿੰਗ")
        self.assertEqual(next(corroborate.briefs([a,b],RISK))["category"],"politics")

    def test_synthetic_transfer(self):
        from unittest.mock import patch
        a,b=self.pair()
        a.update(title="Moga Congress leader Test Person joins BJP",description="Test Person from Congress joined BJP.")
        b.update(title="ਮੋਗਾ ਦੇ ਕਾਂਗਰਸੀ ਨੇ ਛੱਡਿਆ ਪਾਰਟੀ ਦਾ ਸਾਥ, ਭਾਜਪਾ ਵਿੱਚ ਸ਼ਾਮਲ ਹੋਏ",
                 description="ਨਮੂਨਾ ਨਾਮ ਨੇ ਕਾਂਗਰਸ ਨੂੰ ਅਲਵਿਦਾ ਕਿਹਾ। ਭਾਜਪਾ ਵਿੱਚ ਸ਼ਾਮਲ ਹੋਏ।",url="https://two.example.org/a-test-person-b")
        with patch.dict(corroborate.NAMES,{"Test Person":"ਨਮੂਨਾ ਨਾਮ"}):
            self.assertEqual(next(corroborate.briefs([a,b],RISK))["category"],"politics")
            for change in (dict(url="https://two.example.org/a"),dict(title=b["title"]+" ਵਿਧਾਇਕ"),
                           dict(description="ਕਾਂਗਰਸ ਤੋਂ ਭਾਜਪਾ ਵਿੱਚ ਸ਼ਾਮਲ"),dict(title=b["title"].replace("ਮੋਗਾ","ਪਟਿਆਲਾ"))):
                self.assertFalse(list(corroborate.briefs([a,dict(b,**change)],RISK)))

    def test_synthetic_food_prices(self):
        def sample(year):
            rows=[dict(year=str(year),month="March",division="Food and beverages",state="Punjab",
                       series="Current",base_year="2024",code="01",imputation=None,group=None,item=None,
                       sub_class=None,sector=s,index="102" if year==2027 else "100",inflation="2",
                       **{"class":None}) for s in ("Combined","Rural","Urban")]
            return dict(statusCode=True,meta_data=dict(page=1),data=rows)
        new=sample(2027)
        def read(url):
            return json.dumps(new if "year=2027" in url else sample(2026))
        def card():
            return prices.food_card({"period":"2027-03"},read,{},date(2027,4,12))
        self.assertIn("2.00%",card()["title"][0])
        for change in (dict(inflation="3"),dict(state="Other"),dict(sector="Urban"),dict(code="02"),dict(year="2026")):
            new=sample(2027)
            new["data"][0].update(change)
            with self.assertRaises(ValueError):
                card()

    def test_synthetic_bulletin_requires_sitting_and_two_files(self):
        u="https://cms.neva.gov.in/NeVA/PB/FileStructures/Notices/"
        close=f'<a href="{u}a.pdf">Sine-die 10th April 2026 - (10/04/2026)</a>'
        paper=f'<a href="{u}b.pdf">ਬੁਲੇਟਿਨ ਨੰ: 1 ਸ਼ੁੱਕਰਵਾਰ, 10 ਅਪ੍ਰੈਲ, 2026 - (11/04/2026)</a>'
        def items(body,get=lambda url,_:b"%PDF-"+url.encode()+b" %%EOF"):
            return list(assembly(body.encode(),date(2026,4,11),[],get))
        self.assertEqual(len(items(close+paper)),2)
        self.assertEqual(items(paper),[])
        self.assertEqual(len(items(close+paper,lambda *_:b"%PDF-1 %%EOF")),1)
        self.assertEqual(len(items(close+paper.replace("10 ","11 "))),1)

    def test_prices_recalculate_and_fail_closed(self):
        today = date(2027,2,15)
        rows = [dict(base_year="2024",year=str(y),month=calendar.month_name[m],series="Current",
                     state=place,sector=sector,division="CPI (General)",group=None,item=None,
                     sub_class=None,imputation=None,index=str(100+2*int(y==year)),inflation="2.00",**{"class":None})
                for year,m in [(2027,1),(2026,12)] for y in (year,year-1)
                for place,sector in prices.SERIES]
        def data(records):
            return json.dumps(dict(data=records,statusCode=True,meta_data=dict(totalPages=1,totalRecords=len(records))))
        card = prices.card(data(rows),today,{"punjab-prices-2027-01":"2027-02-12"})
        self.assertEqual(card["rates"],[2]*4)
        self.assertEqual(card["date"],"2027-02-12")
        self.assertTrue(card["observed"])
        self.assertIn("year=2025,2026,2027",prices.query(today))
        for change in [dict(inflation="2.04"),dict(index="0"),dict(base_year="2012"),dict(group="food"),dict(imputation="Y")]:
            with self.assertRaises(ValueError):
                prices.check(data([dict(rows[0],**change)]+rows[1:]),today)
        for changed in (rows[1:],rows+rows[:1]):
            with self.assertRaises((ValueError,KeyError)):
                prices.check(data(changed),today)

    def test_bilingual_conflicts_never_auto_approve(self):
        a,b = [review_entry(pub,"elections","2026-04-10",title,"https://example.org/"+str(i))
               for i,(pub,title) in enumerate([(TRIBUNE,"Ludhiana elections for 100 seats"),
                                               (ABP,"ਲੁਧਿਆਣਾ ਚੋਣਾਂ ੯੦ ਸੀਟਾਂ")])]
        self.assertEqual(list(groups([a,b]))[0][1],[b["ref"]])
        self.assertIn("differing",compare(a,b))
        self.assertIn("check origin",compare(a,dict(b,title="ਲੁਧਿਆਣਾ ਚੋਣਾਂ ੧੦੦ ਸੀਟਾਂ")))
        self.assertFalse(list(groups([a,dict(b,publisher=TRIBUNE)]))[0][1])
        self.assertFalse(list(groups([a,dict(b,date="2026-04-12")]))[0][1])

    def test_global_feed_requires_punjab_and_scope(self):
        items = "".join(f"<item><title>{t}</title><link>https://globalvoices.org/{i}</link>"
                        "<pubDate>Fri, 10 Apr 2026 07:30:00 +0000</pubDate></item>"
                        for i,t in enumerate(("Delhi elections","Punjab fog","Punjab elections","Punjab elections Pakistan")))
        feed = f"<rss><channel><title>Global Voices</title>{items}</channel></rss>".encode()
        self.assertEqual([r["title"] for r in media(feed,GV,date(2026,4,10))],["Punjab elections"])

    def test_synthetic_tables(self):
        short = "<tr><td>No</td><td>State</td><td>Amount to be raised (₹ Crore)</td><td>Amount Accepted (₹ Crore)</td><td>x</td><td>y</td></tr>"
        short += "<tr><td>1</td><td>Punjab</td><td>100</td><td>90</td><td>x</td><td>y</td></tr>"
        full = """April 10, 2026 (₹ Crore)<table>
        <tr><td></td><td>PUNJAB SGS 2040</td><td>GOA SGS 2040</td></tr>
        <tr><td>Notified Amount</td><td>100</td><td>10</td></tr>
        <tr><td>Total Allotment Amount</td><td>90</td><td>5</td></tr></table>"""
        day = date(2026,4,10)
        self.assertEqual(reconcile(short, full, day), (100,90))
        for changed in [full.replace("90","80"),full.replace("Crore","Lakh"),full.replace("April","June"),full.replace("PUNJAB","OTHER")]:
            with self.assertRaises(ValueError):
                reconcile(short, changed, day)

    def test_agenda_replaced_once(self):
        day = "2026-04-10"
        url = "https://cms.neva.gov.in/NeVA/PB/FileStructures/Notices/example.pdf"
        agenda = notice_card("List of Business 10th April 2026",day,url)
        closing = notice_card("Sine-die 10th April 2026",day,url)
        self.assertIsNone(notice_card("Allegation 10th April 2026",day,url))
        result, _ = merge([], [agenda, closing, agenda], date.fromisoformat(day))
        self.assertEqual([r["phase"] for r in result], ["close"])
        stable, warnings = merge(result,[dict(closing,evidence="changed")],date.fromisoformat(day))
        self.assertEqual(result, stable)
        self.assertTrue(warnings)
        raw = f'<a href="{url}">Sine-die 10th April 2026 - (10/04/2026)</a>'.encode()
        held = []
        self.assertEqual(list(assembly(raw,date.fromisoformat(day),held,lambda *_: b"HTML")),[])
        self.assertTrue(held)
        self.assertFalse(list(assembly(raw,date(2026,4,9),[],lambda *_: b"%PDF-1.4 %%EOF")))

    def test_only_verified_owner_can_approve_current_evidence(self):
        leads = [review_entry(pub,"politics","2026-04-10","Synthetic",f"https://example.org/{i}")
                 for i,pub in enumerate((TRIBUNE,ABP))]
        env = dict(RECORD_IDS=" ".join(r["ref"] for r in leads), GITHUB_ACTOR="chandangarg3",
                   GITHUB_TRIGGERING_ACTOR="chandangarg3", GITHUB_RUN_ATTEMPT="1", VERIFIED="true",
                   GITHUB_EVENT_NAME="workflow_dispatch", TITLE_EN="Sample", TITLE_PA="ਨਮੂਨਾ",
                   TEXT_EN="Sample", TEXT_PA="ਨਮੂਨਾ", DESK_TOPIC="politics")
        self.assertEqual(approval(leads,env)["kind"],"approved")
        for override in [dict(VERIFIED="false"),dict(GITHUB_ACTOR="other"),dict(RECORD_IDS=leads[0]["ref"]),
                         dict(TEXT_PA="English"),dict(RECORD_IDS="expired"),dict(DESK_TOPIC="weather"),
                         dict(TEXT_PA="੫ ਸੀਟਾਂ",TEXT_EN="6 seats")]:
            with self.assertRaises(ValueError):
                approval(leads,dict(env,**override))


if __name__ == "__main__":
    unittest.main()
