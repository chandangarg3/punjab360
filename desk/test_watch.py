"""Synthetic publication clock and bilingual safety checks."""
from datetime import datetime, timedelta
import json
import unittest
from unittest.mock import patch

import watch
from watch import ASSEMBLY, IST, inspect


class WatchTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 4, 10, 0, 10, tzinfo=IST)
        common = {"checked_at": self.now.isoformat(), "sources": [{"name": ASSEMBLY, "ok": True}]}
        self.item = dict(id="example", kind="official", category="economy", date="2026-04-08",
                         desk=True, title=["Sample", "ਨਮੂਨਾ"], summary=["Sample", "ਨਮੂਨਾ"],
                         sources=[dict(url="https://example.org/")])
        self.desk = dict(common, cloud=True, items=[self.item])
        self.edge = dict(common, trigger="cloudflare-alarm", items=[])

    def check(self):
        return inspect(self.desk, self.edge, self.now)[1:]

    def test_heartbeat_and_review_items_are_not_news(self):
        for fields in ({"kind": "draft"}, {"verification": True}, {"observed": True},
                       {"id": "held"}, {"seats": [1]}, {"category": "weather"}):
            self.desk["items"].append({**self.item, "date": "2026-04-10", **fields})
        self.edge["withdrawn"] = ["held"]
        self.assertEqual(self.check(), ([], True))

    def test_supplement_and_hold(self):
        self.edge["items"] = [dict(self.item, related="assembly", date="2026-04-09")]
        self.assertEqual(self.check(), ([], False))
        self.desk["withdrawn"] = ["example"]
        self.assertEqual(self.check(), ([], True))

    def test_stalled_scan_even_with_new_copy(self):
        self.item["date"] = "2026-04-10"
        self.edge["checked_at"] = (self.now-timedelta(hours=6)).isoformat()
        self.assertEqual(self.check(), (["Cloudflare check outside its 5-hour window"], False))
        self.edge["health"] = []
        self.desk["checked_at"] = (self.now-timedelta(hours=6, minutes=1)).isoformat()
        self.assertEqual(len(self.check()[0]), 3)

    def test_incomplete_or_future_copy(self):
        self.item["date"] = "2026-04-11"
        self.assertEqual(self.check(), (["Future publication date"], True))
        self.item["title"][1] = ""
        self.assertTrue(self.check()[0])

    def test_response_is_data_only(self):
        self.assertEqual(watch.feed(b'window.punjabNews = {"items":[]};'), {"items":[]})
        with self.assertRaises(ValueError):
            watch.feed(b'window.punjabNews = {};alert(1);')

    def test_wait_for_published_snapshot(self):
        def snapshot(hours):
            return b"window.punjabNews = " + json.dumps(dict(
                self.desk,checked_at=(self.now-timedelta(hours=hours)).isoformat())).encode() + b";"
        with patch.object(watch, "sleep") as pause, patch.object(
                watch, "fetch", side_effect=[snapshot(7),OSError(),snapshot(0)]):
            self.assertEqual(watch.published(self.now),self.desk)
            self.assertEqual(pause.call_count,2)
        with patch.object(watch, "sleep"), patch.object(watch, "fetch",return_value=snapshot(1)) as get:
            live = watch.published(self.now)
            self.assertTrue(watch.delivery(live,self.now,self.now)[0])
            self.assertFalse(watch.delivery(live,self.now,self.now)[1])
            self.assertTrue(watch.delivery(live,self.now,self.now+timedelta(minutes=5))[1])
            self.assertEqual(watch.delivery(self.desk,self.now,self.now),([],[]))
            self.assertEqual(get.call_count,4)
        with patch.object(watch,"sleep"), patch.object(watch,"fetch",return_value=snapshot(7)):
            stale = watch.published(self.now)
            self.assertIn("Published desk check outside its 6-hour window",inspect(stale,self.edge,self.now)[1])

    def test_morning_freshness_alert_is_separate_from_primary_scan(self):
        with patch.object(watch, "datetime") as clock, patch.object(watch, "fetch", return_value=b"{}"), \
             patch.object(watch, "feed"), patch.object(watch, "inspect", return_value=([], [], True)), \
             patch.dict(watch.os.environ, {"BACKUP_CHECK": "true", "GITHUB_STEP_SUMMARY": "", "GITHUB_ACTIONS":"false"}), \
             patch("builtins.print"):
            clock.now.return_value = self.now.replace(hour=8)
            self.assertEqual(watch.main(), 1)
            watch.os.environ["BACKUP_CHECK"] = "false"
            self.assertEqual(watch.main(), 0)
