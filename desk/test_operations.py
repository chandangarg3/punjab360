"""Synthetic offline publication and correction checks."""
from datetime import date, timedelta
import json
import unittest
from unittest.mock import patch

from desk import ABP, ABP_STATE, RISK, TRIBUNE
import operations
import prices


class Operations(unittest.TestCase):
    def setUp(self):
        self.today = date(2026,4,10)
        self.a = dict(publisher=TRIBUNE,author="Example Writer",date="2026-04-10",
                      url="https://a.example.org/news/example",
                      title="Punjab Assembly elections 2027: Congress releases first list of 12 candidates",
                      description="Congress announced 12 candidates in its first list.")
        self.b = dict(publisher=ABP,author="ਨਮੂਨਾ ਲੇਖਕ",date="2026-04-10",
                      url="https://b.example.org/news/example",
                      title="ਪੰਜਾਬ ਵਿਧਾਨ ਸਭਾ ਚੋਣਾਂ 2027: ਕਾਂਗਰਸ ਨੇ ੧੨ ਉਮੀਦਵਾਰਾਂ ਦੀ ਪਹਿਲੀ ਸੂਚੀ ਜਾਰੀ ਕੀਤੀ",
                      description="ਕਾਂਗਰਸ ਨੇ 12 ਉਮੀਦਵਾਰ ਐਲਾਨੇ।")
        self.health = [dict(name=s,ok=True) for s in (TRIBUNE,ABP,ABP_STATE)]
        self.held = set()
        self.warnings = []
        hosts = patch.dict(operations.HOSTS, {TRIBUNE:{"a.example.org"},ABP:{"b.example.org"}})
        hosts.start()
        self.addCleanup(hosts.stop)

    def publish(self, *pool, existing=(), elections=True):
        return operations.publish(existing, list(pool), self.health, self.today, RISK,
                                  self.held, self.warnings, elections=elections)

    def test_independent_reporting_and_deduplication(self):
        cards = self.publish(self.a,self.b)
        self.assertEqual(len(cards),1)
        self.assertEqual(cards[0]["kind"],"corroborated")
        self.assertEqual(len(cards[0]["sources"]),2)
        self.assertIn("12",cards[0]["title"][1])
        for row in (self.a,self.b):
            for key in ("title","author","description"):
                self.assertNotIn(row[key],str(cards))
        self.assertEqual(self.publish(self.a,self.b,existing=cards),cards)
        self.assertEqual(self.publish(self.a,self.b,elections=False),[])
        self.held.add(cards[0]["id"])
        self.assertEqual(self.publish(self.a,self.b),[])

    def test_insufficient_or_controversial_evidence(self):
        self.assertFalse(self.publish(self.a))
        for change in (dict(author=self.a["author"]),dict(context="Correction"),
                       dict(context="ਵਿਵਾਦ"),dict(context="PTI"),dict(context="court order"),
                       dict(url="https://elsewhere.example.org/news/example"),
                       dict(date="2026-04-09"),dict(description="ਕਾਂਗਰਸ ਨੇ 13 ਉਮੀਦਵਾਰ ਐਲਾਨੇ।"),
                       dict(title=self.b["title"].replace("ਪਹਿਲੀ","ਦੂਜੀ"))):
            self.assertFalse(self.publish(self.a,dict(self.b,**change)),change)
        self.health[-1]["ok"] = False
        self.assertFalse(self.publish(self.a,self.b))

    def test_no_automatic_campaign_copy(self):
        self.a.update(title="Punjab polls 2027: BJP holds a rally in Ludhiana",description="BJP held a rally in Ludhiana")
        self.b.update(title="ਪੰਜਾਬ ਚੋਣਾਂ 2027: ਭਾਜਪਾ ਨੇ ਲੁਧਿਆਣਾ ਵਿੱਚ ਰੈਲੀ ਕੀਤੀ",description="ਲੁਧਿਆਣਾ ਵਿੱਚ ਭਾਜਪਾ ਦੀ ਰੈਲੀ")
        self.assertFalse(self.publish(self.a,self.b))

    def test_withdraw_and_do_not_restore(self):
        self.a.update(title="Punjab Cabinet meets in Chandigarh", description="Punjab Cabinet met today")
        self.b.update(title="ਪੰਜਾਬ ਕੈਬਨਿਟ ਦੀ ਚੰਡੀਗੜ੍ਹ ਵਿੱਚ ਮੀਟਿੰਗ ਹੋਈ",description="ਪੰਜਾਬ ਕੈਬਨਿਟ ਦੀ ਮੀਟਿੰਗ")
        cards = self.publish(self.a,self.b)
        self.assertEqual(cards[0]["category"],"politics")
        self.assertFalse(self.publish(dict(self.a,context="Correction"),self.b,existing=cards))
        self.assertIn(cards[0]["id"],self.held)
        self.assertTrue(self.warnings)
        self.assertFalse(self.publish(self.a,self.b))

    def test_schedule_margin(self):
        self.assertLess(operations.REFRESH + timedelta(hours=2), timedelta(hours=6))

    def test_monthly_comparison(self):
        from urllib.parse import parse_qs, urlsplit
        def get(url):
            q = parse_qs(urlsplit(url).query)
            code = q["division_code"][0]
            year = q["year"][0]
            rows = [dict(series="Current",base_year="2024",month="March",year=year,
                         state="Punjab",sector=sector,code=code.zfill(2),
                         division={"6":"Health","10":"Education services"}[code],
                         index="102" if year=="2026" else "100",inflation="2.00",
                         group=None,item=None,sub_class=None,imputation=None,**{"class":None})
                    for sector in ("Combined","Rural","Urban")]
            return json.dumps(dict(statusCode=True,meta_data=dict(page=1),data=rows))
        make = lambda fn: prices.services_card({"period":"2026-03"},fn,{"pb-services-2026-03":"2026-04-08"},self.today)
        card = make(get)
        self.assertEqual(card["date"],"2026-04-08")
        self.assertTrue(card["observed"])
        self.assertEqual(len(set(s["url"] for s in card["sources"])),4)
        self.assertTrue(all(len(t)<=360 and len(t.split())<=80 for t in card["summary"]))
        for before, after in (("2.00","7.00"),("Urban","Rural"),("Punjab","Other"),("Health","Other")):
            with self.assertRaises(ValueError):
                make(lambda url:get(url).replace(before,after))
