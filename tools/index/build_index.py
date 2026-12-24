#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Reproducible index build wrapper (Round30).

Reproduces the shipped index from a plain LaTeX-generated .idx:

  1. apply_sort_keys.py      hidden sort keys (mapping_full.json)
  2. makeindex -r -s IST     no implicit page ranges
  3. fix_ind_seealso.py      remove comma before see/seealso
  4. postprocess_frontback_ind.py  wrap leading 'via ' / 'vs. ' in \textit
  5. apply_index_display_keys.py   display-key mapping (display_key_mapping.tsv)
  6. fb07/solve_fb07.py      FB-07 page-top continuation headers (format B, empty seed)
  7. (--rebuild-pdf) xelatex -no-pdf x2 + xdvipdfmx, then re-sort the regenerated .idx

The script only writes inside the repository being built (its .idx/.ind and,
with --rebuild-pdf, the PDF/aux) plus its --work directory.  It never edits
.tex/.sty sources.

Usage (normally called from the Makefile):
    python -I tools/index/build_index.py                 # process current .idx
    python -I tools/index/build_index.py --rebuild-pdf   # + rebuild PDF with final .ind
    python -I tools/index/build_index.py --repo . --work .index_build
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def run(cmd, cwd=None, log=None, check=True):
    cmd = [str(c) for c in cmd]
    print("+", " ".join(cmd), flush=True)
    p = subprocess.run(cmd, cwd=str(cwd) if cwd else None,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    text = ""
    if p.stdout:
        text += p.stdout
    if p.stderr:
        text += ("\n" if text else "") + p.stderr
    if log:
        Path(log).parent.mkdir(parents=True, exist_ok=True)
        Path(log).write_text(text, encoding="utf-8")
    for line in (text.splitlines()[-8:] if text else []):
        print("   " + line)
    if check and p.returncode != 0:
        raise SystemExit(f"FAILED (exit {p.returncode}): {' '.join(cmd)}")
    return p


def py(script: Path, *args, cwd=None, log=None, check=True):
    # Do NOT use -I here: the repo tools import sibling modules via sys.path.
    return run([sys.executable, str(script), *args], cwd=cwd, log=log, check=check)


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    t0 = time.time()
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", default=str(HERE.parent.parent),
                    help="MunkresTopology checkout (default: repo containing tools/)")
    ap.add_argument("--tex", default="Topology_by_Munkres", help="main .tex basename")
    ap.add_argument("--ist", default=None, help="makeindex style (default <tex>.ist)")
    ap.add_argument("--work", default=None,
                    help="scratch/work dir (default <repo>/.index_build)")
    ap.add_argument("--rebuild-pdf", action="store_true",
                    help="run final xelatex -no-pdf x2 + xdvipdfmx and re-sort final .idx")
    ap.add_argument("--keep-work", action="store_true", default=True)
    ap.add_argument("--expect-ind-sha256", default=None,
                    help="optional: fail if the resulting .ind hash differs")
    args = ap.parse_args()

    repo = Path(args.repo).resolve()
    tex = args.tex
    ist = Path(args.ist) if args.ist else Path(tex + ".ist")
    if not (repo / (tex + ".tex")).exists():
        raise SystemExit(f"main tex not found: {repo / (tex + '.tex')}")
    idx = repo / (tex + ".idx")
    if not idx.exists():
        raise SystemExit(f".idx not found: {idx} (run xelatex/latexmk first)")
    work = Path(args.work).resolve() if args.work else (repo / ".index_build")
    work.mkdir(parents=True, exist_ok=True)
    logs = work / "logs"
    logs.mkdir(exist_ok=True)

    rep = {
        "repo": str(repo), "tex": tex, "ist": str(ist),
        "started": time.strftime("%Y-%m-%d %H:%M:%S"),
        "steps": {},
    }

    def snap(tag: str, name: str = None):
        f = idx if name is None else work / name
        rep["steps"][tag] = {"path": str(f), "sha256": sha256(f), "bytes": f.stat().st_size}

    # 0. preserve the raw LaTeX .idx
    shutil.copy2(idx, work / "00_latex_raw.idx")
    snap("00_latex_raw_idx", "00_latex_raw.idx")

    # 1. sort-key preprocessing
    sorted_idx = work / "01_sorted.idx"
    py(HERE / "apply_sort_keys.py", "--idx", idx, "--out", sorted_idx,
       "--mapping", HERE / "mapping_full.json", cwd=repo, log=logs / "01_sort_keys.log")
    shutil.copyfile(sorted_idx, idx)
    snap("01_sorted_idx", "01_sorted.idx")

    # 2. makeindex -r (disable implicit page-range formation)
    ind = repo / (tex + ".ind")
    if ind.exists():
        shutil.copy2(ind, work / "ind_before_makeindex.bak")
    run(["makeindex", "-r", "-s", ist.name, "-o", tex + ".ind", tex + ".idx"],
        cwd=repo, log=logs / "02_makeindex.log")
    if not ind.exists():
        raise SystemExit(f"makeindex did not produce {ind}")
    shutil.copy2(ind, work / "02_makeindex.ind")
    snap("02_makeindex_ind", "02_makeindex.ind")

    # 3. fix see/seealso comma, 4. wrap via/vs., 5. display keys
    cur = work / "03_cur.ind"
    shutil.copy2(ind, cur)
    py(HERE / "fix_ind_seealso.py", cur, cwd=work, log=logs / "03_fix_seealso.log")
    py(HERE / "postprocess_frontback_ind.py", cur, cwd=work, log=logs / "04_postprocess.log")
    py(HERE / "apply_index_display_keys.py", cur,
       "--mapping", HERE / "display_key_mapping.tsv",
       "--json-report", work / "05_display_apply.json",
       cwd=work, log=logs / "05_display_keys.log")
    # 5b. Round30 page-1 right-column fit (must precede the FB-07 probe solve)
    py(HERE / "apply_index_page1_kludge.py", cur, cwd=work, log=logs / "05b_page1_kludge.log")
    base_ind = work / "05_base.ind"
    shutil.copy2(cur, base_ind)
    snap("05_base_ind", "05_base.ind")
    try:
        disp = json.loads((work / "05_display_apply.json").read_text(encoding="utf-8"))
        rep["display_status"] = disp.get("status") or disp.get("result", {}).get("status")
    except Exception as exc:  # pragma: no cover
        rep["display_status"] = f"unreadable: {exc}"

    # 6. FB-07 fixed-point solver in a clean sandbox copy
    sandbox = work / "sandbox"
    if sandbox.exists():
        shutil.rmtree(sandbox)
    (sandbox / "fonts").mkdir(parents=True)
    src_sb = HERE / "fb07" / "sandbox"
    shutil.copy2(src_sb / "probe_index.tex", sandbox / "probe_index.tex")
    for f in (src_sb / "fonts").glob("*.otf"):
        shutil.copy2(f, sandbox / "fonts" / f.name)
    shutil.copy2(repo / "TopologyBook.sty", sandbox / "TopologyBook.sty")
    fb_out = work / "06_fb07_B.ind"
    fb_rep = work / "06_fb07_report.json"
    py(HERE / "fb07" / "solve_fb07.py", "--ind", base_ind, "--sandbox", sandbox,
       "--fmt", "B", "--seed", "empty", "--max-iter", "16",
       "--out-ind", fb_out, "--report", fb_rep,
       cwd=work, log=logs / "06_fb07_solve.log")
    if not fb_out.exists():
        raise SystemExit("FB-07 solver did not produce a candidate .ind")
    rep["fb07"] = {
        "sha256": sha256(fb_out),
        "report": str(fb_rep),
    }
    try:
        fr = json.loads(fb_rep.read_text(encoding="utf-8"))
        rep["fb07"].update({k: fr.get(k) for k in
                            ("converged", "header_count", "structure_preserved",
                             "anchors_preserved", "entries", "lines_cand")})
    except Exception:
        pass

    # 6b. Round30 last-page column balance (entry-start split near midpoint)
    final_ind = work / "06b_final_balanced.ind"
    py(HERE / "apply_index_lastpage_balance.py",
       "--base-ind", base_ind, "--candidate-ind", fb_out,
       "--pdf", sandbox / "probe_fixed.pdf", "--out", final_ind,
       "--fb07-dir", HERE / "fb07", "--report", work / "06b_balance.json",
       cwd=work, log=logs / "06b_balance.log")
    if not final_ind.exists():
        raise SystemExit("last-page balance did not produce a final .ind")
    try:
        rep["balance"] = json.loads((work / "06b_balance.json").read_text(encoding="utf-8"))
    except Exception:
        pass

    # install the final .ind
    shutil.copyfile(final_ind, ind)
    snap("06_final_ind", "06b_final_balanced.ind")

    # 7. optional final PDF rebuild with the installed .ind, then leave .idx sorted
    if args.rebuild_pdf:
        for i, tag in enumerate(("07_xelatex_no_pdf_1", "07_xelatex_no_pdf_2"), 1):
            run(["xelatex", "-no-pdf", "-synctex=1", "-interaction=nonstopmode",
                 "-shell-escape", tex + ".tex"], cwd=repo, log=logs / f"{tag}.log")
        xdv = repo / (tex + ".xdv")
        run(["xdvipdfmx", "-E", str(xdv), "-o", str(repo / (tex + ".pdf"))],
            cwd=repo, log=logs / "07_xdvipdfmx.log")
        snap("07_pdf_after_xdvipdfmx")
        final_idx = work / "07_sorted_final.idx"
        py(HERE / "apply_sort_keys.py", "--idx", idx, "--out", final_idx,
           "--mapping", HERE / "mapping_full.json",
           cwd=repo, log=logs / "07_sort_keys_final.log")
        shutil.copyfile(final_idx, idx)
        snap("07_sorted_final_idx", "07_sorted_final.idx")
        rep["idx_stable_after_pdf"] = (sha256(final_idx) == sha256(sorted_idx))

    final_ind_sha = sha256(ind)
    rep["final_ind_sha256"] = final_ind_sha
    rep["final_idx_sha256"] = sha256(idx)
    rep["elapsed_s"] = round(time.time() - t0, 1)
    (work / "index_pipeline_report.json").write_text(
        json.dumps(rep, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print("---- index pipeline summary ----")
    for k in ("00_latex_raw_idx", "01_sorted_idx", "02_makeindex_ind", "05_base_ind",
              "06_final_ind", "07_sorted_final_idx"):
        if k in rep["steps"]:
            s = rep["steps"][k]
            print(f"  {k:22s} {s['sha256']}  {s['bytes']} B")
    if "fb07" in rep:
        print(f"  fb07: headers={rep['fb07'].get('header_count')} "
              f"converged={rep['fb07'].get('converged')}")
    print(f"  final .ind {final_ind_sha}")
    print(f"  final .idx {rep['final_idx_sha256']}")
    print(f"  elapsed {rep['elapsed_s']}s; report: {work / 'index_pipeline_report.json'}")

    if args.expect_ind_sha256 and args.expect_ind_sha256.lower() != final_ind_sha.lower():
        raise SystemExit(f"final .ind sha256 {final_ind_sha} != expected {args.expect_ind_sha256}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
