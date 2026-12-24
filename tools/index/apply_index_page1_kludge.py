#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Round30 L29-RT-04 + post-audit item 1: Index page-1 column layout kludge.

Must run BEFORE solve_fb07.py so the FB-07 probe sees the final page-1 column
layout.  Idempotent; refusal-safe (does not overwrite anything else).

TeX cause of the old page-1 orphan ("does not separate S^2, 445" at the top of
the right column while its parent "Arc, 351, 433" sat at the bottom of the
left column):

  * book.cls/makeidx index entries are separate \\par paragraphs (\\@idxitem =
    \\par\\hangindent...), so the breakpoint between an \\item and its following
    \\subitem has penalty 0: TeX's column builder is free to break there.
  * The index page has first-column goal 379.31712pt - 11pt = 368.31712pt
    (sty \\enlargethispage{-11pt}) and second-column goal 379.31712pt - 7pt =
    372.31712pt (the \\enlargethispage{-7pt} inserted below lands in the second
    column's contribution list).  "Arc" ends at t=354.0pt; the subitem would
    end at t=372.0pt > 368.31712pt, so TeX breaks after Arc (p=0, cost 1859)
    and puts the subitem at the top of the right column.

Fix (all three edits are deterministic, text-addressed):
  1. Insert a blank line + \\penalty10000 between the Arc \\item and its
     \\subitem.  The blank line ends the Arc paragraph; the penalty is added in
     vertical mode, so TeX cannot break between Arc and its subitem.  The
     column break moves to before Arc (t=336.0pt); Arc + subitem now open the
     right column together.
  2. Keep \\enlargethispage{-7pt} after the subitem: it reduces the second
     column goal to 372.31712pt, so the next line from page 2 ("Ball, unit",
     t=379.0pt) is still rejected and page 2 is unchanged.
  3. The right column now carries one extra line (Arc) at the top.  To keep
     page-1 bottom clearance and all lines from lettergroup B onward (Baire
     category ... gies, 341) at their original coordinates, insert
     \\vspace*{-17.41pt} before the B \\indexspace.  This removes 17.41pt from
     the page-1 lettergroup-B top spacing (the extra line/offset is 17.41pt in
     the measured layout).  Result: Arc+subitem at right-column top; left ends
     at "Antipode-preserving, 407"; right ends at "gies, 341" y1=790.55pt
     (same body->folio clearance as before, ~22.3pt raster); "Ball, unit"
     still starts page 2; index remains 20 pages, FB-07 12 headers and the
     last-page 28/28 balance are untouched.
"""
import sys
from pathlib import Path

BS = chr(92)
MARKER_PAGE = BS + 'enlargethispage{-7pt}'
MARKER_PEN = BS + 'penalty10000'
B_COMPRESS_PT = '17.41'
MARKER_B = BS + 'vspace*{-' + B_COMPRESS_PT + 'pt}'

ARC_LINE = '  ' + BS + 'item Arc, ' + BS + 'hyperpage{351}, ' + BS + 'hyperpage{433}'
SUB_LINE = '    ' + BS + 'subitem does not separate $S^{2}$, ' + BS + 'hyperpage{445}'
B_ANCHOR = ['  ' + BS + 'indexspace', '  ' + BS + 'lettergroup{B}']


def main():
    ind = Path(sys.argv[1])
    text = ind.read_text(encoding='utf-8')
    present = (MARKER_PAGE in text, MARKER_PEN in text, MARKER_B in text)
    if all(present):
        print('[kludge] already present')
        return 0
    if any(present):
        raise SystemExit(f'[kludge] partially present markers (page,pen,B)={present}; '
                         'refusing to edit')
    lines = text.splitlines()

    # 1. forbid the column break between Arc and its subitem
    arc_hits = [i for i, l in enumerate(lines) if l == ARC_LINE]
    sub_hits = [i for i, l in enumerate(lines) if l == SUB_LINE]
    if len(arc_hits) != 1 or len(sub_hits) != 1 or sub_hits[0] != arc_hits[0] + 1:
        raise SystemExit(f'[kludge] Arc/subitem anchor mismatch: arc={arc_hits} sub={sub_hits}')
    ai = arc_hits[0]
    lines[ai + 1:ai + 1] = ['', '  ' + MARKER_PEN]
    # refresh subitem index after insertion
    sub_i = sub_hits[0] + 2

    # 2. right-column height cap (after the subitem, before Archimedean)
    lines.insert(sub_i + 1, '  ' + MARKER_PAGE)

    # 3. offset the extra Arc line inside the right column before lettergroup B
    b_hits = []
    for i in range(len(lines) - 1):
        if lines[i] == B_ANCHOR[0] and lines[i + 1] == B_ANCHOR[1]:
            b_hits.append(i)
    if len(b_hits) != 1:
        raise SystemExit(f'[kludge] lettergroup B anchor count {len(b_hits)} != 1')
    bi = b_hits[0]
    lines.insert(bi, '  ' + MARKER_B)

    out = '\n'.join(lines) + '\n'
    # structural sanity: exactly one marker of each kind, anchor tokens intact
    for m in (MARKER_PAGE, MARKER_PEN, MARKER_B):
        if out.count(m) != 1:
            raise SystemExit(f'[kludge] marker count wrong for {m!r}: {out.count(m)}')
    for tok in ('\\hyperpage', '\\hyperxindexformat', '\\see{', '\\seealso{',
                '\\subitem ', '\\item ', '\\lettergroup{', '\\indexspace'):
        if out.count(tok) != text.count(tok):
            raise SystemExit(f'[kludge] token count changed for {tok}: '
                             f'{text.count(tok)} -> {out.count(tok)}')
    ind.write_text(out, encoding='utf-8', newline='')
    print(f'[kludge] inserted penalty (line {ai + 3}), {MARKER_PAGE} (line {sub_i + 3}), '
          f'{MARKER_B} (line {bi + 4})')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
