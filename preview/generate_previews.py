#!/usr/bin/env python3
"""Generate per-chapter preview masters for the Munkres book.

Read-only inputs (repository root):
  Topology_by_Munkres.toc
  Topology_by_Munkres.tex
  chapters/Chapter_*.tex

Writes (gitignored):
  preview/generated/preview-chNN.tex
  preview/generated/preview-chNN-full.tex

Each generated file is self-contained: the shared preamble is inlined, and the
main file contains \\documentclass and \\begin{document} (rtex requires this).
"""
from __future__ import annotations

import re
from pathlib import Path

PREVIEW_DIR = Path(__file__).resolve().parent
REPO = PREVIEW_DIR.parent
TOC = REPO / "Topology_by_Munkres.toc"
MAIN = REPO / "Topology_by_Munkres.tex"
CONTEXT = PREVIEW_DIR / "preview-context.tex"
OUT = PREVIEW_DIR / "generated"


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def parse_toc() -> tuple[dict[int, dict], list[int], int | None]:
    chapters: dict[int, dict] = {}
    pattern = re.compile(
        r"\\contentsline \{chapter\}\{\\numberline \{(\d+)\}(.*?)\}\{(\d+)\}\{chapter\.(\d+)\}"
    )
    part_pattern = re.compile(r"\\contentsline \{part\}\{.*?\}\{(\d+)\}\{")
    part_pages: list[int] = []
    for line in read(TOC).splitlines():
        m = pattern.search(line)
        if m:
            number = int(m.group(1))
            chapters[number] = {
                "title": m.group(2).strip(),
                "page": int(m.group(3)),
            }
            continue
        pm = part_pattern.search(line)
        if pm:
            part_pages.append(int(pm.group(1)))
    bib = re.search(r"\\contentsline \{chapter\}\{Bibliography\}\{(\d+)\}", read(TOC))
    return chapters, part_pages, int(bib.group(1)) if bib else None


def main_preamble() -> str:
    """Return everything before \\begin{document} in the main book source."""
    src = read(MAIN)
    head, sep, _ = src.partition("\\begin{document}")
    if not sep:
        raise SystemExit("Topology_by_Munkres.tex has no \\begin{document}")
    return head.rstrip() + "\n"


def parse_chapter_files() -> list[Path]:
    files = re.findall(r"\\input\{(chapters/Chapter_[^}]+)\}", read(MAIN))
    return [REPO / f for f in files]


def first_section(path: Path) -> int:
    m = re.search(r"\\booksection\*?\{(\d+)\}", read(path))
    return int(m.group(1)) if m else 0


def clean_title(title: str) -> str:
    return re.sub(r"[\\{}]", "", title)


def main() -> None:
    if not TOC.exists():
        raise SystemExit(
            "Topology_by_Munkres.toc is missing (it is gitignored). "
            "Run xelatex once, or use preview/ci.sh in CI."
        )
    toc, part_pages, bibliography_page = parse_toc()
    files = parse_chapter_files()
    if len(files) != 14:
        raise SystemExit(f"expected 14 chapter inputs, found {len(files)}")

    context = main_preamble() + "\n% ==== preview-specific suffix (preview/preview-context.tex) ====\n" + read(CONTEXT)
    OUT.mkdir(parents=True, exist_ok=True)

    rows = []
    for i, chapter_file in enumerate(files, start=1):
        if i not in toc:
            raise SystemExit(f"chapter {i} missing from TOC")
        page = toc[i]["page"]
        # Chapter previews start at the chapter head and omit \part divider pages.
        # The next boundary is the earliest following chapter, \part, or bibliography.
        boundaries = [toc[i + 1]["page"]] if i + 1 in toc else []
        if bibliography_page is not None:
            boundaries.append(bibliography_page)
        boundaries.extend(p for p in part_pages if p > page)
        next_page = min(boundaries) if boundaries else None
        expected = next_page - page if next_page else None
        section = first_section(chapter_file)
        title = clean_title(toc[i]["title"])

        common = (
            f"% 自动生成，请勿手改；重新运行 preview/generate_previews.py 覆盖。\n"
            f"% 第 {i} 章：{title}\n"
            f"% 书内起始页 {page}，TOC 区间 {expected if expected else '?'} 页，"
            f"首节 §{section if section else '?'}\n"
            f"\\def\\PREVIEWCHAPTER{{{i}}}\n"
            f"\\def\\PREVIEWPAGE{{{page}}}\n"
            f"\\def\\PREVIEWSECTION{{{section}}}\n"
        )
        chapter_input = f"\\input{{chapters/{chapter_file.name}}}\n"
        body = (
            "\\begin{document}\n"
            "\\mainmatter\n"
            "\\setcounter{chapter}{\\numexpr\\PREVIEWCHAPTER-1\\relax}\n"
            "\\ifnum\\PREVIEWSECTION>0\n"
            "  \\setcounter{section}{\\numexpr\\PREVIEWSECTION-1\\relax}\n"
            "\\fi\n"
            "\\setcounter{page}{\\PREVIEWPAGE}\n"
            # Match the full book's frontmatter state: copyright.tex executes
            # \small ungrouped (leaving \@listi and the 11pt/3pt/6pt display
            # skips), and preface.tex then executes \large, which changes only
            # the font size/leading and leaves those skips and list defaults
            # intact.  Without \small here, displays in the previews use the
            # 12pt \normalsize skips and page breaks drift from the book.
            "\\small\n"
            "\\large\n"
            # TopologyBook.sty redefines \normalsize to set the short-display
            # skips (13.5pt/11.5pt) globally; the full book has already run
            # \normalsize before chapter 1.  Call it inside a group so only
            # those global short-display skips take effect, keeping the
            # \small/\large size, long display skips, and list defaults.
            "{\\normalsize}\n"
            "\\setlength{\\parskip}{0.3\\baselineskip}\n"
            "\\setlength{\\parindent}{1.62em}\n"
        )

        fast = OUT / f"preview-ch{i:02d}.tex"
        fast.write_text(
            common + context + body + chapter_input + "\\end{document}\n",
            encoding="utf-8",
        )

        full = OUT / f"preview-ch{i:02d}-full.tex"
        full.write_text(
            common
            + "\\def\\PREVIEWFULL{}\n"
            + context
            + body
            + chapter_input
            + "\\printbibliography\n"
            + "\\end{document}\n",
            encoding="utf-8",
        )

        refs = OUT / f"preview-ch{i:02d}-refs.tex"
        refs.write_text(
            common
            + "\\def\\PREVIEWXREF{}\n"
            + context
            + body
            + chapter_input
            + "\\end{document}\n",
            encoding="utf-8",
        )

        rows.append((i, page, expected, section, chapter_file.name))

    print(f"{'ch':>3} {'start':>6} {'pages':>6} {'sec':>4}  file")
    for i, page, expected, section, name in rows:
        print(f"{i:>3} {page:>6} {str(expected or '?'):>6} {section:>4}  {name}")


if __name__ == "__main__":
    main()
