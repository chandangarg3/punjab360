"""Synthetic CPI observations only, including a year boundary."""
import calendar
from datetime import date
import json
import unittest

import prices
import reports


class TestTrend(unittest.TestCase):
    def setUp(self):
        self.now = date(2028, 3, 18)
        self.rows = [dict(base_year="2024", series="Current", year=str(y), month=calendar.month_name[m],
                          division="CPI (General)", state=area, sector=sector, group=None, item=None,
                          sub_class=None, imputation=None, index=str(100+3*int(y==year)),
                          inflation="3.00", **{"class": None})
                     for year,m in [(2027,10),(2027,11),(2027,12),(2028,1),(2028,2)]
                     for y in (year,year-1) for area,sector in prices.SERIES]
        self.general = prices.card(self.raw(),self.now,{})

    def raw(self):
        return json.dumps(dict(data=self.rows, statusCode=True,
                               meta_data=dict(totalPages=1,totalRecords=len(self.rows))))

    def run_report(self):
        return reports.trend(self.general, lambda _: self.raw(),
                             {"pb-price-trend-2028-02":"2028-03-15"}, self.now)

    def test_rolling_window(self):
        card = self.run_report()
        self.assertEqual(card["date"], "2028-03-15")
        self.assertTrue(card["observed"])
        self.assertEqual(card["history"][0], ["2027-10",3,3,3,3])
        self.assertEqual(card["history"][-1][0],"2028-02")
        self.assertEqual(len(card["history"]),5)
        self.assertIn("year=2026,2027,2028",card["sources"][0]["url"])
        self.assertTrue(all(len(s)<=360 and len(s.split())<=80 for s in card["summary"]))

    def test_unreconciled_earlier_rate(self):
        self.rows[1]["inflation"]="25"
        with self.assertRaises(ValueError):
            self.run_report()

    def test_missing_earlier_sector(self):
        self.rows.pop(3)
        with self.assertRaises(KeyError):
            self.run_report()

    def test_disagreeing_snapshot(self):
        self.general["prior"][2] += 0.02
        with self.assertRaises(ValueError):
            self.run_report()
