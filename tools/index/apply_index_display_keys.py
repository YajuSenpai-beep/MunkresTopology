#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""FB-10 / FB-11 deterministic post-processor for the generated .ind.

Runs AFTER makeindex (+ fix_ind_seealso.py + FB-08/09 postprocess) and BEFORE
the final xelatex passes.  It rewrites DISPLAY KEYS ONLY, using an explicit
content-addressed mapping TSV (display_key_mapping.tsv):

  * sort keys in .idx are untouched (makeindex already sorted the .ind);
  * page anchors (\\hyperpage / \\hyperxindexformat) are untouched byte-for-byte;
  * entry order / L1-L2 association / entry count are untouched;
  * no source .tex is modified.

Usage:
    python apply_index_display_keys.py [IND] [--mapping MAPPING.tsv]
                                       [--out OUT.ind] [--json-report R.json]
                                        [--check-only]

If --out is omitted, IND is updated in place (like fix_ind_seealso.py).
Idempotent: running it on an already processed .ind is a verified no-op.
Exit code 0 only if every validation check passes.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sys
from collections import OrderedDict, defaultdict
from pathlib import Path

from indlib import parse_ind, entry_signature, split_entry

HERE = Path(__file__).resolve().parent
DEFAULT_MAPPING = HERE / "display_key_mapping.tsv"
DEFAULT_IND = Path("Topology_by_Munkres.ind")


def load_mapping(path: Path):
    rows = []
    with path.open(encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh, delimiter="\t")
        needed = {"display_before", "display_after", "expected_count"}
        if not needed.issubset(reader.fieldnames or []):
            raise SystemExit(f"mapping TSV missing columns {needed}: {path}")
        for r in reader:
            rows.append(dict(
                row_id=r.get("row_id", ""),
                fb=r.get("fb", ""),
                before=r["display_before"],
                after=r["display_after"],
                expected_count=int(r["expected_count"]),
                snapshot_lines=r.get("snapshot_lines", ""),
                note=r.get("note", ""),
            ))
    # aggregate duplicate (before, after) rows if any; reject conflicts
    by_before = defaultdict(list)
    for r in rows:
        by_before[r["before"]].append(r)
    conflicts = {}
    for b, rr in by_before.items():
        afters = {x["after"] for x in rr}
        if len(afters) > 1:
            conflicts[b] = sorted(afters)
    if conflicts:
        raise SystemExit(f"mapping has conflicting targets for the same display_before: {conflicts}")
    agg = OrderedDict()
    for r in rows:
        key = (r["before"], r["after"])
        if key in agg:
            agg[key]["expected_count"] += r["expected_count"]
            agg[key]["note"] = (agg[key]["note"] + " " + r["note"]).strip()
        else:
            agg[key] = dict(r)
    return list(agg.values())


def sha256_text(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def count_structure(entries, meta):
    return dict(
        entries_total=len(entries),
        entries_l1=sum(1 for e in entries if e["level"] == 1),
        entries_l2=sum(1 for e in entries if e["level"] == 2),
        lettergroups=len(meta["lettergroups"]),
        indexspaces=len(meta["indexspaces"]),
        begin_end=len(meta["begin_end"]),
    )


def apply_mapping(text: str, mapping_rows):
    """Apply display mapping to .ind text. Returns (new_text, result_dict)."""
    lines, entries, meta = parse_ind(text)
    errors = []
    warnings = []

    # index entries by display
    before_counts = defaultdict(int)
    after_counts = defaultdict(int)
    for e in entries:
        before_counts[e["display"]] += 1
        after_counts[e["display"]] += 1

    total_before_matches = sum(before_counts[r["before"]] for r in mapping_rows)
    total_expected = sum(r["expected_count"] for r in mapping_rows)

    # Already applied? (all "before" absent, all "after" present at expected counts)
    if total_before_matches == 0:
        ok_after = all(after_counts[r["after"]] == r["expected_count"] for r in mapping_rows)
        if ok_after and sum(r["expected_count"] for r in mapping_rows) > 0:
            res = dict(status="already_applied_noop", changed_occurrences=0,
                       mapping_rows=len(mapping_rows), expected_occurrences=total_expected,
                       structure=count_structure(entries, meta), errors=[], warnings=[])
            return text, res
        missing = {r["before"]: (before_counts[r["before"]], r["expected_count"])
                   for r in mapping_rows if before_counts[r["before"]] != r["expected_count"]}
        errors.append(f"no display_before matches found but result is not already-applied; mismatches={missing}")
        return text, dict(status="failed", errors=errors, warnings=warnings,
                          changed_occurrences=0, mapping_rows=len(mapping_rows),
                          expected_occurrences=total_expected,
                          structure=count_structure(entries, meta))

    # Build lookup before -> row
    by_before = {r["before"]: r for r in mapping_rows}
    # Partial application guard
    for r in mapping_rows:
        if 0 < before_counts[r["before"]] < r["expected_count"] and after_counts[r["after"]] > 0:
            warnings.append(f"partial pre-existing after display for row {r['row_id']}")

    new_lines = list(lines)
    seen = defaultdict(int)
    changed = []
    used_rows = set()

    for e in entries:
        disp = e["display"]
        row = by_before.get(disp)
        if row is None:
            continue
        seen[disp] += 1
        idx = e["start"] - 1
        raw = new_lines[idx]
        needle = e["prefix"] + " " + disp
        pos = raw.find(needle)
        if pos < 0:
            errors.append(f"entry at line {e['start']} display not found literally on first physical line: {disp!r}")
            continue
        # ensure this is the prefix at the start of the entry content (after leading ws)
        if raw[:pos].strip() != "":
            errors.append(f"entry at line {e['start']} unexpected text before prefix: {raw[:pos]!r}")
            continue
        repl = e["prefix"] + " " + row["after"]
        new_raw = raw[:pos] + repl + raw[pos + len(needle):]
        # Verify remainder (comma/space/wrap tail or entire continuation lines) untouched
        old_tail_on_line = raw[pos + len(needle):]
        new_tail_on_line = new_raw[pos + len(repl):]
        if old_tail_on_line != new_tail_on_line:
            errors.append(f"internal error: tail changed at line {e['start']}")
        new_lines[idx] = new_raw
        used_rows.add(row["row_id"])
        changed.append(dict(line=e["start"], level=e["level"], fb=row["fb"],
                            before=disp, after=row["after"], parent=e["parent_index"]))

    # Check expected counts
    count_check = []
    for r in mapping_rows:
        actual = seen.get(r["before"], 0)
        ok = actual == r["expected_count"]
        count_check.append(dict(row_id=r["row_id"], fb=r["fb"], before=r["before"],
                                expected=r["expected_count"], actual=actual, ok=ok))
        if not ok:
            errors.append(f"count mismatch row {r['row_id']} ({r['fb']}): expected {r['expected_count']} got {actual}: {r['before']!r}")

    new_text = "\n".join(new_lines) + ("\n" if text.endswith("\n") else "")
    # Re-parse and verify invariants
    nlines, nentries, nmeta = parse_ind(new_text)
    if len(nentries) != len(entries):
        errors.append(f"entry count changed: {len(entries)} -> {len(nentries)}")

    sig_ok = len(nentries) == len(entries) and all(
        entry_signature(a) == entry_signature(b) for a, b in zip(entries, nentries))
    if not sig_ok:
        errors.append("entry signature changed (level/prefix/tail/parent/line-span)")

    # Non-entry lines identical
    def mask_entry_lines(ls, ents):
        s = set()
        for e in ents:
            for i in range(e["start"] - 1, e["end"]):
                s.add(i)
        return [("ENTRY" if i in s else ls[i]) for i in range(len(ls))]

    nonentry_ok = mask_entry_lines(lines, entries) == mask_entry_lines(nlines, nentries)
    if not nonentry_ok:
        errors.append("non-entry lines changed")

    # All lines except first lines of changed entries identical
    changed_starts = {c["line"] for c in changed}
    other_lines_ok = all(
        (lines[i] == nlines[i]) or ((i + 1) in changed_starts)
        for i in range(len(lines))
    ) and len(lines) == len(nlines)
    if not other_lines_ok:
        errors.append("lines other than changed entry first lines were modified")

    # check tails sequence exactly
    tails_before = [e["tail"] for e in entries]
    tails_after = [e["tail"] for e in nentries]
    tails_ok = tails_before == tails_after
    if not tails_ok:
        errors.append("tail (page anchors / see-also) sequence changed")

    # anchor token counts
    def anchor_counts(s):
        return (s.count("\\hyperpage"), s.count("\\hyperxindexformat"),
                s.count("\\see{"), s.count("\\seealso{"))
    anchors_ok = anchor_counts(text) == anchor_counts(new_text)
    if not anchors_ok:
        errors.append(f"anchor counts changed: {anchor_counts(text)} -> {anchor_counts(new_text)}")

    struct_before = count_structure(entries, meta)
    struct_after = count_structure(nentries, nmeta)
    if struct_before != struct_after:
        errors.append(f"structure changed: {struct_before} -> {struct_after}")

    # Ensure no mapped old display remains, and after displays present at expected counts
    final_displays = defaultdict(int)
    for e in nentries:
        final_displays[e["display"]] += 1
    residual_old = {r["before"] for r in mapping_rows if final_displays[r["before"]] > 0}
    if residual_old:
        errors.append(f"residual old displays remain: {sorted(residual_old)[:5]}")
    after_ok = all(final_displays[r["after"]] == r["expected_count"] for r in mapping_rows)
    if not after_ok:
        bad = {r["after"]: (final_displays[r["after"]], r["expected_count"])
               for r in mapping_rows if final_displays[r["after"]] != r["expected_count"]}
        errors.append(f"after display counts mismatch: {bad}")

    status = "ok" if not errors else "failed"
    res = dict(
        status=status,
        changed_occurrences=len(changed),
        mapping_rows=len(mapping_rows),
        expected_occurrences=total_expected,
        structure_before=struct_before,
        structure_after=struct_after,
        checks=dict(
            entry_count_unchanged=len(entries) == len(nentries),
            entry_signatures_unchanged=sig_ok,
            nonentry_lines_unchanged=nonentry_ok,
            other_lines_unchanged=other_lines_ok,
            tails_anchors_unchanged=tails_ok,
            anchor_token_counts_unchanged=anchors_ok,
            counts_match_mapping=all(c["ok"] for c in count_check),
            no_residual_old=not residual_old,
            after_counts_present=after_ok,
        ),
        count_check=count_check,
        changed=changed,
        errors=errors,
        warnings=warnings,
        sha256_before=sha256_text(text),
        sha256_after=sha256_text(new_text),
    )
    return new_text, res


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("ind", nargs="?", default=str(DEFAULT_IND))
    ap.add_argument("--mapping", default=str(DEFAULT_MAPPING))
    ap.add_argument("--out", default=None, help="output path (default: update IND in place)")
    ap.add_argument("--json-report", default=None)
    ap.add_argument("--check-only", action="store_true", help="validate without writing")
    args = ap.parse_args(argv)

    ind_path = Path(args.ind)
    mapping_path = Path(args.mapping)
    text = ind_path.read_text(encoding="utf-8")
    mapping_rows = load_mapping(mapping_path)
    new_text, res = apply_mapping(text, mapping_rows)
    res["ind"] = str(ind_path.resolve())
    res["mapping"] = str(mapping_path.resolve())

    if res["status"] == "failed":
        for e in res["errors"]:
            print("ERROR:", e, file=sys.stderr)
        if args.json_report:
            Path(args.json_report).write_text(json.dumps(res, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return 1

    if args.check_only:
        print(f"CHECK-ONLY {res['status']}: {res['changed_occurrences']} occurrences would change "
              f"({res['mapping_rows']} mapping rows)")
    elif res["status"] == "already_applied_noop":
        print(f"already applied: 0 changes; {res['mapping_rows']} rows / {res['expected_occurrences']} after occurrences verified")
    else:
        out_path = Path(args.out) if args.out else ind_path
        out_path.write_text(new_text, encoding="utf-8", newline="")
        print(f"applied: {res['changed_occurrences']} occurrences across {res['mapping_rows']} mapping rows -> {out_path}")

    if args.json_report:
        Path(args.json_report).write_text(json.dumps(res, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if res["warnings"]:
        for w in res["warnings"]:
            print("WARN:", w, file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
