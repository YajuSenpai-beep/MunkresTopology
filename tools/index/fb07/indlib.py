# -*- coding: utf-8 -*-
"""Shared parser helpers for makeindex .ind files (Munkres project).

A logical index entry starts with ``\\item `` (L1) or ``\\subitem `` (L2), and
may continue on following line(s) when the display key or page list wraps.
Blank lines, ``\\lettergroup``, ``\\indexspace``, ``\\begin{theindex}`` and
``\\end{theindex}`` terminate the current entry.
"""
from __future__ import annotations

import re

SPLIT_RE = re.compile(r"(?:,\s*|\s+)?(?=\\hyperpage|\\hyperxindexformat)")
LEVEL_PREFIX = ("\\item", "\\subitem")


def split_entry(logical_text: str):
    """Split logical entry text into (display_part, tail_part).

    ``display_part`` still carries the leading ``\\item``/``\\subitem`` prefix.
    The tail starts at the separator before the first ``\\hyperpage`` or
    ``\\hyperxindexformat`` command (after fix_ind_seealso.py removed the
    comma before see/seealso, the separator can be a single space).
    """
    m = SPLIT_RE.search(logical_text)
    if not m:
        return logical_text, ""
    return logical_text[:m.start()].rstrip(), logical_text[m.start():]


def parse_ind(text: str):
    """Parse .ind text.

    Returns (lines, entries, meta) where:
      * lines: list of physical lines without newline
      * entries: list of dicts with keys
          start, end (1-based inclusive physical line numbers),
          level (1 or 2), prefix ('\\item'/'\\subitem'),
          display (text after prefix, before page/see tail),
          tail (page/see tail, unchanged by display-only post-processors),
          logical (normalized logical text),
          parent_index (index into entries of preceding L1 entry, or None)
      * meta: dict(lettergroups, indexspaces, begin_end_lines)
    """
    lines = text.splitlines()
    entries = []
    cur = None
    lettergroups = []
    indexspaces = []
    begin_end = []

    def flush():
        nonlocal cur
        if cur is not None:
            entries.append(cur)
            cur = None

    for i, raw in enumerate(lines, 1):
        s = raw.strip()
        if s.startswith("\\item ") or s.startswith("\\subitem "):
            flush()
            prefix = "\\item" if s.startswith("\\item ") else "\\subitem"
            disp_full, tail = split_entry(s)
            display = disp_full[len(prefix):].lstrip(" ")
            cur = dict(start=i, end=i, level=1 if prefix == "\\item" else 2,
                       prefix=prefix, display=display, tail=tail,
                       logical=s)
        elif s == "" or s.startswith("\\lettergroup") or s.startswith("\\indexspace") \
                or s.startswith("\\begin{theindex}") or s.startswith("\\end{theindex}") \
                or s.startswith("\\fbcont{") or s.startswith("\\providecommand{\\fbcont}") \
                or s.startswith("\\newcommand{\\fbcont}"):
            flush()
            if s.startswith("\\lettergroup"):
                lettergroups.append(i)
            elif s.startswith("\\indexspace"):
                indexspaces.append(i)
            elif s.startswith("\\begin{theindex}") or s.startswith("\\end{theindex}"):
                begin_end.append((i, s))
        else:
            # continuation line of the current logical entry
            if cur is not None:
                cur["end"] = i
                cur["logical"] = cur["logical"] + " " + s
    flush()

    # attach parent L1 index and refresh display/tail from complete logical text
    last_l1 = None
    for idx, e in enumerate(entries):
        disp_full, tail = split_entry(e["logical"])
        e["display"] = disp_full[len(e["prefix"]):].lstrip(" ")
        e["tail"] = tail
        if e["level"] == 1:
            last_l1 = idx
            e["parent_index"] = None
        else:
            e["parent_index"] = last_l1
    meta = dict(lettergroups=lettergroups, indexspaces=indexspaces, begin_end=begin_end)
    return lines, entries, meta


def entry_signature(e):
    """Signature of everything that a display-key-only edit must NOT change."""
    parent = None if e["parent_index"] is None else e["parent_index"]
    return (e["level"], e["prefix"], e["tail"], parent, e["end"] - e["start"] + 1)
