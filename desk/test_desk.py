"""Synthetic offline desk checks. Fixtures never enter dist."""
import unittest
from datetime import date
from desk import approval, assembly, merge, notice_card, reconcile, review_entry, TRIBUNE, ABP


class Checks(unittest.TestCase):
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
                         dict(TEXT_PA="English"),dict(RECORD_IDS="expired"),dict(DESK_TOPIC="weather")]:
            with self.assertRaises(ValueError):
                approval(leads,dict(env,**override))


if __name__ == "__main__":
    unittest.main()
