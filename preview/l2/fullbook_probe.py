#!/usr/bin/env python3
"""L2.2: measure rtex on the full 596-page book.

Starts `rtex serve` for Topology_by_Munkres.tex, requests a layout, records
wall time / pages / peak RSS. Read-only: writes only to preview/build/rtex-full.
"""
from __future__ import annotations

import json
import os
import queue
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

import psutil

L2_DIR = Path(__file__).resolve().parent
PREVIEW_DIR = L2_DIR.parent
REPO = PREVIEW_DIR.parent
BUILD = Path(tempfile.gettempdir()) / "munkres-rtex-full"
MAIN = "Topology_by_Munkres.tex"


def rtex_path() -> Path:
    override = os.environ.get("RTEX")
    if override:
        return Path(override)
    appdata = os.environ.get("APPDATA")
    user_dir = (
        Path(appdata) / "Code" / "User"
        if appdata
        else Path.home() / ".config" / "Code" / "User"
    )
    base = user_dir / "globalStorage" / "henryxiaoyang.realtime-tex" / "rtex-release"
    exe_name = "rtex.exe" if os.name == "nt" else "rtex"
    try:
        version = (base / "current").read_text(encoding="utf-8").strip()
        exe = base / version / "bin" / exe_name
        if exe.exists():
            return exe
    except Exception:
        pass
    return base / "missing" / "bin" / exe_name


def tree_rss(pid: int) -> int:
    try:
        root = psutil.Process(pid)
        procs = [root] + root.children(recursive=True)
        total = 0
        for p in procs:
            try:
                total += p.memory_info().rss
            except Exception:
                pass
        return total
    except Exception:
        return 0


def main() -> int:
    BUILD.mkdir(parents=True, exist_ok=True)
    rtex = rtex_path()
    if not rtex.exists():
        print(f"rtex not found: {rtex}")
        return 2

    events: queue.Queue[dict] = queue.Queue()
    stderr: list[str] = []
    proc = subprocess.Popen(
        [
            str(rtex),
            "serve",
            "--project",
            str(REPO),
            "--main",
            MAIN,
            "--build",
            str(BUILD),
        ],
        cwd=REPO,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        bufsize=1,
    )

    def read_stdout() -> None:
        assert proc.stdout is not None
        for line in proc.stdout:
            line = line.strip()
            if not line:
                continue
            try:
                events.put(json.loads(line))
            except json.JSONDecodeError:
                print(f"[non-json] {line[:200]}")

    def read_stderr() -> None:
        assert proc.stderr is not None
        for line in proc.stderr:
            stderr.append(line.rstrip())
            if len(stderr) > 80:
                stderr.pop(0)

    threading.Thread(target=read_stdout, daemon=True).start()
    threading.Thread(target=read_stderr, daemon=True).start()

    peak = 0
    started = time.monotonic()
    layout = None
    while time.monotonic() - started < 600:
        peak = max(peak, tree_rss(proc.pid))
        try:
            msg = events.get(timeout=0.5)
        except queue.Empty:
            if proc.poll() is not None:
                break
            continue
        if msg.get("event") == "LayoutUpdate":
            layout = msg
            if msg.get("convergence", {}).get("state") == "Converged":
                break
    elapsed = time.monotonic() - started
    peak = max(peak, tree_rss(proc.pid))

    if layout is None:
        print(f"no LayoutUpdate after {elapsed:.1f}s; peak RSS {peak/1024/1024:.0f} MB")
        if stderr:
            print("--- stderr tail ---")
            print("\n".join(stderr[-20:]))
        proc.kill()
        return 1

    pages = layout.get("pages_total")
    eligible = layout.get("eligible_paragraphs", [])
    convergence = layout.get("convergence")
    wall_ms = layout.get("wall_ms")
    print(f"pages_total={pages} eligible={len(eligible)} wall_ms={wall_ms}")
    print(f"convergence={convergence}")
    print(f"elapsed={elapsed:.1f}s peak_rss={peak/1024/1024:.0f} MB")

    try:
        proc.stdin.write(json.dumps({"cmd": "quit"}) + "\n")
        proc.stdin.flush()
        proc.wait(timeout=10)
    except Exception:
        proc.kill()
    return 0


if __name__ == "__main__":
    sys.exit(main())
