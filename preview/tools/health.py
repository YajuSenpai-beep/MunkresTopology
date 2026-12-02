#!/usr/bin/env python3
"""Run the static project health checks in one place."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]

CHECKS = [
    ("figures", ["tools/check_figures.py"]),
    ("figures stale/orphans", ["tools/check_figures.py", "--stale", "--orphans"]),
    ("refs", ["preview/tools/check_refs.py"]),
    ("log", ["preview/tools/check_log.py"]),
]


def main() -> int:
    failed = 0
    for name, cmd in CHECKS:
        print(f"\n== {name} ==")
        proc = subprocess.run([sys.executable, *cmd], cwd=REPO)
        if proc.returncode != 0:
            failed += 1
    print(f"\nhealth: {len(CHECKS) - failed}/{len(CHECKS)} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
