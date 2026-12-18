"""Synthetic records only. Nothing in this module is submitted to the publication service."""
from datetime import date
from hashlib import sha256
import unittest
from proceedings import BASE, checked


class Proceedings(unittest.TestCase):
    def setUp(self):
        self.posted = "2024-02-10"
        self.today = date(2024, 2, 11)
        self.pdf = b"%PDF-1.4 synthetic %%EOF"
        self.docs = {"a":("Synthetic listing","example.pdf",sha256(self.pdf).hexdigest())}
        self.records = [("sample","politics",[("a",7,"Sample")],["Sample","ਨਮੂਨਾ"],["Text","ਪਾਠ"])]
        self.url = BASE+"example.pdf"
        self.links = [(self.url,"Synthetic listing",self.posted)]
        self.flags = []

    def read(self, get=None):
        return list(checked(self.links,self.today,get or (lambda *_:self.pdf),
                            lambda *flag:self.flags.append(flag),self.docs,self.records,self.posted))

    def test_exact_document_and_listing(self):
        card, = self.read()
        self.assertEqual(card["date"],self.posted)
        self.assertEqual(card["sources"][0]["url"],self.url+"#page=7")
        self.assertEqual(card["kind"],"official")
        for day in (date(2024,2,9),date(2024,2,18)):
            self.today=day
            self.assertEqual(self.read(),[])

    def test_changed_content_and_ambiguous_links(self):
        self.assertFalse(self.read(lambda *_:b"%PDF-1.4 updated %%EOF"))
        self.links.append(("https://example.org/new.pdf","Synthetic listing",self.posted))
        self.assertFalse(self.read())
        self.assertEqual(self.flags,[(self.url,True)]*2)

    def test_missing_or_unavailable_not_a_correction(self):
        self.assertFalse(self.read(lambda *_:b"<html>outage</html>"))
        self.links=[]
        self.assertFalse(self.read())
        self.assertEqual(self.flags,[(self.url,False)])

    def test_all_evidence_required(self):
        self.records[0][2].append(("b",2,"Synthetic second source"))
        self.assertFalse(self.read())
