"""Synthetic offline desk checks. Fixtures never enter dist."""
import unittest
import calendar
import json
from datetime import date
from desk import approval, assembly, merge, notice_card, reconcile, review_entry, TRIBUNE, ABP, groups, compare, media, GV
import prices


class Checks(unittest.TestCase):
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
