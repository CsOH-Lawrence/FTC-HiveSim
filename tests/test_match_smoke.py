"""整场冒烟：短时运行 / 同 seed 确定性 / 结果自洽。"""
from __future__ import annotations

import math

import pytest

mujoco = pytest.importorskip("mujoco")

from biobuzz_sim.match.runner import MatchRunner  # noqa: E402


def test_short_match_runs_and_scores_add_up():
    r = MatchRunner(seed=11, visuals=False, field_collision=True)
    try:
        res = r.run(seconds=25.0)
    finally:
        r.close()
    assert res["phase"] in ("AUTO", "TRANSITION", "TELEOP", "FINISHED")
    for side in ("red", "blue"):
        ev_sum = sum(e["points"] for e in res["events"] if e["alliance"] == side)
        assert res[side]["score"] == ev_sum
        assert res[side]["score"] == (res[side]["auto_points"]
                                      + res[side]["teleop_points"])
        assert res[side]["tips"] * 20 <= res[side]["score"]
    # 机器人必须还在场内、姿态数值正常
    for key, rob in res["robots"].items():
        x, y, z = rob["pos"]
        assert abs(x) < 1.8 and abs(y) < 1.8
        assert 0.0 < z < 1.0
        assert not (math.isnan(x) or math.isnan(y) or math.isnan(z))
    assert 0 <= res["red"]["tips"] <= 40
    assert 0 <= res["blue"]["tips"] <= 40


def test_same_seed_same_result():
    a = MatchRunner(seed=21, visuals=False, field_collision=True)
    ra = a.run(seconds=15.0)
    a.close()
    b = MatchRunner(seed=21, visuals=False, field_collision=True)
    rb = b.run(seconds=15.0)
    b.close()
    assert ra["red"] == rb["red"]
    assert ra["blue"] == rb["blue"]
    assert ra["events"] == rb["events"]
