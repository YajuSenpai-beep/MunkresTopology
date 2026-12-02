#!/usr/bin/env python3
"""L2.1: drive the repo-local multi-buffer session like the VS Code extension.

Sends preview/generated/preview-ch09.tex as the main file, sends the real
chapter buffer with set_document, waits for layout, then edits a paragraph.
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

L2_DIR = Path(__file__).resolve().parent
PREVIEW_DIR = L2_DIR.parent
REPO = PREVIEW_DIR.parent
PROJECT = PREVIEW_DIR
MAIN = "preview-rtex-ch09.tex"
CHAPTER = "chapters/Chapter_9_The_Fundamental_Group.tex"
PHRASE = "One of the basic problems of topology"
BUILD = Path(tempfile.gettempdir()) / "munkres-rtex-ui"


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


class Session:
    def __init__(self) -> None:
        self.events: queue.Queue[dict] = queue.Queue()
        self.stderr: list[str] = []
        self.proc = subprocess.Popen(
            [str(rtex_path()), "serve", "--project", str(PROJECT), "--main", MAIN, "--build", str(BUILD)],
            cwd=PROJECT,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
        )
        threading.Thread(target=self._stdout, daemon=True).start()
        threading.Thread(target=self._stderr, daemon=True).start()

    def _stdout(self) -> None:
        assert self.proc.stdout is not None
        for line in self.proc.stdout:
            line = line.strip()
            if not line:
                continue
            try:
                self.events.put(json.loads(line))
            except json.JSONDecodeError:
                print(f"[non-json] {line[:200]}")

    def _stderr(self) -> None:
        assert self.proc.stderr is not None
        for line in self.proc.stderr:
            self.stderr.append(line.rstrip())
            if len(self.stderr) > 80:
                self.stderr.pop(0)

    def send(self, obj: dict) -> None:
        assert self.proc.stdin is not None
        self.proc.stdin.write(json.dumps(obj) + "\n")
        self.proc.stdin.flush()

    def wait(self, pred, timeout: float, label: str):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                msg = self.events.get(timeout=min(1.0, deadline - time.monotonic()))
            except queue.Empty:
                continue
            if pred(msg):
                return msg
        raise TimeoutError(f"timed out waiting for {label}")

    def close(self) -> None:
        try:
            self.send({"cmd": "quit"})
            self.proc.wait(timeout=5)
        except Exception:
            self.proc.kill()


def main() -> int:
    chapter_text = (PROJECT / CHAPTER).read_text(encoding="utf-8")
    encoded = chapter_text.encode("utf-8")
    needle = PHRASE.encode("utf-8")
    pos = encoded.find(needle)
    if pos < 0:
        print("phrase not found")
        return 1
    insert_at = pos + len(needle)

    s = Session()
    try:
        s.send({"cmd": "set_document", "path": CHAPTER, "text": chapter_text})
        reply = s.wait(lambda m: m.get("reply") == "set_document", 60, "set_document")
        print("set_document routed:", reply.get("result", {}).get("routed"))

        layout = s.wait(lambda m: m.get("event") == "LayoutUpdate", 180, "LayoutUpdate")
        print(
            f"layout: pages={layout.get('pages_total')} "
            f"eligible={len(layout.get('eligible_paragraphs', []))} "
            f"wall_ms={layout.get('wall_ms')} convergence={layout.get('convergence')}"
        )

        s.send({"cmd": "edit", "path": CHAPTER, "start": insert_at, "end": insert_at, "text": " [RTEX]"})
        edit = s.wait(lambda m: m.get("reply") == "edit", 60, "edit")
        result = edit.get("result", {})
        print(f"edit routed: {result.get('routed')} reasons={result.get('reasons')}")

        update = s.wait(lambda m: m.get("event") == "ParagraphUpdate", 60, "ParagraphUpdate")
        timing = update.get("timing", {})
        print(f"paragraph: total_us={timing.get('total_us')} tex_us={timing.get('tex_us')}")
        return 0
    except Exception as exc:
        print(f"FAILED: {exc}")
        if s.stderr:
            print("--- stderr tail ---")
            print("\n".join(s.stderr[-15:]))
        return 1
    finally:
        s.close()


if __name__ == "__main__":
    sys.exit(main())
