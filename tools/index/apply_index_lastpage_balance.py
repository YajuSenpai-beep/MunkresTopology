#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Round30 L29-RT-03: balance the final index page columns.

Inserts a single `\\vfill\\penalty-10000` before a chosen entry on the last index page so
the tail of the index splits ~50/50 between the left and right columns.  The
target line is derived deterministically from the FB-07 probe PDF:
  * parse base .ind (no \\fbcont), strip FB-07 headers from probe rows,
  * align visual lines to entries (fb07_loop / apply_fb07_continuations),
  * pick the entry start nearest the midpoint of the last page's body lines,
  * map its base .ind line to the candidate .ind (with \\fbcont headers),
  * insert "  \\vfill\\penalty-10000" before that line (LaTeX base has no \\columnbreak).

Page count and entry count are unchanged; pages before the last are untouched,
so the FB-07 fixed point stays valid.  Usage:

  python apply_index_lastpage_balance.py --base-ind BASE.ind \
      --candidate-ind CAND.ind --pdf probe_fixed.pdf --out OUT.ind \
      --fb07-dir DIR [--report REPORT.json]
"""
from __future__ import annotations
import argparse, json, shutil, sys
from pathlib import Path

BS = chr(92)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--base-ind', required=True)
    ap.add_argument('--candidate-ind', required=True)
    ap.add_argument('--pdf', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--fb07-dir', required=True)
    ap.add_argument('--report', default=None)
    args = ap.parse_args()

    sys.path.insert(0, str(Path(args.fb07_dir).resolve()))
    import fb07_loop as L
    import apply_fb07_continuations as fb
    from indlib import parse_ind

    base_text = Path(args.base_ind).read_text(encoding='utf-8')
    cand_text = Path(args.candidate_ind).read_text(encoding='utf-8')
    if (BS + 'vfill' + BS + 'penalty-10000') in cand_text or (BS + 'columnbreak') in cand_text:
        Path(args.out).write_text(cand_text, encoding='utf-8', newline='')
        print('[balance] candidate already has break marker; copied')
        return 0
    _, entries, _ = parse_ind(base_text)

    pages, _ = fb.extract_pages(args.pdf)
    header_keys = L.build_header_keys(entries)
    body_pages = []
    for p in pages:
        bp = dict(pdf_page=p['pdf_page'], label=p['label'], left=[], right=[])
        for side, key in (('L', 'left'), ('R', 'right')):
            rows = [r for r in p[key] if not fb.is_skip_line(r, p['label'])]
            blocks = L.detect_header_blocks(rows, header_keys)
            drop = set()
            for j, (blen, _btext) in blocks.items():
                for q in range(j, j + blen):
                    drop.add(q)
            bp[key] = [r for j, r in enumerate(rows) if j not in drop]
        body_pages.append(bp)
    ordered, unmatched = fb.align_visual_lines(body_pages, entries)
    last_pdf = pages[-1]['pdf_page']
    L_rows = [o for o in ordered if o['pdf_page'] == last_pdf and o['side'] == 'L']
    R_rows = [o for o in ordered if o['pdf_page'] == last_pdf and o['side'] == 'R']
    nL, nR = len(L_rows), len(R_rows)
    total = nL + nR
    target_left = total // 2
    # choose nearest entry-start row index around target_left (0-based)
    def is_entry_start(idx):
        if idx == 0:
            return True
        return L_rows[idx]['entry_idx'] != L_rows[idx - 1]['entry_idx']
    candidates = [idx for idx in range(1, nL) if is_entry_start(idx)]
    if not candidates:
        raise SystemExit('[balance] no entry-start candidates on last page')
    best = min(candidates, key=lambda k: (abs(k - target_left), k))
    eidx = L_rows[best]['entry_idx']
    if eidx is None:
        raise SystemExit('[balance] target row has no entry_idx')
    base_line = entries[eidx]['start']  # 1-based in base .ind

    # map base lines -> candidate lines (candidate = base + inserted \\fbcont lines)
    bl = base_text.splitlines()
    fl = cand_text.splitlines()
    j = 0
    base_to_cand = {}
    for i, line in enumerate(bl, 1):
        while j < len(fl) and fl[j] != line:
            j += 1
        if j >= len(fl):
            raise SystemExit(f'[balance] base line {i} not found in candidate')
        base_to_cand[i] = j + 1  # 1-based candidate line
        j += 1
    cand_line = base_to_cand[base_line]
    # insert before that line
    out_lines = list(fl)
    out_lines.insert(cand_line - 1, '  ' + BS + 'vfill' + BS + 'penalty-10000')
    out_text = '\n'.join(out_lines) + '\n'
    Path(args.out).write_text(out_text, encoding='utf-8', newline='')
    rep = dict(pdf=args.pdf, last_page_pdf=last_pdf,
               n_left_before=nL, n_right_before=nR, total=total,
               target_left=target_left,
               chosen_left_rows=best, chosen_right_rows=total - best,
               entry_idx=eidx, entry_display=entries[eidx]['display'],
               entry_parent=(entries[entries[eidx]['parent_index']]['display']
                             if entries[eidx]['parent_index'] is not None else None),
               base_line=base_line, cand_line=cand_line,
               inserted=BS + 'vfill' + BS + 'penalty-10000', out=args.out)
    if args.report:
        Path(args.report).parent.mkdir(parents=True, exist_ok=True)
        Path(args.report).write_text(json.dumps(rep, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(f'[balance] last page lines L={nL} R={nR} -> L={best} R={total-best}; '
          f'break before base line {base_line} / cand line {cand_line}: {entries[eidx]["display"][:50]}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
