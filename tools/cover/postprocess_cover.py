# -*- coding: utf-8 -*-
"""Round30 cover prepress post-process: TrimBox / BleedBox / ArtBox, metadata, Lang.

Cover.tex builds a single spread 45.55 x 30.3 cm = finished 44.95 x 29.7 cm
(21 + 2.95 + 21 cm, 2026-12-25 spine = 29.5 mm) + 3 mm bleed on every side.  xdvipdfmx writes MediaBox only
(TrimBox = BleedBox = MediaBox), so this script sets:
  * /TrimBox = /ArtBox = MediaBox inset by --bleed-mm on all sides  (= 44.95 x 29.7 cm)
  * /BleedBox = MediaBox
  * /CropBox left at MediaBox (page.rect unchanged: print audit still sees 45.55 x 30.30 cm)
  * DocInfo title/author/subject/keywords (matching the interior PDF) + catalog /Lang en-US

Usage:
    python postprocess_cover.py Cover.pdf            # in-place (atomic)
    python postprocess_cover.py in.pdf out.pdf

Idempotent: running twice yields the same boxes/metadata. Requires PyMuPDF (fitz).
"""
from __future__ import annotations

import argparse
import os
import sys
import tempfile
from pathlib import Path

import fitz

META = dict(
    title="Topology (Second Edition)",
    author="James R. Munkres",
    subject="Topology",
    keywords="Topology; general topology; algebraic topology; Second Edition",
)
LANG = "en-US"


def process(src: Path, dst: Path, bleed_mm: float = 3.0) -> dict:
    doc = fitz.open(src)
    if doc.page_count != 1:
        raise SystemExit(f"expected single-page cover, got {doc.page_count} pages")
    page = doc[0]
    W, H = page.rect.width, page.rect.height
    bleed = bleed_mm * 72.0 / 25.4
    trim = fitz.Rect(bleed, bleed, W - bleed, H - bleed)
    media = page.mediabox
    page.set_bleedbox(media)
    page.set_trimbox(trim)
    page.set_artbox(trim)          # optional: finished artwork area == trim
    md = doc.metadata or {}
    md.update(META)
    doc.set_metadata(md)
    doc.xref_set_key(doc.pdf_catalog(), "Lang", f"({LANG})")

    PT = 72.0 / 25.4
    info = dict(media_mm=(W / PT / 10, H / PT / 10),
                trim_mm=(trim.width / PT / 10, trim.height / PT / 10),
                bleed_mm=bleed_mm)

    dst = dst.resolve()
    if dst == src.resolve():
        fd, tmp = tempfile.mkstemp(suffix=".pdf", dir=str(dst.parent))
        os.close(fd)
        doc.save(tmp, garbage=4, deflate=True)
        doc.close()
        os.replace(tmp, dst)
    else:
        dst.parent.mkdir(parents=True, exist_ok=True)
        doc.save(dst, garbage=4, deflate=True)
        doc.close()
    return info


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("src", type=Path)
    ap.add_argument("dst", type=Path, nargs="?")
    ap.add_argument("--bleed-mm", type=float, default=3.0)
    args = ap.parse_args()
    dst = args.dst or args.src
    info = process(args.src, dst, args.bleed_mm)
    chk = fitz.open(dst)
    p = chk[0]
    print(f"[postprocess_cover] {dst}")
    print(f"  MediaBox {p.mediabox.width:.2f}x{p.mediabox.height:.2f}pt = {info['media_mm'][0]:.3f}x{info['media_mm'][1]:.3f}cm")
    print(f"  TrimBox  {p.trimbox.x0:.3f},{p.trimbox.y0:.3f} .. {p.trimbox.x1:.3f},{p.trimbox.y1:.3f}"
          f" = {info['trim_mm'][0]:.3f}x{info['trim_mm'][1]:.3f}cm")
    print(f"  BleedBox {p.bleedbox.width:.2f}x{p.bleedbox.height:.2f}pt (== MediaBox)")
    print(f"  metadata {chk.metadata.get('title')!r} / {chk.metadata.get('author')!r} / {chk.metadata.get('subject')!r}")
    print(f"  Lang     {chk.xref_get_key(chk.pdf_catalog(), 'Lang')}")
    chk.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
