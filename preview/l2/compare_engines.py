#!/usr/bin/env python3
"""L2.3: compile all 14 previews with LuaLaTeX and compare with the baseline.

Writes only to preview/l2/out/lua/. Prints page counts, timings, and a
chapter-9 text comparison against the tracked book PDF.
"""
from __future__ import annotations

import difflib
import json
import re
import subprocess
import time
from pathlib import Path

L2_DIR = Path(__file__).resolve().parent
PREVIEW_DIR = L2_DIR.parent
REPO = PREVIEW_DIR.parent
GENERATED = PREVIEW_DIR / "generated"
OUT = L2_DIR / "out" / "lua"
BASELINE = PREVIEW_DIR / "baseline.json"


def compile_lua(ch: int) -> tuple[int | None, float, int, str]:
    n = f"{ch:02d}"
    src = GENERATED / f"preview-ch{n}.tex"
    outdir = OUT / f"ch{n}"
    outdir.mkdir(parents=True, exist_ok=True)
    cmd = [
        "lualatex",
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


def chapter_9_text() -> tuple[float, float, int] | None:
    try:
        import fitz  # type: ignore
    except Exception:
        print("text diff: skipped (PyMuPDF not installed)")
        return None
    book = fitz.open(REPO / "Topology_by_Munkres.pdf")
    start = None
    for i, page in enumerate(book):
        if i > 20 and page.get_text()[:30].startswith("Chapter 9"):
            start = i
            break
    lua_pdf = OUT / "ch09" / "preview-ch09.pdf"
    if start is None or not lua_pdf.exists():
        print("text diff: skipped (chapter 9 or Lua PDF missing)")
        return None
    preview = fitz.open(lua_pdf)
    norm = lambda s: re.sub(r"\s+", "", s)
    ratios = []
    for i in range(min(preview.page_count, len(book) - start)):
        a = norm(book[start + i].get_text())
        b = norm(preview[i].get_text())
        ratios.append(difflib.SequenceMatcher(None, a[:800], b[:800]).ratio())
    low = sum(1 for r in ratios if r < 0.95)
    return min(ratios), sum(ratios) / len(ratios), low


def main() -> int:
    if not GENERATED.exists():
        print("generated previews missing; run: python preview/preview.py generate")
        return 2
    baseline = json.loads(BASELINE.read_text(encoding="utf-8"))["chapters"]

    print(f"{'ch':>3} {'xe':>4} {'lua':>4} {'time':>6}  result")
    failed = False
    for ch in range(1, 15):
        pages, elapsed, code, output = compile_lua(ch)
        expected = baseline.get(str(ch))
        if code != 0 or pages is None:
            result = "ERROR"
            failed = True
        elif pages != expected:
            result = "MISMATCH"
            failed = True
        else:
            result = "OK"
        print(f"{ch:>3} {str(expected):>4} {str(pages or '?'):>4} {elapsed:>5.1f}s  {result}")
        if result == "ERROR":
            print("\n".join(output.splitlines()[-12:]))

    stats = chapter_9_text()
    if stats:
        mn, mean, low = stats
        print(f"ch9 text: min={mn:.3f} mean={mean:.3f} pages<0.95={low}")
        if low:
            failed = True
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
