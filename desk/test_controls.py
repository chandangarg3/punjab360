"""Purely synthetic controls and times in a temporary directory."""
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
import desk_controls
import safety


class Controls(unittest.TestCase):
    def test_changed_revision_and_invalid_windows(self):
        with TemporaryDirectory() as d:
            path=Path(d)/"controls.json"
            start="2031-01-10T09:00:00+05:30"
            end="2031-01-12T09:00:00+05:30"
            old=dict(pause=True,polls=[],exit_windows=[])
            path.write_text(json.dumps(old))
            new=dict(pause=False,polls=[end],exit_windows=[[start,end]])
            msg=dict(action="settings",topic="controls",hash=safety.digest(old),target="",settings=new)
            for bad in [dict(pause=1),dict(polls=["bad"]),dict(exit_windows=[[end,start]]),dict(extra=1)]:
                with self.assertRaises(ValueError):
                    desk_controls.change(path,dict(msg,settings={**new,**bad}))
            self.assertEqual(json.loads(path.read_bytes()),old)
            desk_controls.change(path,msg)
            self.assertEqual(json.loads(path.read_bytes()),new)
            self.assertTrue(safety.silent(new,safety.instant(start)))
            with self.assertRaises(ValueError):
                desk_controls.change(path,msg)
            self.assertFalse(safety.automatic(dict(kind="approved"),new,safety.instant(end)))
