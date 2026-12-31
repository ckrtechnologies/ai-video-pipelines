#!/usr/bin/env python3
"""
Zero-Dependency Terminal Progress Bar & Orchestration State Tracker.
Prints [Stage] [████░░░░] 50.0% (17/34) | Elapsed | ETA on TTY or clean lines in logs,
and writes build/progress.json for external inspection.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path


class ProgressTracker:
    def __init__(self, stage: str, total: int, progress_file: Path | None = None, width: int = 24):
        self.stage = stage
        self.total = max(1, total)
        self.progress_file = progress_file
        self.width = width
        self.start_t = time.time()
        self.is_tty = sys.stdout.isatty()

    def update(self, current: int, detail: str = "") -> None:
        elapsed = time.time() - self.start_t
        pct = min(100.0, (current / self.total) * 100.0)
        filled = int(round((pct / 100.0) * self.width))
        bar = "█" * filled + "░" * (self.width - filled)

        if current > 0:
            rate = elapsed / current
            eta_s = max(0, int(round(rate * (self.total - current))))
            eta_str = f"{eta_s // 60}m{eta_s % 60:02d}s" if eta_s >= 60 else f"{eta_s}s"
        else:
            eta_s = 0
            eta_str = "--"

        el_i = int(round(elapsed))
        el_str = f"{el_i // 60}m{el_i % 60:02d}s" if el_i >= 60 else f"{el_i}s"

        line = f"[{self.stage}] [{bar}] {pct:5.1f}% ({current}/{self.total}) | {detail} | {el_str} (ETA {eta_str})"
        if self.is_tty:
            sys.stdout.write("\r" + line.ljust(110))
            if current >= self.total:
                sys.stdout.write("\n")
            sys.stdout.flush()
        else:
            print(line, flush=True)

        if self.progress_file is not None:
            self.progress_file.parent.mkdir(parents=True, exist_ok=True)
            self.progress_file.write_text(
                json.dumps(
                    {
                        "stage": self.stage,
                        "current": current,
                        "total": self.total,
                        "pct": round(pct, 1),
                        "elapsed_sec": round(elapsed, 1),
                        "eta_sec": eta_s,
                        "detail": detail,
                    },
                    indent=2,
                )
                + "\n",
                encoding="utf-8",
            )
