"""TU09 规则库测试：分值 / 区域 / 花所有权 / RP。"""
from __future__ import annotations

import pytest

from biobuzz_sim.match import rules
from biobuzz_sim.match.scoring import Scoreboard


def test_point_values_match_manual():
    # Table 10-2
    assert rules.POINTS["leave"] == (3, 0)
    assert rules.POINTS["park"] == (5, 5)
    assert rules.POINTS["tip"] == (20, 20)
    assert rules.POINTS["cell_remnant"] == (0, 2)
    assert rules.POINTS["flower_bottom"] == (0, 5)
    assert rules.POINTS["flower_owned"] == (0, 2)
    assert rules.POINTS["garden"] == (0, 1)
    assert rules.FOUL_MINOR == 5 and rules.FOUL_MAJOR == 20


def test_zones_follow_tape():
    # 红 LOADING 在西墙，蓝在东墙；GARDEN 在对角（红西北、蓝东南）
    x0, x1, y0, y1 = rules.LOADING_ZONE["red"]
    assert x1 < 0 and -1.2 < y0 < y1 < -0.6
    x0, x1, y0, y1 = rules.LOADING_ZONE["blue"]
    assert x0 > 0 and 0.6 < y0 < y1 < 1.2
    assert rules.robot_park((-1.64, -0.9), "red")
    assert rules.robot_park((1.64, 0.9), "blue")
    assert not rules.robot_park((1.64, 0.9), "red")
    # 红花园在西北、蓝花园在东南
    x0, x1, y0, y1 = rules.GARDEN["red"]
    assert y0 > 1.6 and x1 < 0
    x0, x1, y0, y1 = rules.GARDEN["blue"]
    assert y1 < -1.6 and x0 > 0


def test_flower_tally_owner_and_bottom():
    f = 0
    ox, oy = rules.FLOWER_OPENINGS[f]
    balls = [
        {"kind": "POLLEN", "pos": (ox, oy, 0.40)},
        {"kind": "NECTAR_red", "pos": (ox, oy, 0.35)},
        {"kind": "NECTAR_blue", "pos": (ox, oy, 0.50)},
    ]
    t = rules.tally_flower(f, balls)
    assert t.count == 3
    assert t.owner == "blue"          # 最高 NECTAR
    assert t.bottom_color == "red"    # 最低 NECTAR
    assert t.owned_points == 6        # 3 × 2
    assert t.bottom_points == 5


def test_flower_volume_is_partial_overlap():
    ox, oy = rules.FLOWER_OPENINGS[0]
    # 球心在带上沿外，但球体与 scoring volume 相交
    assert rules.ball_in_flower_volume(ox, oy, 0.62, 0, radius=0.0457)
    assert not rules.ball_in_flower_volume(ox, oy, 0.70, 0, radius=0.0457)


def test_rp_thresholds():
    rp = rules.ranking_points(16, 4, True, False)
    assert rp["swarm"] and rp["pollinator_1"] and not rp["pollinator_2"]
    assert rp["rp"] == 3 + 1 + 1
    rp = rules.ranking_points(6, 7, False, True)
    assert not rp["swarm"] and rp["pollinator_1"] and rp["pollinator_2"]
    assert rp["rp"] == 1 + 1 + 1


def test_scoreboard_phase_and_flower_events():
    sb = Scoreboard()
    sb.add_leave("red", 30.0)
    sb.add_park("red", 30.0, "AUTO")
    sb.add_park("red", 158.0, "TELEOP")
    sb.add_tip("red", 10.0, "AUTO")
    sb.add_tip("red", 100.0, "TELEOP")
    ox, oy = rules.FLOWER_OPENINGS[0]
    tally = rules.tally_flower(0, [
        {"kind": "POLLEN", "pos": (ox, oy, 0.40)},
        {"kind": "NECTAR_red", "pos": (ox, oy, 0.45)},
    ])
    sb.add_flower(tally, 158.0)
    assert sb.total("red") == 3 + 5 + 5 + 20 + 20 + 4 + 5
    s = sb.summary()["red"]
    assert s["auto_points"] == 3 + 5 + 20
    assert s["auto_tips"] == 1
    assert s["flower_points"] == 4 + 5


def test_garden_counts_only_its_zone():
    from biobuzz_sim.match import rules
    x0, x1, y0, y1 = rules.GARDEN["red"]
    cx, cy = 0.5 * (x0 + x1), 0.5 * (y0 + y1)
    balls = [{"kind": "POLLEN", "pos": (cx, cy, 0.05)}]
    assert rules.tally_garden("red", balls) == 1
    assert rules.tally_garden("blue", balls) == 0


def test_g410_major_foul_when_nectar_in_flower_early():
    from biobuzz_sim.match import rules
    from biobuzz_sim.match.runner import MatchRunner

    r = MatchRunner(seed=1, visuals=False, field_collision=True)
    try:
        w = r.world
        bid = next(b for b, rec in w.elements.items()
                   if rec["kind"] == "NECTAR_red" and not rec["carried"])
        ox, oy = rules.FLOWER_OPENINGS[0]
        qa, va = w._qpos_adr(bid), w._qvel_adr(bid)
        w.data.qpos[qa:qa + 3] = [ox, oy, 0.40]
        w.data.qpos[qa + 3:qa + 7] = [1, 0, 0, 0]
        w.data.qvel[va:va + 6] = 0
        w.elements[bid]["disabled"] = False
        w.set_ball_active(bid, True)
        import mujoco
        mujoco.mj_forward(w.model, w.data)
        r._check_fouls()
        fouls = [e for e in r.score.events if e.kind == "foul"]
        assert len(fouls) == 1 and fouls[0].alliance == "blue" and fouls[0].points == 20
        r._check_fouls()          # 同一颗球不重复判罚
        assert len([e for e in r.score.events if e.kind == "foul"]) == 1
    finally:
        r.close()


def test_policy_ignores_opponent_nectar():
    from biobuzz_sim.match.observation import BallObs, HiveObs, Observation, RobotObs
    from biobuzz_sim.match.policies import ScriptedPolicy

    robots = {"A": RobotObs("A", "red", 0, 0, 0, 0),
              "B": RobotObs("B", "red", 0, 1, 0, 0),
              "C": RobotObs("C", "blue", 1, 0, 0, 0),
              "D": RobotObs("D", "blue", 1, 1, 0, 0)}
    hives = {a: HiveObs(a, 1, 0, False, 0, (0, 0), ((0, 0), (0, 0)))
             for a in ("red", "blue")}
    obs = Observation(time=0, phase="TELEOP", remaining=100,
                      robots=robots, hives=hives,
                      balls=(BallObs(7, "NECTAR_blue", 0.1, 0.1),),
                      scores={"red": 0, "blue": 0})
    acts = ScriptedPolicy("red", None).act(obs)
    assert all(a.kind != "collect" for a in acts.values())
