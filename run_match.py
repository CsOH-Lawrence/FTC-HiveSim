"""启动 AI 比赛模式（AI vs AI，可 2×/4× 加速）。

    python run_match.py

和 run.py（HIVE 翻转沙盒）是两个入口，互不影响。
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from biobuzz_sim.gui.match_view import run_match_gui  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(run_match_gui())
