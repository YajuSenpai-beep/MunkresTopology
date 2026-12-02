#!/usr/bin/env python3
"""Summarize the last LaTeX log for errors, undefined refs/citations and bad boxes."""
from __future__ import annotations

import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
LOG = REPO / "Topology_by_Munkres.log"

PATTERNS = {
    "overfull_hbox": re.compile(r"Overfull \\hbox"),
    "underfull_hbox": re.compile(r"Underfull \\hbox"),
    "undefined_ref": re.compile(r"LaTeX Warning: Reference .* undefined"),
    "undefined_cite": re.compile(r"LaTeX Warning: Citation .* undefined"),
    "undefined_any": re.compile(r"There were undefined references"),
    "labels_changed": re.compile(r"Label\(s\) may have changed"),
    "latex_error": re.compile(r"^! LaTeX Error:", re.M),
    "missing_file": re.compile(r"File .* not found"),
}


def main() -> int:
    if not LOG.exists():
        print("log missing: run xelatex/make first")
        return 0

    text = LOG.read_text(encoding="utf-8", errors="replace")
    counts = {name: len(pat.findall(text)) for name, pat in PATTERNS.items()}
    print(" ".join(f"{name}={count}" for name, count in counts.items()))

    severe = counts["latex_error"] + counts["undefined_ref"] + counts["undefined_cite"] + counts["missing_file"]
    if severe:
        print("severe issues found; first few matching lines:")
        shown = 0
        for line in text.splitlines():
            if any(pat.search(line) for pat in (PATTERNS["latex_error"], PATTERNS["undefined_ref"], PATTERNS["undefined_cite"], PATTERNS["missing_file"])):
                print("  " + line[:200])
                shown += 1
                if shown >= 10:
                    break
    return 1 if severe else 0


if __name__ == "__main__":
    sys.exit(main())
