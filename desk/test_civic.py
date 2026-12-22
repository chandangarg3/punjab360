"""Synthetic publication tests. No publisher or production material."""
from datetime import date
import unittest
from unittest.mock import patch

import civic
from desk import RISK, review_entry, ABP, ABP_STATE, TRIBUNE
import operations


class Civic(unittest.TestCase):
    def setUp(self):
        self.today = date(2027,1,20)
        self.raw = {}
        self.bodies = {}
        self.health = []
        self.review = []
        self.held = set()
        self.rows = []
        self.add("example-van",19,"SVEEP mobile van in Chamkaur Sahib reached two villages for EVM mock votes",
                 "ਰੂਪਨਗਰ ਚਮਕੌਰ ਸਾਹਿਬ ਸਵੀਪ ਮੋਬਾਈਲ ਵੈਨ ਦੋ ਪਿੰਡਾਂ ਮੌਕ ਵੋਟ ਹਲਕੇ ਦੇ ਪਿੰਡ ਨਮੂਨਾ ਅਤੇ ਮਿਸਾਲ ਦੇ ਵੱਖ-ਵੱਖ ਪੋਲਿੰਗ ਬੂਥਾਂ")
        self.add("example-site",17,"Rupnagar EVM awareness exhibition at Sewa Kendra inspected",
                 "ਰੂਪਨਗਰ ਈਵੀਐਮ ਸੇਵਾ ਕੇਂਦਰ ਪ੍ਰਦਰਸ਼ਨੀ ਨਿਰੀਖਣ")

    def add(self,slug,day,title,body):
        url = "https://rupnagar.nic.in/"+slug+"/"
        stamp = f"{day:02}/01/2027"
        self.rows.append(f'<div class="pressRelease-content"><h2>{title}</h2><strong>Published on:</strong>{stamp}<a href="{url}">Example</a></div>')
        self.bodies[url] = f"{title} Publish Date : {stamp} {body}".encode()

    def scan(self):
        self.raw[civic.RUP]=("Rupnagar"+"".join(self.rows)).encode()
        return list(civic.reports(self.raw,self.today,self.bodies.__getitem__,self.review,
                                  self.health,self.held,review_entry))

    def test_numeric_agreement_and_dates(self):
        cards = self.scan()
        self.assertEqual(cards[0]["date"],"2027-01-19")
        self.assertEqual(len(cards[0]["sources"]),2)
        url=next(iter(self.bodies))
        ok=self.bodies[url]
        for wrong in [ok.replace(b"19/",b"18/"),ok.replace("ਦੋ".encode(),"ਅੱਠ".encode()),
                      ok+b" Correction",ok.replace("ਨਮੂਨਾ".encode(),"ਮਿਸਾਲ".encode())]:
            self.bodies[url]=wrong
            self.assertEqual(self.scan(),[])
        self.bodies[url]=ok
        self.rows.pop()
        self.assertFalse(self.scan())

    def test_failure_and_unsafe_links(self):
        self.rows[0]=self.rows[0].replace('rupnagar.nic.in/','rupnagar.nic.in.example.org/')
        self.assertFalse(self.scan())
        self.bodies.clear()
        self.assertFalse(self.scan())
        self.assertFalse(self.health[-1]['ok'])

    def test_staffing_needs_three_records(self):
        self.rows=[]
        self.add("test-course",16,"2027 Assembly election training of master trainers and sector officers",
                 "ਰੂਪਨਗਰ ਸਿਖਲਾਈ ਮਾਸਟਰ ਸੈਕਟਰ 2027")
        self.raw[civic.GUR] = b"Gurdaspur Vidhan Sabha Elections 2027 Data entry of Polling Personnel in NextGen DISE"
        self.assertFalse(self.scan())
        self.raw[civic.FAZ] = b"Fazilka Vidhan Sabha Election 2027 Enter Polling Staff Data nextgendise.punjab.gov.in"
        self.assertEqual(len(self.scan()[0]["sources"]),3)


class Meetings(unittest.TestCase):
    def test_agreement_and_guards(self):
        en = dict(publisher=TRIBUNE,url="https://en.example.org/news/a",author="Sample Writer",
                  title="ECI reviews Punjab Assembly election preparations for 2027",
                  description="ECI reviewed Punjab Assembly election preparations in Chandigarh.")
        pa = dict(publisher=ABP,url="https://pa.example.org/news/b",author="ਨਮੂਨਾ ਲੇਖਕ",
                  title="ਚੋਣ ਕਮਿਸ਼ਨ ਨੇ ਪੰਜਾਬ ਚੋਣ 2027 ਦੀਆਂ ਤਿਆਰੀਆਂ ਦਾ ਜਾਇਜ਼ਾ ਲਿਆ",
                  description="ਭਾਰਤੀ ਚੋਣ ਕਮਿਸ਼ਨ ਨੇ ਚੰਡੀਗੜ੍ਹ ਵਿੱਚ ਪੰਜਾਬ ਵਿਧਾਨ ਸਭਾ ਚੋਣਾਂ ਦੀਆਂ ਤਿਆਰੀਆਂ ਦਾ ਜਾਇਜ਼ਾ ਲਿਆ।")
        en["date"]=pa["date"]="2027-01-20"
        health=[dict(name=h,ok=True) for h in (TRIBUNE,ABP,ABP_STATE)]
        def run(rows,enabled=True):
            return operations.publish([],rows,health,date(2027,1,20),RISK,set(),[],elections=enabled)
        with patch.dict(operations.HOSTS,{TRIBUNE:{"en.example.org"},ABP:{"pa.example.org"}}):
            self.assertEqual(run([en,pa])[0]["category"],"elections")
            self.assertFalse(run([en,pa],False))
            self.assertFalse(run([en,en]))
            for change in (dict(date="2027-01-19"),dict(author=en["author"]),dict(context="ANI"),
                           dict(description="Proposed schedule"),dict(context="Correction"),dict(context="ਗ੍ਰਿਫ਼ਤਾਰ")):
                self.assertFalse(run([en,dict(pa,**change)]))
