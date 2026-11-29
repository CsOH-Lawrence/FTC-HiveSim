"""端到端冒烟测试：构建模型 → 投球 → 翻转。"""
from __future__ import annotations

import math

import pytest

mujoco = pytest.importorskip("mujoco")

from biobuzz_sim.physics.mj_match import MjMatch  # noqa: E402


@pytest.fixture(scope="module")
def world():
    m = MjMatch(seed=1, visuals=False, field_collision=False)
    m.build()
    yield m
    m.close()


def test_model_builds(world):
    assert world.model is not None
    assert len(world.elements) == 56          # 40 pollen + 8 + 8 nectar


def test_hinge_axis_on_frame(world):
    """铰链轴必须固定在框架销轴上（翻转时零漂移）。"""
    b = world.hive_body["red"]
    jid = mujoco.mj_name2id(world.model, mujoco.mjtObj.mjOBJ_JOINT,
                            "hive_red_hinge")
    anchors = []
    for deg in (30, 0, -30):
        world.data.qpos[world.hive_joint_q["red"]] = math.radians(deg)
        mujoco.mj_forward(world.model, world.data)
        R = world.data.xmat[b].reshape(3, 3)
        anchors.append(world.data.xpos[b] + R @ world.model.jnt_pos[jid])
    spread = max(float(((a - anchors[0]) ** 2).sum()) ** 0.5 for a in anchors)
    assert spread < 1e-6


def test_rest_pose_matches_cad(world):
    world.data.qpos[world.hive_joint_q["red"]] = math.radians(30)
    mujoco.mj_forward(world.model, world.data)
    pos = world.data.xpos[world.hive_body["red"]]
    assert pos[2] == pytest.approx(world.cfg.hive.pivot_height_m, abs=1e-4)
