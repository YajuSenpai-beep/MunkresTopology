#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""FB-08/FB-09 post-process on generated .ind:
wrap leading 'via ' / 'vs. ' in \\textit{...} (display only; sort keys untouched).
Run after makeindex + fix_ind_seealso.py and before the final xelatex passes.
"""
import shutil
import sys
from pathlib import Path

BS = chr(92)
IND = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("Topology_by_Munkres.ind")
shutil.copy(IND, IND.with_suffix(".ind.pre_fb0809.bak"))
text = IND.read_text(encoding="utf-8")
lines = text.splitlines(keepends=True)
counts = {"via": 0, "vs.": 0}
out = []
for line in lines:
    ending = ""
    body = line
    if line.endswith("\r\n"):
        body, ending = line[:-2], "\r\n"
    elif line.endswith("\n"):
        body, ending = line[:-1], "\n"
    s = body.lstrip()
    lead_ws = body[: len(body) - len(s)]
    prefix = None
    rest = None
    for p in (BS + "subitem ", BS + "item "):
        if s.startswith(p):
            prefix = p
            rest = s[len(p):]
            break
    if prefix is not None:
        if rest.startswith("via "):
            rest = BS + "textit{via} " + rest[4:]
            counts["via"] += 1
        elif rest.startswith("vs. "):
            rest = BS + "textit{vs.} " + rest[4:]
            counts["vs."] += 1
        body = lead_ws + prefix + rest
    out.append(body + ending)
if counts != {"via": 10, "vs.": 76}:
    raise SystemExit(f"unexpected counts: {counts} (expected via=10, vs.=76)")
IND.write_text("".join(out), encoding="utf-8", newline="")
print("FB-08/09 postprocess: wrapped via", counts["via"], "and vs.", counts["vs."])
