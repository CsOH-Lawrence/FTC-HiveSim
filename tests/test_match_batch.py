"""批量汇总的纯函数测试（不跑物理）。"""
from __future__ import annotations

from biobuzz_sim.match.batch import _summarize


def _res(red, blue, winner):
    return {"red": {"score": red, "tips": red // 20, "remnant_points": 0},
            "blue": {"score": blue, "tips": blue // 20, "remnant_points": 0},
            "winner": winner}


def test_summarize_scores_and_win_rate():
    s = _summarize([_res(100, 80, "red"), _res(60, 60, "tie"),
                    _res(40, 120, "blue")])
    assert s["n"] == 3
    assert s["red_mean"] == 66.7
    assert s["blue_mean"] == 86.7
    assert s["win_rate"] == {"red": 0.333, "blue": 0.333, "tie": 0.333}
    assert s["tips_per_match"] == 7.67
