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


def parse_toc() -> tuple[dict[int, dict], int | None]:
    chapters: dict[int, dict] = {}
    pattern = re.compile(
        r"\\contentsline \{chapter\}\{\\numberline \{(\d+)\}(.*?)\}\{(\d+)\}\{chapter\.(\d+)\}"
    )
    for line in read(TOC).splitlines():
        m = pattern.search(line)
        if not m:
            continue
        number = int(m.group(1))
        chapters[number] = {
            "title": m.group(2).strip(),
            "page": int(m.group(3)),
        }
    bib = re.search(r"\\contentsline \{chapter\}\{Bibliography\}\{(\d+)\}", read(TOC))
    return chapters, int(bib.group(1)) if bib else None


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
    toc, bibliography_page = parse_toc()
    files = parse_chapter_files()
    if len(files) != 14:
        raise SystemExit(f"expected 14 chapter inputs, found {len(files)}")

    context = read(CONTEXT)
    OUT.mkdir(parents=True, exist_ok=True)

    rows = []
    for i, chapter_file in enumerate(files, start=1):
        if i not in toc:
            raise SystemExit(f"chapter {i} missing from TOC")
        page = toc[i]["page"]
        next_page = toc[i + 1]["page"] if i + 1 in toc else bibliography_page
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
            "\\large\n"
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
