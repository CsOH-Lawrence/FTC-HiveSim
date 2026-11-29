"""批量跑比赛（不开窗口），不需要 pip install。

    python run_batch.py --n 20 --seed 0 --out logs/matches.jsonl
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from biobuzz_sim.match.batch import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
