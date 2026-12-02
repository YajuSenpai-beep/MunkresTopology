#!/usr/bin/env python3
"""Headless page-parity checks for generated chapter previews.

Compiles preview-chNN.tex into preview/out/chNN/ and compares the page count
with preview/baseline.json (or the TOC-derived range when no baseline exists).
Never launches a viewer.

Usage:
  python preview/verify_previews.py --all
  python preview/verify_previews.py 9 12
  python preview/verify_previews.py --all --diff9        # needs PyMuPDF
  python preview/verify_previews.py --all --update-baseline
  python preview/verify_previews.py --all --no-regenerate
"""
from __future__ import annotations

import argparse
import datetime as dt
import difflib
import json
import re
import subprocess
import sys
import time
from pathlib import Path

PREVIEW_DIR = Path(__file__).resolve().parent
REPO = PREVIEW_DIR.parent
GENERATED = PREVIEW_DIR / "generated"
OUT = PREVIEW_DIR / "out"
BASELINE = PREVIEW_DIR / "baseline.json"


def load_baseline() -> dict:
    if not BASELINE.exists():
        return {}
    return json.loads(BASELINE.read_text(encoding="utf-8"))


def toc_expected_pages(ch: int) -> int | None:
    src = GENERATED / f"preview-ch{ch:02d}.tex"
    if not src.exists():
        return None
    m = re.search(r"TOC 区间 (\d+) 页", src.read_text(encoding="utf-8"))
    return int(m.group(1)) if m else None


def compile_chapter(ch: int) -> tuple[int | None, float, int, str]:
    n = f"{ch:02d}"
    src = GENERATED / f"preview-ch{n}.tex"
    outdir = OUT / f"ch{n}"
    outdir.mkdir(parents=True, exist_ok=True)
    cmd = [
        "xelatex",
        "-interaction=nonstopmode",
        "-shell-escape",
        f"-output-directory={outdir}",
        str(src),
    ]
    started = time.monotonic()
    proc = subprocess.run(
        cmd,
        cwd=REPO,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=300,
    )
    elapsed = time.monotonic() - started
    combined = (proc.stdout or "") + (proc.stderr or "")
    m = re.search(r"\((\d+) pages", combined)
    pages = int(m.group(1)) if m else None
    return pages, elapsed, proc.returncode, combined


def chapter_9_text_stats() -> dict | None:
    try:
        import fitz  # type: ignore
    except Exception:
        print("text diff: skipped (PyMuPDF not installed)")
        return None

    book_path = REPO / "Topology_by_Munkres.pdf"
    preview_path = OUT / "ch09" / "preview-ch09.pdf"
    if not book_path.exists() or not preview_path.exists():
        print("text diff: skipped (PDF missing)")
        return None

    book = fitz.open(book_path)
    start = None
    for i, page in enumerate(book):
        if i > 20 and page.get_text()[:30].startswith("Chapter 9"):
            start = i
            break
    if start is None:
        print("text diff: chapter 9 not found in book PDF")
        return None

    preview = fitz.open(preview_path)
    norm = lambda s: re.sub(r"\s+", "", s)
    ratios = []
    for i in range(min(preview.page_count, len(book) - start)):
        a = norm(book[start + i].get_text())
        b = norm(preview[i].get_text())
        ratios.append(difflib.SequenceMatcher(None, a[:800], b[:800]).ratio())
    low = sum(1 for r in ratios if r < 0.95)
    stats = {
        "pages": len(ratios),
        "min_ratio": round(min(ratios), 3),
        "mean_ratio": round(sum(ratios) / len(ratios), 3),
        "pages_below_0.95": low,
    }
    print(
        f"text diff: {stats['pages']} pages, "
        f"min={stats['min_ratio']:.3f} mean={stats['mean_ratio']:.3f}, "
        f"pages<0.95={low}"
    )
    return stats


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("chapters", nargs="*", type=int)
    parser.add_argument("--all", action="store_true", help="check chapters 1-14")
    parser.add_argument("--diff9", action="store_true", help="compare chapter 9 text with the book PDF")
    parser.add_argument("--update-baseline", action="store_true", help="write preview/baseline.json")
    parser.add_argument("--no-regenerate", action="store_true", help="use existing generated files")
    parser.add_argument("--no-baseline", action="store_true", help="compare to the generated TOC, not baseline.json")
    args = parser.parse_args()

    if not args.no_regenerate:
        rc = subprocess.run(
            [sys.executable, str(PREVIEW_DIR / "generate_previews.py")],
            cwd=REPO,
        ).returncode
        if rc != 0:
            return 2

    if args.all:
        chapters = list(range(1, 15))
    elif args.chapters:
        chapters = args.chapters
    else:
        chapters = [9]

    if not GENERATED.exists() or not any(GENERATED.glob("preview-ch*.tex")):
        print("generated previews missing; run: python preview/generate_previews.py")
        return 2

    baseline = load_baseline()
    baseline_chapters = {} if args.no_baseline else baseline.get("chapters", {})

    print(f"{'ch':>3} {'toc':>5} {'base':>5} {'actual':>6} {'time':>6}  result")
    failed = False
    actual_pages: dict[str, int] = {}
    for ch in chapters:
        pages, elapsed, code, output = compile_chapter(ch)
        toc_expected = toc_expected_pages(ch)
        base_expected = baseline_chapters.get(str(ch))
        if pages is not None and code == 0:
            actual_pages[str(ch)] = pages

        if code != 0 or pages is None:
            result = "ERROR"
            failed = True
        elif base_expected is not None and pages != base_expected:
            result = "MISMATCH (baseline)"
            failed = True
        elif base_expected is None and ch == 8 and pages == 28 and toc_expected == 29:
            result = "OK (Part II divider)"
        elif base_expected is None and toc_expected is not None and pages != toc_expected:
            result = "MISMATCH (toc)"
            failed = True
        else:
            result = "OK"

        print(
            f"{ch:>3} {str(toc_expected or '?'):>5} {str(base_expected or '?'):>5} "
            f"{str(pages or '?'):>6} {elapsed:>5.1f}s  {result}"
        )
        if result == "ERROR":
            print("\n".join(output.splitlines()[-12:]))

    text_stats = None
    if args.diff9 and 9 in chapters:
        text_stats = chapter_9_text_stats()
        if text_stats and text_stats["pages_below_0.95"] > 0:
            failed = True

    if args.update_baseline:
        baseline["chapters"] = {
            **baseline_chapters,
            **actual_pages,
        }
        if text_stats is not None:
            baseline["ch9_text"] = text_stats
        baseline["updated"] = dt.date.today().isoformat()
        BASELINE.write_text(
            json.dumps(baseline, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        print(f"baseline written: {BASELINE}")

    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
