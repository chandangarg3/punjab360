"""Compile the reviewed Python desk language and stop rules for the Worker."""
import json
from pathlib import Path

import civic
import corroborate
import desk
import meetings
import operations


def rules():
    return dict(topics=meetings.TOPICS,
                stop=[r.pattern for r in (desk.RISK, operations.EXTRA_HOLD, corroborate.HOLD, meetings.STOP)],
                offices=civic.DISTRICTS,
                district_stop=civic.STOP.pattern)


if __name__ == "__main__":
    Path(__file__).with_name("edge-rules.json").write_text(
        json.dumps(rules(), ensure_ascii=False, indent=2)+"\n",encoding="utf8",newline="\n")
