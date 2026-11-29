"""回归测试：锁住已经修过的几个 bug，防止再犯。

对应 PR #1 报告的 8 条行为问题里能在 headless 环境验证的部分。
"""
from __future__ import annotations

import math

import numpy as np
import pytest

mujoco = pytest.importorskip("mujoco")

from biobuzz_sim.config import units  # noqa: E402
from biobuzz_sim.physics import cell_geometry as cg  # noqa: E402
from biobuzz_sim.physics.mj_match import MjMatch  # noqa: E402


@pytest.fixture(scope="module")
def world():
    m = MjMatch(seed=3, visuals=False, field_collision=False)
    m.build()
    yield m
    m.close()


def _load_up_cell(world, n: int, alliance: str = "red") -> None:
    """把 n 个花粉直接摆进朝上的格子，然后跑一段时间。"""
    # 用状态机当前的静止角（第一次 +30°，翻过之后是 -30°），
    # 不要把 qpos 强行掰回 +30°：状态机会在下一步把它按回 rest，球等于白装。
    world.data.qpos[world.hive_joint_q[alliance]] = world.tipping[alliance]["rest"]
    mujoco.mj_forward(world.model, world.data)

    up = world.up_cell_index(alliance)
    body = world.hive_body[alliance]
    R = world.data.xmat[body].reshape(3, 3)
    base = world.data.xpos[body]

    picks = [b for b, r in world.elements.items()
             if not r["carried"] and not r["disabled"] and r["kind"] == "POLLEN"][:n]
    for i, bid in enumerate(picks):
        local = np.array([0.0, cg.cell_center_y(up),
                          cg.FLOOR_Z + 0.05 + 0.08 * (i % 3)])
        qa = world._qpos_adr(bid)
        va = world._qvel_adr(bid)
        world.data.qpos[qa:qa + 3] = base + R @ local
        world.data.qpos[qa + 3:qa + 7] = [1, 0, 0, 0]
        world.data.qvel[va:va + 6] = 0.0
    mujoco.mj_forward(world.model, world.data)


def test_tip_counter_increments(world):
    """一次翻转只转 60°，旧实现用「累计角 // π」导致 tips 恒为 0。"""
    _load_up_cell(world, 8)
    for _ in range(int(16.0 * 240)):
        world.step(1.0 / 240.0)

    sc = world.score()
    assert sc["red"]["tips"] == 1, "8 个花粉应该正好翻转 1 次"
    assert sc["red"]["tip_points"] == 20
    assert sc["blue"]["tips"] == 0


def test_tip_counter_survives_round_trip(world):
    """翻回去再翻一次，计数要累加而不是被来回抵消。"""
    _load_up_cell(world, 8)
    for _ in range(int(16.0 * 240)):
        world.step(1.0 / 240.0)
    first = world.score()["red"]["tips"]

    _load_up_cell(world, 8)
    for _ in range(int(16.0 * 240)):
        world.step(1.0 / 240.0)

    assert world.score()["red"]["tips"] == first + 1


def test_units_masses_match_official():
    """质量要取 AndyMark 官方值，不能按实心聚乙烯球估算（会大 7 倍）。"""
    assert units.POLLEN_MASS_KG == pytest.approx(0.0249)
    assert units.NECTAR_MASS_KG == pytest.approx(0.0413)
    assert units.POLLEN_MASS_KG < 0.05, "实心球估算法会得到 0.179 kg"


def test_sandbox_time_tracks_wall_clock():
    """Sandbox.step 不能用 int(dt/timestep)，否则仿真比墙钟慢 12.5%。

    需要 OpenGL（构造 Renderer），没有就跳过。
    """
    try:
        from biobuzz_sim.gui.sandbox import Sandbox
        sb = Sandbox()
    except Exception as exc:              # noqa: BLE001
        pytest.skip(f"需要可用的 OpenGL：{exc}")

    try:
        for _ in range(300):              # 300 帧 × 1/30 s = 10 s
            sb.step(1.0 / 30.0)
        assert sb.m.data.time == pytest.approx(10.0, abs=1e-6)
    finally:
        sb.m.close()
