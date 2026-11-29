"""翻转计分回归测试：上格载荷达阈值 → 翻一次 → 计 1 次翻转（可以反复翻）。"""
from __future__ import annotations

import pytest

mujoco = pytest.importorskip("mujoco")

from biobuzz_sim.physics.mj_match import MjMatch  # noqa: E402

TINY_LOAD_KG = 1e-3        # 1 g：比阈值判定用的空载（0 g）大，比任何一颗球小


def _park_all(m: MjMatch) -> None:
    """所有球挪出场并关碰撞，让测试只看到自己摆的那一颗。"""
    for i, bid in enumerate(m.elements):
        rec = m.elements[bid]
        rec["carried"] = True
        rec["disabled"] = True
        qa, va = m._qpos_adr(bid), m._qvel_adr(bid)
        m.data.qpos[qa:qa + 3] = [-3.0 + 0.2 * (i % 8), -3.0 + 0.2 * (i // 8), 2.0]
        m.data.qpos[qa + 3:qa + 7] = [1.0, 0.0, 0.0, 0.0]
        m.data.qvel[va:va + 6] = 0.0
        m.set_ball_active(bid, False)
    mujoco.mj_forward(m.model, m.data)


@pytest.fixture()
def world():
    """干净世界：默认布局里有 6 颗 nectar 一开始就躺在两侧格子里，必须先清场。"""
    m = MjMatch(seed=3, visuals=False, field_collision=False)
    m.build()
    _park_all(m)
    yield m
    m.close()


def _put_ball_in_up_cell(m: MjMatch, alliance: str = "red") -> int:
    """清场后把一颗球直接放进朝上格的中心（不靠投掷，只验证计数）。"""
    _park_all(m)
    bid = next(iter(m.elements))
    rec = m.elements[bid]
    rec["carried"] = False
    rec["disabled"] = False
    m.set_ball_active(bid, True)
    up = m.up_cell_index(alliance)
    center = m._cell_world_centers(alliance)[up]
    qa, va = m._qpos_adr(bid), m._qvel_adr(bid)
    m.data.qpos[qa:qa + 3] = center
    m.data.qpos[qa + 3:qa + 7] = [1.0, 0.0, 0.0, 0.0]
    m.data.qvel[va:va + 6] = 0.0
    mujoco.mj_forward(m.model, m.data)
    return bid


def _run(m: MjMatch, seconds: float, dt: float = 1.0 / 60.0) -> None:
    for _ in range(int(seconds / dt)):
        m.step(dt)


def test_single_tip_counts_once(world):
    m = world
    m.tip_mass_kg = TINY_LOAD_KG          # 一颗球就翻；判断「翻了几次」而已
    _put_ball_in_up_cell(m)
    assert m.score()["red"]["tips"] == 0
    _run(m, m.tipping_duration + 2.0)
    assert m.score()["red"]["tips"] == 1    # 修复前这里恒为 0
    assert m.score()["red"]["tip_points"] == 20
    assert m._hive_angle("red") == pytest.approx(-m.cfg.hive.stop_angle_rad, abs=1e-3)


def test_tips_accumulate_over_repeated_flips(world):
    """翻到另一侧后，另一侧（此时朝上）再装球 → 再翻一次。"""
    m = world
    m.tip_mass_kg = TINY_LOAD_KG
    for expected in (1, 2, 3):
        _put_ball_in_up_cell(m)
        _run(m, m.tipping_duration + 2.0)
        assert m.score()["red"]["tips"] == expected


def test_blue_counts_independently(world):
    m = world
    m.tip_mass_kg = TINY_LOAD_KG
    _put_ball_in_up_cell(m, "blue")
    _run(m, m.tipping_duration + 2.0)
    assert m.score()["blue"]["tips"] == 1
    assert m.score()["red"]["tips"] == 0


def test_no_tip_below_threshold(world):
    m = world
    _put_ball_in_up_cell(m)                 # 一颗 24.9 g，默认阈值 199.2 g
    _run(m, m.tipping_duration + 1.0)
    assert m.score()["red"]["tips"] == 0
    assert m._hive_angle("red") == pytest.approx(m.cfg.hive.stop_angle_rad, abs=1e-3)


def test_zero_threshold_would_self_tip(world):
    """阈值配成 0 时空载也满足 ``load >= -1e-9``：记住这个坑，别把阈值设成 0。"""
    m = world
    m.tip_mass_kg = 0.0
    _run(m, m.tipping_duration + 1.0)
    assert m.score()["red"]["tips"] >= 1
