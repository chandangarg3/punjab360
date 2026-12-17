"""Reuse the approved Python allowlist and topic rules in the Cloudflare alarm."""
from pathlib import Path
import json
from desk import READERS, SOURCES, ASSEMBLY, RBI, TOPICS, EXCLUDE, LOCAL, TRIBUNE, ABP, ABP_STATE, GV


def config():
    return json.dumps(dict(
        assembly=dict(name=ASSEMBLY,url=SOURCES[ASSEMBLY]),
        rbi=dict(name=RBI,url=SOURCES[RBI]),
        media=[dict(name=n,url=SOURCES[n],**{**opts,"hosts":sorted(opts["hosts"])},
                    regional=n in (TRIBUNE,ABP,ABP_STATE),india=n==GV) for n,opts in READERS.items()],
        topics=TOPICS,exclude=EXCLUDE.pattern,local=LOCAL.pattern),indent=2,ensure_ascii=False)+"\n"


if __name__ == "__main__":
    Path(__file__).with_name("reader.json").write_text(config(),encoding="utf8",newline="\n")
