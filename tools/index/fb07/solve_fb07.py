#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Solve the FB-07 continuation-header fixed point for a given final .ind.

Prerequisites:
  * a standalone index probe sandbox with probe_index.tex, TopologyBook.sty and
    fonts/ (the same sandbox used for validation; the probe body layout matches
    the final 20 index pages exactly: 1496 body lines, same order/x0/text);
  * input .ind = final sorted + display-keyed index (post makeindex + seealso +
    frontback + display-key adjustment).

Algorithm (format A/B, from empty seed):
  S0 = {}
  S_{k+1} = page-top requirements rendered with headers S_k inserted
  (a page-top left line that is a \\fbcont header requires its following
  subitem; an indented L2 new-entry start requires that subitem; interior or
  right-column headers are dropped).
It converges on the frozen Round-1 index in 6 iterations to a 10-header fixed
point independent of colon formatting (A vs B: same S, same pagination).
Seed=union finds a different 14-header fixed point (non-unique); empty seed is
the canonical minimal-perturbation solution.

Emits the candidate .ind (with \\fbcont definitions/headers) and a JSON report.
Does not modify the input .ind or any formal source/PDF.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import fb07_loop as L  # noqa: E402
from indlib import parse_ind  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ind", default=str(HERE / "in/Topology_by_Munkres.ind"))
    ap.add_argument("--sandbox", default=str(HERE / "sandbox"))
    ap.add_argument("--fmt", choices=["A", "B", "C"], default="A")
    ap.add_argument("--seed", choices=["empty", "union"], default="empty")
    ap.add_argument("--max-iter", type=int, default=12)
    ap.add_argument("--out-ind", required=True)
    ap.add_argument("--report", required=True)
    args = ap.parse_args()

    ind_path = Path(args.ind).resolve()
    L.SANDBOX = Path(args.sandbox).resolve()
    if not (L.SANDBOX / "probe_index.tex").exists():
        raise SystemExit(f"probe_index.tex not found in {L.SANDBOX}")
    base_text = ind_path.read_text(encoding="utf-8")
    _, entries, meta = parse_ind(base_text)

    if args.seed == "empty":
        res = L.run_loop(base_text, entries, set(), fmt=args.fmt,
                         max_iter=args.max_iter, label=f"solve_{args.fmt}", record=True)
        final_S = set(res["iterations"][-1]["S_out"])
        history = res["iterations"]
        converged = res["converged"]
        cycle = res["cycle"]
    else:
        r0 = L.run_loop(base_text, entries, set(), fmt=args.fmt,
                        max_iter=args.max_iter, label=f"solve_{args.fmt}_empty", record=False)
        union = set()
        for h in r0["iterations"]:
            union |= set(h["S_in"]) | set(h["S_out"])
        r1 = L.run_loop(base_text, entries, union, fmt=args.fmt,
                        max_iter=args.max_iter, label=f"solve_{args.fmt}_union", record=True)
        final_S = set(r1["iterations"][-1]["S_out"])
        history = r1["iterations"]
        converged = r1["converged"]
        cycle = r1["cycle"]

    out_ind = Path(args.out_ind).resolve()
    if out_ind == ind_path:
        raise SystemExit("refusing to overwrite input .ind; use a new --out-ind")
    cand_text = L.build_text(base_text, entries, final_S, fmt=args.fmt)
    _, centries, cmeta = parse_ind(cand_text)
    sig_b = [(e["level"], e["prefix"], e["display"], e["tail"], e["parent_index"]) for e in entries]
    sig_c = [(e["level"], e["prefix"], e["display"], e["tail"], e["parent_index"]) for e in centries]
    struct_ok = sig_b == sig_c
    anchors_ok = all(base_text.count(t) == cand_text.count(t)
                     for t in ("\\hyperpage", "\\hyperxindexformat", "\\see{", "\\seealso{"))
    if converged and struct_ok and anchors_ok:
        out_ind.parent.mkdir(parents=True, exist_ok=True)
        out_ind.write_text(cand_text, encoding="utf-8", newline="")
        written = True
    else:
        written = False

    report = dict(
        input_ind=str(ind_path), input_sha256=hashlib.sha256(base_text.encode("utf-8")).hexdigest(),
        format=args.fmt, seed=args.seed, max_iter=args.max_iter,
        converged=converged, cycle=cycle,
        final_S=sorted(final_S), header_count=len(final_S),
        iterations=[dict(iter=h["iter"], S_in_n=h["S_in_n"], S_out_n=h["S_out_n"],
                         hash=h["hash"], S_in=h["S_in"], S_out=h["S_out"],
                         interior=len(h["interior_headers"]),
                         skipped_colon=len(h.get("skipped_colon_tops", [])),
                         details=h["details"])
                    for h in history],
        structure_preserved=struct_ok, anchors_preserved=anchors_ok,
        entries=len(entries), lines_base=len(base_text.splitlines()),
        lines_cand=len(cand_text.splitlines()),
        out_ind=str(out_ind), written=written,
        out_sha256=(hashlib.sha256(cand_text.encode("utf-8")).hexdigest() if written else None),
    )
    Path(args.report).parent.mkdir(parents=True, exist_ok=True)
    Path(args.report).write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"[solve_fb07] fmt={args.fmt} seed={args.seed} converged={converged} cycle={cycle} "
          f"Headers={len(final_S)} struct_ok={struct_ok} anchors_ok={anchors_ok} written={written}")
    if final_S:
        for idx in sorted(final_S):
            e = entries[idx]
            print(f"  entry {idx} line {e['start']}: {entries[e['parent_index']]['display']} -> {e['display']}")
    print("out:", out_ind if written else "(not written)")
    return 0 if (converged and struct_ok and anchors_ok) else 1


if __name__ == "__main__":
    raise SystemExit(main())
