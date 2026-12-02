#!/usr/bin/env python3
"""L3.2: inventory cross-chapter references and citations.

Uses the generated full-book .aux when present to map dynamic labels
(thm:\\thetheorem etc.) to their chapters; falls back to literal labels.
"""
from __future__ import annotations

import collections
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
CHAPTERS = REPO / "chapters"
AUX = REPO / "Topology_by_Munkres.aux"
TOC = REPO / "Topology_by_Munkres.toc"

LABEL = re.compile(r"\\label\{([^}]+)\}")
NEWLABEL = re.compile(r"\\newlabel\{([^}]+)\}\{\{[^}]*\}\{(\d+)\}")
HYPERREF = re.compile(r"\\hyperref\[([^\]]+)\]")
REF = re.compile(r"\\(?:ref|eqref|pageref|autoref)\{([^}]+)\}")
FIG = re.compile(r"\\munkresfig(?:\[[^\]]*\])?\{([^}]+)\}")
CITE = re.compile(r"\\(?:cite|parencite|textcite)\s*\{([^}]+)\}")
TOC_CH = re.compile(
    r"\\contentsline \{chapter\}\{\\numberline \{(\d+)\}(.*?)\}\{(\d+)\}"
)


def chapter_number(path: Path) -> int:
    m = re.match(r"Chapter_(\d+)_", path.name)
    return int(m.group(1)) if m else 0


def chapter_starts() -> list[tuple[int, int]]:
    starts: list[tuple[int, int]] = []
    if TOC.exists():
        for line in TOC.read_text(encoding="utf-8").splitlines():
            m = TOC_CH.search(line)
            if m:
                starts.append((int(m.group(3)), int(m.group(1))))
    return sorted(starts)


def page_chapter(page: int, starts: list[tuple[int, int]]) -> int | None:
    found = None
    for start, ch in starts:
        if page >= start:
            found = ch
        else:
            break
    return found


def main() -> None:
    labels: dict[str, int] = {}
    starts = chapter_starts()

    if AUX.exists() and starts:
        for line in AUX.read_text(encoding="utf-8", errors="replace").splitlines():
            m = NEWLABEL.search(line)
            if not m:
                continue
            ch = page_chapter(int(m.group(2)), starts)
            if ch is not None:
                labels.setdefault(m.group(1), ch)
    else:
        for path in sorted(CHAPTERS.glob("Chapter_*.tex")):
            ch = chapter_number(path)
            text = path.read_text(encoding="utf-8")
            for m in LABEL.finditer(text):
                labels.setdefault(m.group(1), ch)
            for m in FIG.finditer(text):
                labels.setdefault(f"fig:{m.group(1)}", ch)

    refs: list[tuple[int, str, str]] = []
    cites: collections.Counter[int] = collections.Counter()
    for path in sorted(CHAPTERS.glob("Chapter_*.tex")):
        ch = chapter_number(path)
        text = path.read_text(encoding="utf-8")
        for m in HYPERREF.finditer(text):
            refs.append((ch, "hyperref", m.group(1)))
        for m in REF.finditer(text):
            refs.append((ch, "ref", m.group(1)))
        for m in CITE.finditer(text):
            cites[ch] += 1

    cross = [
        (ch, kind, target, labels.get(target))
        for ch, kind, target in refs
        if labels.get(target) not in (None, ch)
    ]

    print(f"labels={len(labels)} refs={len(refs)} cross={len(cross)}")
    print("cross by chapter:", dict(sorted(collections.Counter(c[0] for c in cross).items())))
    print("cites by chapter:", dict(sorted(cites.items())))
    print("examples:")
    for ch, kind, target, target_ch in cross[:25]:
        print(f"  ch{ch} {kind} {target} -> ch{target_ch}")


if __name__ == "__main__":
    main()
