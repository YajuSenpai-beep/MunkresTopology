# -*- coding: utf-8 -*-
r"""Post-makeindex see/seealso fixes for Topology_by_Munkres.ind.

Two deterministic transforms (Round30 index fix 2):

1. Remove the comma makeindex puts before a see/seealso encapsulation.
   2000 edition prints:  Lindelöf condition, 192 (see also Regular Lindelöf space)
   makeindex emits:      \hyperpage{211}, \hyperxindexformat{\seealso{...}}{...}
   The comma is removed here; the parentheses are added by \see/\seealso in the sty.

2. Page references before the see-also parenthetical.
   makeindex sorts the see-also encapsulation (emitted at page 164) among the
   ordinary page refs, e.g.
       \item Countable basis at a point, \hyperpage{146}
             \hyperxindexformat{\seealso{First-countability}}{164},
             \hyperpage{214}
   which prints "146 (see also First-countability), 214".  The 2000 edition
   prints all page numbers first, then the parenthetical.  Any logical entry
   whose see/seealso token is followed by a \hyperpage token is rewritten to
       \item Countable basis at a point, \hyperpage{146}, \hyperpage{214}
             \hyperxindexformat{\seealso{First-countability}}{164}
   Token order/count (pages, \hyperpage, \hyperxindexformat, \see/, \seealso{)
   is preserved; only the relative order within the entry changes.

Run after makeindex and before the final xelatex passes.  Idempotent.
"""
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from indlib import parse_ind  # noqa: E402

BS = chr(92)
HP = BS + "hyperpage{"
HX = BS + "hyperxindexformat"


def _match_brace(s, i):
    """s[i] == '{'; return index just after the matching '}'."""
    assert s[i] == "{", (i, s[i:i + 10])
    depth = 0
    j = i
    while j < len(s):
        c = s[j]
        if c == BS:
            j += 2
            continue
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return j + 1
        j += 1
    raise ValueError("unbalanced braces in index tail")


def _tail_tokens(tail):
    """Return list of (kind, token_text) for page refs and see/seealso tokens."""
    toks = []
    i = 0
    n = len(tail)
    while i < n:
        if tail.startswith(HP, i):
            j = _match_brace(tail, i + len(HP) - 1)
            toks.append(("page", tail[i:j]))
            i = j
        elif tail.startswith(HX, i):
            j = i + len(HX)
            while j < n and tail[j] in " \t\r\n":
                j += 1
            j = _match_brace(tail, j)      # {seealso{...}}
            while j < n and tail[j] in " \t\r\n":
                j += 1
            j = _match_brace(tail, j)      # {page}
            toks.append(("see", tail[i:j]))
            i = j
        else:
            i += 1
    return toks


def _first_tail_pos(raw):
    pos = raw.find(HP)
    if pos < 0:
        pos = raw.find(HX)
    return pos


def reorder_seealso(text):
    """Move see/seealso tokens after all \\hyperpage refs inside each entry.

    Returns (new_text, changed_list).  Changed list entries are dicts with
    start/end (1-based old physical line numbers), display, old_lines,
    new_lines.
    """
    lines, entries, _meta = parse_ind(text)
    new_lines = list(lines)
    changed = []
    for e in reversed(entries):
        toks = _tail_tokens(e["tail"])
        if not any(k == "page" for k, _ in toks) or not any(k == "see" for k, _ in toks):
            continue
        seen_see = False
        needs = False
        for k, _ in toks:
            if k == "see":
                seen_see = True
            elif k == "page" and seen_see:
                needs = True
                break
        if not needs:
            continue
        pages = [t for k, t in toks if k == "page"]
        sees = [t for k, t in toks if k == "see"]
        start = e["start"] - 1
        end = e["end"]
        raw_lines = lines[start:end]
        first = raw_lines[0]
        pos = _first_tail_pos(first)
        if pos < 0:
            raise SystemExit(f"seealso-order: no tail token in entry at line {e['start']}")
        prefix = first[:pos].rstrip()
        new_entry = [prefix + " " + ", ".join(pages) + " ",
                     "\t\t" + " ".join(sees)]
        new_lines[start:end] = new_entry
        changed.append(dict(start=e["start"], end=e["end"], level=e["level"],
                            display=e["display"], pages=len(pages), sees=len(sees),
                            old_lines=raw_lines, new_lines=new_entry))
    new_text = "\n".join(new_lines) + ("\n" if text.endswith("\n") else "")
    return new_text, changed


def main():
    IND = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("Topology_by_Munkres.ind")
    shutil.copy(IND, IND.with_suffix(".ind.bak"))

    text = IND.read_text(encoding="utf-8")
    text2, n = re.subn(r",(\s*)\\hyperxindexformat", r"\1\\hyperxindexformat", text)
    text3, changed = reorder_seealso(text2)
    # safety: anchor/token counts must be preserved byte-count-wise
    for tok in ("\\hyperpage", "\\hyperxindexformat", "\\see{", "\\seealso{"):
        if text.count(tok) != text3.count(tok):
            raise SystemExit(f"seealso-order: token count changed for {tok}: "
                             f"{text.count(tok)} -> {text3.count(tok)}")
    IND.write_text(text3, encoding="utf-8", newline="\n")
    print("removed", n, "commas before see/seealso")
    print("reordered", len(changed), "entries with page refs after see/seealso")
    for c in reversed(changed):
        print("  [seealso-order] %r: %d page(s), %d see token(s)"
              % (c["display"], c["pages"], c["sees"]))


if __name__ == "__main__":
    main()
