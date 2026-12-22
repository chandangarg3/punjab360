"""Keep the scheduled newsroom and Cloudflare publication criteria aligned."""
import json
import unittest
from pathlib import Path

from make_edge_rules import rules


class WorkerPolicy(unittest.TestCase):
    def test_worker_has_current_desk_rules(self):
        deployed = json.loads(Path(__file__).with_name("edge-rules.json").read_bytes())
        self.assertEqual(deployed, json.loads(json.dumps(rules())),
                         "Rebuild edge-rules.json with make_edge_rules.py and review the changes.")
