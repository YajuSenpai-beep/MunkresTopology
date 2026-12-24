#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""FB-07 page-top continuation headers: deterministic multi-pass post-processor.

Print convention (2000 master p.520/521/522/533/536, pixel-verified in FB-07):
when an L2 subitem run continues at the top of an index page, repeat the L1
parent followed by italic ``(cont.)``:
    Baire space (cont.)
    Completeness: (cont.)        <- colon-parent format A (default; keep colon)

This script reads a BUILT PDF + the .ind that produced it, finds index pages
whose first body line (left column top) is the START of an indented L2 entry,
maps that line back to its logical \\subitem in .ind, and inserts a display-only
header line BEFORE that subitem:

    \\fbcont{<Parent> (\\textit{cont.})}

The header is NOT an \\item/\\subitem, so existing index completeness/quality
parsers (which key on \\item / \\subitem) ignore it and keep associating the
following subitems with the correct parent.  A local \\fbcont macro is defined
just after \\begin{theindex}; no .sty / source edit is needed.

Because page breaks depend on typesetting, one run is not guaranteed to be a
fixed point: inserting a header adds one line and can shift a break.  Run the
build -> postprocess -> rebuild loop until a pass reports 0 new sites (the
script is idempotent for already-inserted headers and reports them as existing).

Usage:
    python apply_fb07_continuations.py --ind Topology_by_Munkres.ind \
        --pdf Topology_by_Munkres.pdf [--out OUT.ind] [--format A|B|C]
        [--apply] [--json-report R.json] [--sites-tsv sites.tsv]

Without --apply this is a read-only analysis (prints sites).
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path

from indlib import parse_ind

HERE = Path(__file__).resolve().parent
FBCONT_DEF = r"\providecommand{\fbcont}[1]{\par\hangindent=0pt\noindent{\raggedright #1\par}\nopagebreak}"
FBCONT_RE = re.compile(r"\\fbcont\{(.*)\}\s*$")

GREEK_CMDS = {
    "alpha": "α", "beta": "β", "gamma": "γ", "delta": "δ", "epsilon": "ε",
    "varepsilon": "ε", "zeta": "ζ", "eta": "η", "theta": "θ", "iota": "ι",
    "kappa": "κ", "lambda": "λ", "mu": "μ", "nu": "ν", "xi": "ξ", "pi": "π",
    "rho": "ρ", "sigma": "σ", "tau": "τ", "upsilon": "υ", "phi": "φ",
    "varphi": "φ", "chi": "χ", "psi": "ψ", "omega": "ω", "Omega": "Ω",
    "ell": "ℓ", "infty": "∞",
}
GREEK_CHARS = set("αβγδεζηθικλμνξοπρστυφχψωΩℓ")


def norm_generic(s: str) -> str:
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    out = []
    for c in s.lower():
        if c.isalnum() or c in GREEK_CHARS:
            out.append(c)
    return "".join(out)


def norm_tex(s: str) -> str:
    """Normalize a TeX display string to the same compact form as PDF text."""
    s = s.replace("\\,", " ").replace("~", " ")
    s = s.replace('\\"o', "ö").replace('\\"u', "ü").replace('\\"a', "ä")
    s = s.replace("\\'e", "é")
    s = re.sub(r"\\v\s*\{?([A-Za-z])\}?", r"\1", s)
    # unwrap formatting / accent commands (repeat for nested cases)
    for _ in range(4):
        ns = s
        ns = re.sub(r"\\text(?:it|bf|sl|rm|sf|tt|normal)\{([^{}]*)\}", r"\1", ns)
        ns = re.sub(r"\\mathbb\{([A-Za-z])\}", r"\1", ns)
        ns = re.sub(r"\\mathcal\{([A-Za-z])\}", r"\1", ns)
        ns = re.sub(r"\\(?:bar|hat|tilde|overline)\{([^{}]*)\}", r"\1", ns)
        ns = re.sub(r"\\operatorname\{([^{}]*)\}", r"\1", ns)
        if ns == s:
            break
        s = ns
    # greek / symbol commands
    s = re.sub(r"\\([A-Za-z]+)",
               lambda m: GREEK_CMDS.get(m.group(1), " " if m.group(1) not in ("see", "seealso") else m.group(1)),
               s)
    # drop hyperpage/hyperxindexformat wrapper syntax; targets/digits remain
    s = s.replace("$", "").replace("{", "").replace("}", "").replace("^", "").replace("_", "")
    return norm_generic(s)


def entry_key(e) -> str:
    """Compact normalized key mirroring what the PDF renders for this entry."""
    disp = norm_tex(e["display"])
    tail = e["tail"]
    pages = []
    for arg in re.findall(r"\\hyperpage\{([^}]*)\}", tail):
        pages.append(re.sub(r"\D", "", arg))
    see_txt = []
    i = 0
    while i < len(tail):
        m = re.search(r"\\(see|seealso)\{", tail[i:])
        if not m:
            break
        kind = m.group(1)
        start = i + m.end()
        depth = 1
        p = start
        while p < len(tail) and depth:
            if tail[p] == "\\":
                p += 2
                continue
            if tail[p] == "{":
                depth += 1
            elif tail[p] == "}":
                depth -= 1
            p += 1
        target = tail[start:p - 1]
        see_txt.append(kind + norm_tex(target))
        i = p
    return disp + "".join(pages) + "".join(see_txt)


def extract_pages(pdf_path: str):
    """Return list of index page dicts with merged visual lines per column."""
    import fitz  # PyMuPDF

    doc = fitz.open(pdf_path)
    n = doc.page_count

    def raw_lines(pg):
        dd = pg.get_text("dict")
        rows = []
        for b in dd["blocks"]:
            if b["type"] != 0:
                continue
            for l in b["lines"]:
                spans = [s for s in l["spans"] if s["text"].strip()]
                if not spans:
                    continue
                txt = "".join(s["text"] for s in l["spans"]).strip()
                x0 = min(s["bbox"][0] for s in l["spans"])
                x1 = max(s["bbox"][2] for s in l["spans"])
                y = round(l["bbox"][1], 1)
                fonts = [s["font"] for s in l["spans"]]
                rows.append(dict(x0=x0, x1=x1, y=y, text=txt, fonts=fonts))
        return rows

    # find first index page: earliest page in the last 80 whose first visual line is "Index".
    # Real book: page 593 has the chapter heading "Index" (later pages carry the running header);
    # index-only probe PDF: page 1 starts with "Index" and later pages have no running header.
    index_start = None
    for i in range(max(0, n - 80), n):
        rows = sorted(raw_lines(doc[i]), key=lambda r: (r["y"], r["x0"]))
        if rows and rows[0]["text"].strip() == "Index":
            index_start = i
            break
    if index_start is None:
        raise SystemExit("could not locate index pages (no trailing page starting with 'Index')")
    # if the first Index page is the last page or followed by non-index pages? assume all remaining pages are index

    def merge_column(rows):
        rows = sorted(rows, key=lambda r: (r["y"], r["x0"]))
        merged = []
        for r in rows:
            if merged and abs(r["y"] - merged[-1]["y"]) <= 2.0:
                m = merged[-1]
                m["text"] = (m["text"] + " " + r["text"]).strip()
                m["x0"] = min(m["x0"], r["x0"])
                m["x1"] = max(m["x1"], r["x1"])
                m["fonts"] = m["fonts"] + r["fonts"]
            else:
                merged.append(dict(r))
        return merged

    pages = []
    for i in range(index_start, n):
        pg = doc[i]
        mid = pg.rect.width / 2.0
        rows = raw_lines(pg)
        left = merge_column([r for r in rows if r["x0"] < mid])
        right = merge_column([r for r in rows if r["x0"] >= mid])
        pages.append(dict(pdf_page=i + 1, label=pg.get_label() or "", left=left, right=right))
    doc.close()
    return pages, index_start + 1


def is_skip_line(r, label: str) -> bool:
    t = r["text"].strip()
    if not t or t == label or t.isdigit():
        return True
    # running header / folio band (y ~ 36pt) and "Index" title
    if r["y"] < 60 and (t == "Index" or re.fullmatch(r"Index\s*\d*", t) or t.isdigit()):
        return True
    if t == "Index" or re.fullmatch(r"Index\s*\d+", t):
        return True
    # letter-group heading: bold single/two-letter uppercase
    if any("Bold" in f for f in r["fonts"]) and len(t) <= 2 and t.isupper():
        return True
    return False


def align_visual_lines(pages, entries):
    """Assign each non-skip visual line (reading order) to a logical entry index.

    Returns (ordered_lines, unmatched).
    ordered_lines items: dict(page, side, y, x0, text, is_first_left, entry_idx)
    """
    keys = [entry_key(e) for e in entries]
    ordered = []
    for p in pages:
        for side, rows in (("L", p["left"]), ("R", p["right"])):
            body = [r for r in rows if not is_skip_line(r, p["label"])]
            for j, r in enumerate(body):
                ordered.append(dict(pdf_page=p["pdf_page"], label=p["label"], side=side,
                                    y=r["y"], x0=r["x0"], text=r["text"], fonts=r["fonts"],
                                    is_first_left=(side == "L" and j == 0), entry_idx=None))

    cursor = 0
    last_idx = None
    consumed = 0
    unmatched = []
    for line in ordered:
        t = norm_generic(line["text"])
        if not t:
            continue
        # wrapped continuation of previous entry
        if last_idx is not None and consumed < len(keys[last_idx]):
            if keys[last_idx].startswith(keys[last_idx][:consumed] + t):
                consumed += len(t)
                line["entry_idx"] = last_idx
                continue
        # search forward from cursor
        found = None
        limit = min(len(entries), cursor + 150)
        for i in range(cursor, limit):
            k = keys[i]
            if not k:
                continue
            if k == t:
                found = (i, len(t))
                break
            if k.startswith(t) and len(t) >= 4:
                found = (i, len(t))
                break
            if t.startswith(k) and len(k) >= 4:
                found = (i, len(k))
                break
        if found is None:
            # full-range retry (tolerant of a skipped/unmatched line earlier)
            for i in range(len(entries)):
                k = keys[i]
                if not k:
                    continue
                if k == t:
                    found = (i, len(t))
                    break
                if k.startswith(t) and len(t) >= 4:
                    found = (i, len(t))
                    break
        if found is not None:
            idx, c = found
            line["entry_idx"] = idx
            last_idx = idx
            consumed = c
            cursor = idx
        else:
            unmatched.append(line)
            last_idx = None
            consumed = 0
    return ordered, unmatched


def parse_existing_fbcont(lines):
    """Return dict: subitem_start_line -> header argument (1-based line numbers)."""
    out = {}
    for i, raw in enumerate(lines, 1):
        s = raw.strip()
        m = FBCONT_RE.match(s)
        if not m:
            continue
        # next non-empty line should be the subitem
        j = i + 1
        while j <= len(lines) and not lines[j - 1].strip():
            j += 1
        if j <= len(lines) and lines[j - 1].strip().startswith("\\subitem "):
            out[j] = m.group(1)
    return out


def build_header(parent_display: str, fmt: str):
    p = parent_display.strip()
    if p.endswith(":"):
        if fmt == "C":
            return None
        if fmt == "B":
            p = p.rstrip(":").rstrip()
    return p + r" (\textit{cont.})"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ind", required=True)
    ap.add_argument("--pdf", required=True)
    ap.add_argument("--out", default=None)
    ap.add_argument("--format", choices=["A", "B", "C"], default="A",
                    help="A: keep colon + (cont.) [default]; B: strip colon; C: skip colon parents")
    ap.add_argument("--apply", action="store_true", help="write modified .ind (otherwise dry-run)")
    ap.add_argument("--json-report", default=None)
    ap.add_argument("--sites-tsv", default=None)
    args = ap.parse_args(argv)

    ind_path = Path(args.ind)
    text = ind_path.read_text(encoding="utf-8")
    lines = text.splitlines()
    _, entries, _ = parse_ind(text)

    pages, index_start = extract_pages(args.pdf)
    ordered, unmatched = align_visual_lines(pages, entries)

    # column base x (L1 left/right) from all body lines
    left_x = [l["x0"] for l in ordered if l["side"] == "L"]
    right_x = [l["x0"] for l in ordered if l["side"] == "R"]
    base_left = min(left_x) if left_x else 43.9
    base_right = min(right_x) if right_x else 302.6
    indent_thr = base_left + 8.0

    existing = parse_existing_fbcont(lines)

    # previous visual line (reading order) for "is new entry start" check
    sites = []
    already = []
    skipped_colon = []
    prev_idx = None
    prev_line = None
    for line in ordered:
        eidx = line["entry_idx"]
        if line["is_first_left"]:
            indented = line["x0"] >= indent_thr
            if indented and eidx is not None and eidx != prev_idx:
                e = entries[eidx]
                if e["level"] == 2 and e["parent_index"] is not None:
                    parent = entries[e["parent_index"]]["display"]
                    hdr = build_header(parent, args.format)
                    if hdr is None:
                        skipped_colon.append(dict(pdf_page=line["pdf_page"], label=line["label"],
                                                  entry_line=e["start"], parent=parent,
                                                  subitem=e["display"], pdf_top_line=line["text"]))
                    else:
                        rec = dict(pdf_page=line["pdf_page"], label=line["label"],
                                   entry_line=e["start"], entry_start_line=e["start"],
                                   parent=parent, parent_colon=parent.strip().endswith(":"),
                                   subitem=e["display"], pdf_top_line=line["text"],
                                   header_arg=hdr, header_line=r"\fbcont{" + hdr + "}")
                        if e["start"] in existing:
                            rec["existing_header"] = existing[e["start"]]
                            if existing[e["start"]] == hdr:
                                already.append(rec)
                            else:
                                rec["existing_mismatch"] = True
                                sites.append(rec)
                        else:
                            sites.append(rec)
        prev_idx = eidx
        prev_line = line

    # Determine new inserts (skip format C skipped_colon)
    new_sites = [s for s in sites if not s.get("existing_header")]
    # also report mismatched existing? treat as error-ish
    mismatches = [s for s in sites if s.get("existing_mismatch")]

    # Build new .ind
    new_lines = list(lines)
    if new_sites:
        # Insert headers first, in reverse line order (original line numbers stay valid),
        # then add the local macro definition near the top.
        for s in sorted(new_sites, key=lambda x: x["entry_start_line"], reverse=True):
            idx = s["entry_start_line"] - 1
            new_lines.insert(idx, "  " + s["header_line"])
        has_def = any("\\fbcont" in l and ("providecommand" in l or "newcommand" in l) for l in new_lines)
        if not has_def:
            for i, l in enumerate(new_lines):
                if l.strip().startswith("\\begin{theindex}"):
                    new_lines.insert(i + 1, FBCONT_DEF)
                    break

    new_text = "\n".join(new_lines) + ("\n" if text.endswith("\n") else "")

    # Verify structure with our parser (fbcont lines are skipped by indlib)
    nlines, nentries, nmeta = parse_ind(new_text)
    struct_ok = len(nentries) == len(entries) and all(
        (a["level"], a["prefix"], a["display"], a["tail"]) == (b["level"], b["prefix"], b["display"], b["tail"])
        for a, b in zip(entries, nentries))
    anchors_ok = (text.count("\\hyperpage") == new_text.count("\\hyperpage") and
                  text.count("\\hyperxindexformat") == new_text.count("\\hyperxindexformat"))

    res = dict(
        status="ok",
        index_start_pdf_page=index_start,
        index_page_count=len(pages),
        base_left_x=round(base_left, 2), base_right_x=round(base_right, 2),
        indent_threshold=round(indent_thr, 2),
        entries=len(entries),
        visual_lines=len(ordered),
        unmatched_visual_lines=len(unmatched),
        unmatched_sample=[dict(page=q["pdf_page"], text=q["text"]) for q in unmatched[:20]],
        sites_total=len(sites) + len(already),
        sites_new=len(new_sites),
        sites_already_present=len(already),
        sites_skipped_colon_format_C=len(skipped_colon),
        sites_mismatched_existing=len(mismatches),
        new_sites=new_sites,
        already_sites=already,
        skipped_colon=skipped_colon,
        structure_preserved=struct_ok,
        anchors_preserved=anchors_ok,
        format=args.format,
        applied=bool(args.apply and new_sites),
    )
    if not (struct_ok and anchors_ok) or mismatches:
        res["status"] = "failed"

    if args.sites_tsv:
        cols = ["pdf_page", "label", "entry_line", "parent", "parent_colon", "subitem",
                "pdf_top_line", "header_arg", "existing_header"]
        with Path(args.sites_tsv).open("w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=cols, delimiter="\t", lineterminator="\n", extrasaction="ignore")
            w.writeheader()
            for s in sorted(sites + already, key=lambda x: x["pdf_page"]):
                w.writerow(s)

    if args.apply and res["status"] == "ok":
        out_path = Path(args.out) if args.out else ind_path
        out_path.write_text(new_text, encoding="utf-8", newline="")
        res["out"] = str(out_path.resolve())
    if args.json_report:
        Path(args.json_report).write_text(json.dumps(res, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"index pdf pages {index_start}-{pages[-1]['pdf_page']} ({len(pages)} pages); base_left={base_left:.1f} thr={indent_thr:.1f}")
    print(f"visual lines={len(ordered)} unmatched={len(unmatched)} entries={len(entries)}")
    print(f"FB-07 sites: new={len(new_sites)} already_present={len(already)} skipped_colon={len(skipped_colon)} mismatched={len(mismatches)} (format {args.format})")
    for s in sorted(new_sites, key=lambda x: x["pdf_page"]):
        print(f"  pdf p{s['pdf_page']} folio {s['label']}: parent={s['parent']!r} -> {s['header_line']!r} | top={s['pdf_top_line']!r} | subitem={s['subitem']!r}")
    for s in sorted(already, key=lambda x: x["pdf_page"]):
        print(f"  [existing] pdf p{s['pdf_page']} folio {s['label']}: {s['header_line']!r} | top={s['pdf_top_line']!r}")
    for s in skipped_colon:
        print(f"  [format C skip] pdf p{s['pdf_page']} folio {s['label']}: parent={s['parent']!r} top={s['pdf_top_line']!r}")
    if unmatched:
        print("  unmatched sample:", [(q["pdf_page"], q["text"][:40]) for q in unmatched[:8]])
    print(f"structure_preserved={struct_ok} anchors_preserved={anchors_ok} applied={res['applied']}")
    return 0 if res["status"] == "ok" else 1


if __name__ == "__main__":
    raise SystemExit(main())
