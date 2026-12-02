#!/usr/bin/env python3
"""Summarize local preview usage from preview/usage.jsonl."""
from __future__ import annotations

import argparse
import collections
import datetime
import json
from pathlib import Path

LOG = Path(__file__).resolve().parent / "usage.jsonl"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--days", type=int, default=7)
    args = parser.parse_args()

    if not LOG.exists():
        print("no usage log yet; run a preview command first")
        return 0

    cutoff = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=args.days)
    events = []
    for line in LOG.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            event = json.loads(line)
            ts = datetime.datetime.fromisoformat(event["ts"])
        except Exception:
            continue
        if ts >= cutoff:
            events.append(event)

    print(f"events: {len(events)} (last {args.days} days)")
    if not events:
        return 0

    ok = sum(1 for e in events if e.get("status") == 0)
    commands = collections.Counter(e.get("command", "?") for e in events)
    modes = collections.Counter(e.get("mode", "?") for e in events if e.get("mode"))
    chapters = collections.Counter(str(e["chapter"]) for e in events if e.get("chapter") is not None)
    total = sum(float(e.get("duration_s", 0)) for e in events)

    print(f"ok/fail: {ok}/{len(events) - ok}")
    print("commands:", dict(sorted(commands.items())))
    if modes:
        print("build modes:", dict(sorted(modes.items())))
    if chapters:
        print("chapters:", dict(sorted(chapters.items(), key=lambda kv: -kv[1])))
    print(f"total command time: {total:.1f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
