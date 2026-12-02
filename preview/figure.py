#!/usr/bin/env python3
"""L3.3: locate a figure's chapter, preview page, and printed book page."""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

PREVIEW_DIR = Path(__file__).resolve().parent
REPO = PREVIEW_DIR.parent
CHAPTERS = REPO / "chapters"
GENERATED = PREVIEW_DIR / "generated"
OUT = PREVIEW_DIR / "out"
CATALOG = PREVIEW_DIR / "figure_catalog.json"


def chapter_number(path: Path) -> int:
    m = re.match(r"Chapter_(\d+)_", path.name)
    return int(m.group(1)) if m else 0


def find_chapter(number: str) -> Path | None:
    esc = re.escape(number)
    patterns = [
        re.compile(rf"\\munkresfig(?:\[[^\]]*\])?\{{{esc}\}}"),
        re.compile(rf"\\includegraphics(?:\[[^\]]*\])?\{{images/{esc}\}}"),
        re.compile(rf"\\label\{{fig:{esc}\}}"),
    ]
    for path in sorted(CHAPTERS.glob("Chapter_*.tex")):
        text = path.read_text(encoding="utf-8")
        if any(p.search(text) for p in patterns):
            return path

    if CATALOG.exists():
        try:
            entry = json.loads(CATALOG.read_text(encoding="utf-8"))["figures"].get(number)
            if entry and entry.get("chapter_file"):
                return REPO / entry["chapter_file"]
        except Exception:
            pass
    return None


def start_page(ch: int) -> int | None:
    generated = GENERATED / f"preview-ch{ch:02d}.tex"
    if not generated.exists():
        subprocess.run(
            [sys.executable, str(PREVIEW_DIR / "generate_previews.py")],
            cwd=REPO,
            check=True,
        )
    m = re.search(r"书内起始页 (\d+)", generated.read_text(encoding="utf-8"))
    return int(m.group(1)) if m else None


def preview_pdf(ch: int) -> Path:
    return OUT / f"ch{ch:02d}" / f"preview-ch{ch:02d}.pdf"


def ensure_pdf(ch: int) -> Path:
    pdf = preview_pdf(ch)
    if not pdf.exists():
        subprocess.run(
            [sys.executable, str(PREVIEW_DIR / "preview.py"), "build", str(ch)],
            cwd=REPO,
        )
    return pdf


def caption_page(pdf: Path, number: str) -> int | None:
    try:
        import fitz  # type: ignore
    except Exception:
        return None
    pattern = re.compile(rf"Figure\s*{re.escape(number)}\b")
    doc = fitz.open(pdf)
    for i, page in enumerate(doc):
        if pattern.search(page.get_text()):
            return i + 1
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("number", help="figure number, e.g. 51.1")
    parser.add_argument("--no-build", action="store_true", help="do not build a missing preview")
    args = parser.parse_args()

    chapter = find_chapter(args.number)
    if chapter is None:
        print(f"figure {args.number}: not found in chapters/")
        source = REPO / "figures_src" / f"fig_{args.number}.tex"
        if source.exists():
            print(f"figure source exists: {source} (not referenced by a chapter?)")
        return 1

    ch = chapter_number(chapter)
    print(f"figure: {args.number}")
    print(f"chapter: {ch} ({chapter.relative_to(REPO).as_posix()})")

    pdf = preview_pdf(ch)
    if not pdf.exists() and not args.no_build:
        ensure_pdf(ch)
    if not pdf.exists():
        print(f"preview PDF missing: {pdf}")
        print(f"run: python preview/preview.py build {ch}")
        return 0

    page = caption_page(pdf, args.number)
    if page is None:
        print(f"caption 'Figure {args.number}' not found in preview PDF")
        print(f"preview: {pdf.relative_to(REPO).as_posix()}")
        return 0

    start = start_page(ch)
    print(f"preview page: {page}")
    if start is not None:
        print(f"book page: {start + page - 1}")
    print(f"preview: {pdf.relative_to(REPO).as_posix()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
