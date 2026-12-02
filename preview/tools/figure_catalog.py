#!/usr/bin/env python3
"""Build figure_catalog.json: figure number -> chapter/source/pdf/status."""
from __future__ import annotations

import argparse
import datetime
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
PREVIEW_DIR = Path(__file__).resolve().parents[1]
CHAPTERS = REPO / "chapters"
FIGURES = REPO / "figures_src"
IMAGES = REPO / "images"
OUT = PREVIEW_DIR / "figure_catalog.json"

MREF = re.compile(r"\\munkresfig(?:\[[^\]]*\])?\{([^}]+)\}(?:\[([^\]]*)\])?")
IREF = re.compile(r"\\includegraphics(?:\[[^\]]*\])?\{images/([^}]+)\}")


def clean_image_name(name: str) -> str:
    for ext in (".pdf", ".png", ".jpg", ".jpeg"):
        if name.lower().endswith(ext):
            return name[: -len(ext)]
    return name


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="write figure_catalog.json")
    args = parser.parse_args()

    figures: dict[str, dict] = {}
    for path in sorted(CHAPTERS.glob("Chapter_*.tex")):
        text = path.read_text(encoding="utf-8")
        m = re.match(r"Chapter_(\d+)_", path.name)
        chapter = int(m.group(1)) if m else 0
        for ref in MREF.finditer(text):
            num, caption = ref.group(1), ref.group(2)
            figures.setdefault(num, {"chapter": chapter, "chapter_file": path.relative_to(REPO).as_posix(), "caption": caption})
        for ref in IREF.finditer(text):
            num = clean_image_name(ref.group(1))
            figures.setdefault(num, {"chapter": chapter, "chapter_file": path.relative_to(REPO).as_posix(), "caption": None})

    referenced = set(figures)
    image_pdfs = {p.stem for p in IMAGES.glob("*.pdf")} - {"isbn_barcode"}
    source_files = {p.stem[4:]: p for p in FIGURES.glob("fig_*.tex")}

    for num, item in figures.items():
        source = source_files.get(num)
        pdf = IMAGES / f"{num}.pdf"
        png = IMAGES / f"{num}.png"
        item["source"] = source.relative_to(REPO).as_posix() if source else None
        item["pdf"] = pdf.relative_to(REPO).as_posix() if pdf.exists() else None
        item["png"] = png.relative_to(REPO).as_posix() if png.exists() else None
        item["stale"] = bool(source and pdf.exists() and source.stat().st_mtime > pdf.stat().st_mtime + 2)

    catalog = {
        "generated": datetime.date.today().isoformat(),
        "figures": dict(sorted(figures.items(), key=lambda kv: [int(x) if x.isdigit() else x for x in re.split(r"[.]", kv[0])])),
        "orphan_sources": sorted(set(source_files) - referenced),
        "orphan_images": sorted(image_pdfs - referenced),
    }

    text = json.dumps(catalog, ensure_ascii=False, indent=2) + "\n"
    if args.write:
        OUT.write_text(text, encoding="utf-8")
        print(f"wrote {OUT.relative_to(REPO).as_posix()}")
    else:
        sys.stdout.write(text)

    print(
        f"figures={len(figures)} stale={sum(1 for x in figures.values() if x['stale'])} "
        f"orphan_sources={len(catalog['orphan_sources'])} orphan_images={len(catalog['orphan_images'])}",
        file=sys.stderr,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
