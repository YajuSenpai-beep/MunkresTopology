#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""FB-07 fixed-point experiment on the final (sorted + display-keyed) index.

Uses the standalone index probe (sandbox/probe_index.tex) which reproduces the
final PDF's 20 index pages body layout exactly (verified: same 1496 body lines,
same x0/text/page order; only running headers/page labels differ).

State S = set of base-ind entry indices whose L2 \\subitem is preceded by a
display-only \\fbcont header.  F(S) = the set required by rendered page tops:
  * page-top left line is a \\fbcont header -> the following subitem entry
  * page-top left line is an indented L2 start (new entry) -> that entry
  * otherwise -> nothing
Headers that end up interior / right-column-top are not requested by F.

Records every iteration and detects convergence or cycles.  Also supports
starting from an explicit seed (union / both-conflict etc.).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
SANDBOX = HERE / "sandbox"
sys.path.insert(0, str(HERE))

import apply_fb07_continuations as fb  # noqa: E402
from indlib import parse_ind  # noqa: E402

BASE_IND = HERE / "in/Topology_by_Munkres.ind"
CONT_RE = re.compile(r"\(cont\.\)")


def build_text(base_text, entries, S, fmt="A"):
    lines = base_text.splitlines()
    for idx in sorted(S, reverse=True):
        e = entries[idx]
        parent = entries[e["parent_index"]]["display"]
        hdr = fb.build_header(parent, fmt)
        if hdr is None:
            # format C: skip colon parents (no header inserted)
            continue
        lines.insert(e["start"] - 1, "  " + r"\fbcont{" + hdr + "}")
    if S:
        for i, l in enumerate(lines):
            if l.strip().startswith("\\begin{theindex}"):
                lines.insert(i + 1, fb.FBCONT_DEF)
                break
    return "\n".join(lines) + "\n"


def compile_probe(tag="loop_probe"):
    log = SANDBOX / f"{tag}.log"
    t0 = time.time()
    with log.open("w", encoding="utf-8", errors="replace") as fh:
        r = subprocess.run(["xelatex", "-interaction=nonstopmode", "probe_index.tex"],
                           cwd=str(SANDBOX), stdout=fh, stderr=subprocess.STDOUT)
    if r.returncode != 0:
        raise RuntimeError(f"xelatex failed, see {log}")
    return SANDBOX / "probe_index.pdf", time.time() - t0


def is_header_row(r):
    return bool(CONT_RE.search(r["text"] or ""))


def build_header_keys(entries):
    """Normalized header texts (parent display + '(cont.)') for all L2 entries.

    Round29: narrow index columns make long continuation headers wrap over two
    visual rows (e.g. 'Locally compact Hausdorff space' + '(cont.)').  Matching
    the normalized concatenation of consecutive rows against these keys lets
    analyze_pdf treat a wrapped header as ONE header block.
    """
    keys = set()
    for e in entries:
        if e.get("level") == 2 and e.get("parent_index") is not None:
            p = entries[e["parent_index"]]["display"].strip()
            for v in (p, p.rstrip(":").rstrip()):
                k = fb.norm_tex(v)
                if k:
                    keys.add(k + "cont")
    return keys


def detect_header_blocks(rows, header_keys, max_rows=3):
    """Return dict start_index -> (length, concatenated_text) for header blocks."""
    blocks = {}
    i = 0
    n = len(rows)
    while i < n:
        matched = None
        concat = ""
        for k in range(1, max_rows + 1):
            if i + k > n:
                break
            concat = (concat + " " + rows[i + k - 1]["text"]).strip()
            if fb.norm_generic(concat) in header_keys:
                matched = k
                break
            if "(cont.)" in concat:
                # Round30: math sub/superscripts can be emitted by PyMuPDF as
                # separate baselines in a different order than the TeX key
                # (e.g. $\mathbb{R}_{l}^{2}$ + (cont.) -> rows "R2" + "l (cont.)",
                #  norm "r2lcont" vs key "rl2cont").  Compare sorted characters.
                normc = fb.norm_generic(concat)
                if any(len(hk) == len(normc) and sorted(hk) == sorted(normc)
                       for hk in header_keys):
                    matched = k
                    break
        if matched is None and is_header_row(rows[i]):
            matched = 1
            concat = rows[i]["text"]
        if matched:
            blocks[i] = (matched, concat)
            i += matched
        else:
            i += 1
    return blocks


def analyze_pdf(pdf_path, entries, base_left, thr, skip_colon=False):
    """Return (required_set, details, diagnostics)."""
    pages, start = fb.extract_pages(str(pdf_path))
    # Map each page/side row to a stable key; strip headers for body alignment.
    header_keys = build_header_keys(entries)
    body_pages = []
    keyed = {}  # (pdf_page, side, row_index_in_side) -> dict
    header_rows = []
    prev_body_idx = None
    for p in pages:
        bp = dict(pdf_page=p["pdf_page"], label=p["label"], left=[], right=[])
        for side, key in (("L", "left"), ("R", "right")):
            rows = [r for r in p[key] if not fb.is_skip_line(r, p["label"])]
            blocks = detect_header_blocks(rows, header_keys)
            j = 0
            while j < len(rows):
                r = rows[j]
                if j in blocks:
                    blen, btext = blocks[j]
                    item = dict(pdf_page=p["pdf_page"], label=p["label"], side=side,
                                y=r["y"], x0=r["x0"], text=btext, fonts=r["fonts"],
                                is_header=True, row_j=j, n_rows=blen)
                    header_rows.append(item)
                    j += blen
                    continue
                item = dict(pdf_page=p["pdf_page"], label=p["label"], side=side,
                            y=r["y"], x0=r["x0"], text=r["text"], fonts=r["fonts"],
                            is_header=False, row_j=j)
                bp[key].append(r)
                keyed[(p["pdf_page"], side, j)] = item
                j += 1
        body_pages.append(bp)
    ordered, unmatched = fb.align_visual_lines(body_pages, entries)
    # Attach entry_idx back to keyed items in reading order
    body_items = [it for it in sorted(keyed.values(),
                  key=lambda q: (q["pdf_page"], 0 if q["side"] == "L" else 1, q["row_j"]))]
    assert len(ordered) == len(body_items), (len(ordered), len(body_items))
    for o, it in zip(ordered, body_items):
        it["entry_idx"] = o["entry_idx"]

    # Build per-page row lists in reading order including headers
    all_by_page_side = {}
    for it in list(body_items) + header_rows:
        all_by_page_side.setdefault((it["pdf_page"], it["side"]), []).append(it)
    for k in all_by_page_side:
        all_by_page_side[k].sort(key=lambda q: q["row_j"])

    required = set()
    details = []
    interior_headers = []
    right_top_headers = []
    nonorphan_tops = []
    prev_page_last_idx = None
    # We need `prev_body_idx` = last body entry of previous page reading order.
    page_last_idx = {}
    for page in [p["pdf_page"] for p in pages]:
        last = None
        for side in ("L", "R"):
            for it in all_by_page_side.get((page, side), []):
                if it.get("entry_idx") is not None:
                    last = it["entry_idx"]
        page_last_idx[page] = last

    for pi, p in enumerate(pages):
        pg = p["pdf_page"]
        L = all_by_page_side.get((pg, "L"), [])
        R = all_by_page_side.get((pg, "R"), [])
        if not L:
            continue
        top = L[0]
        prev_idx = page_last_idx[pages[pi - 1]["pdf_page"]] if pi > 0 else None
        if top["is_header"]:
            # find first body line after top in left column (or right col if none? convention left)
            nxt = next((x for x in L[1:] if not x["is_header"] and x["entry_idx"] is not None), None)
            if nxt is not None:
                required.add(nxt["entry_idx"])
                details.append(dict(page=pg, label=p["label"], kind="header_top",
                                    entry_idx=nxt["entry_idx"],
                                    header_text=top["text"][:80], sub=nxt["text"][:60],
                                    top_y=round(top["y"], 1)))
            else:
                details.append(dict(page=pg, label=p["label"], kind="header_top_unmapped",
                                    header_text=top["text"][:80]))
        elif top["x0"] >= thr and top["entry_idx"] is not None and top["entry_idx"] != prev_idx:
            e = entries[top["entry_idx"]]
            if e["level"] == 2 and e["parent_index"] is not None:
                parent_disp = entries[e["parent_index"]]["display"]
                if skip_colon and parent_disp.strip().endswith(":"):
                    nonorphan_tops.append(dict(page=pg, label=p["label"],
                                               kind="skipped_colon_orphan",
                                               entry_idx=top["entry_idx"],
                                               parent=parent_disp, text=top["text"][:60]))
                else:
                    required.add(top["entry_idx"])
                    details.append(dict(page=pg, label=p["label"], kind="orphan_top",
                                        entry_idx=top["entry_idx"],
                                        parent=parent_disp,
                                        text=top["text"][:60], top_y=round(top["y"], 1)))
            else:
                nonorphan_tops.append(dict(page=pg, label=p["label"], kind="indented_non_l2",
                                           entry_idx=top["entry_idx"], text=top["text"][:60]))
        else:
            nonorphan_tops.append(dict(page=pg, label=p["label"],
                                       kind="l1_top" if top["x0"] < thr else "wrap_top",
                                       entry_idx=top["entry_idx"], text=top["text"][:60]))

        # interior headers on this page (any header not the very first left row)
        for it in L[1:] + R:
            if it["is_header"]:
                interior_headers.append(dict(page=pg, label=p["label"], side=it["side"],
                                             row_j=it["row_j"], text=it["text"][:70],
                                             y=round(it["y"], 1)))
        if R and R[0]["is_header"]:
            right_top_headers.append(dict(page=pg, label=p["label"], text=R[0]["text"][:70]))

    diagnostics = dict(ordered=len(ordered), unmatched=len(unmatched),
                       header_rows=len(header_rows), interior_headers=interior_headers,
                       right_top_headers=right_top_headers,
                       nonorphan_tops=nonorphan_tops)
    return required, details, diagnostics


def run_loop(base_text, entries, start_S, fmt="A", max_iter=15, label="loop", record=True):
    left_x = [43.938]  # fixed from final PDF; recompute from first compile if needed
    thr = 51.88
    S = set(start_S)
    history = []
    seen = {}
    converged = False
    cycle = None
    t0 = time.time()
    for it in range(1, max_iter + 1):
        text = build_text(base_text, entries, S, fmt=fmt)
        (SANDBOX / "probe_index.ind").write_text(text, encoding="utf-8", newline="")
        pdf, dt = compile_probe()
        req, details, diag = analyze_pdf(pdf, entries, left_x[0], thr, skip_colon=(fmt == "C"))
        req = set(req)
        sig = tuple(sorted(req))
        h = hashlib.sha1(repr(sig).encode()).hexdigest()[:10]
        rec = dict(iter=it, S_in=sorted(S), S_out=sorted(req),
                   S_in_n=len(S), S_out_n=len(req), hash=h,
                   details=details,
                   skipped_colon_tops=[d for d in diag["nonorphan_tops"]
                                       if d.get("kind") == "skipped_colon_orphan"],
                   interior_headers=diag["interior_headers"],
                   right_top_headers=diag["right_top_headers"],
                   unmatched=diag["unmatched"], header_rows=diag["header_rows"],
                   compile_s=round(dt, 2))
        history.append(rec)
        print(f"[{label}] iter {it}: |S_in|={len(S)} -> |S_out|={len(req)} hash={h} "
              f"headers_rendered={diag['header_rows']} interior={len(diag['interior_headers'])} "
              f"unmatched={diag['unmatched']} ({dt:.1f}s)")
        for d in details:
            if d["kind"] not in ("header_top", "orphan_top"):
                print("    !!", d)
        if req == S:
            converged = True
            print(f"[{label}] CONVERGED at iter {it}")
            if record:
                (SANDBOX / "probe_fixed.pdf").write_bytes(pdf.read_bytes())
                (SANDBOX / f"probe_fixed_{label}.ind").write_text(text, encoding="utf-8", newline="")
            break
        if sig in seen:
            cycle = (seen[sig], it)
            print(f"[{label}] CYCLE detected between iter {seen[sig]} and {it}")
            break
        seen[sig] = it
        S = req
    return dict(label=label, start=sorted(start_S), fmt=fmt, converged=converged,
                cycle=cycle, iterations=history, elapsed=round(time.time() - t0, 1))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fmt", default="A")
    ap.add_argument("--out", default=None)
    ap.add_argument("--max-iter", type=int, default=15)
    ap.add_argument("--seed", default="empty", choices=["empty", "union"])
    args = ap.parse_args()

    base_text = BASE_IND.read_text(encoding="utf-8")
    _, entries, _ = parse_ind(base_text)
    out_path = Path(args.out) if args.out else HERE / "analysis/loop_final.json"

    if args.seed == "empty":
        res = run_loop(base_text, entries, set(), fmt=args.fmt, max_iter=args.max_iter,
                       label=f"fmt{args.fmt}_empty")
        result = res
    else:
        # first run empty to gather union
        r0 = run_loop(base_text, entries, set(), fmt=args.fmt, max_iter=args.max_iter,
                      label=f"fmt{args.fmt}_empty", record=False)
        union = set()
        for h in r0["iterations"]:
            union |= set(h["S_in"]) | set(h["S_out"])
        print(f"union candidates ({len(union)}): {sorted(union)}")
        r1 = run_loop(base_text, entries, union, fmt=args.fmt, max_iter=args.max_iter,
                      label=f"fmt{args.fmt}_union", record=True)
        result = dict(union=sorted(union), empty=r0, union_run=r1)
    out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("wrote", out_path)


if __name__ == "__main__":
    main()
