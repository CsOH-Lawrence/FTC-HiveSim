"""事件计分（v2，按 TU09 Table 10‑2）+ RP（Table 10‑3）。

比分 = 事件之和；事件按发生阶段（AUTO / TELEOP）记账，
LEAVE / AUTO PARK 在 AUTO 结束结算，FLOWER / GARDEN / TELEOP PARK 在赛末结算。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional

from . import rules

# 兼容旧接口：平铺的 TELEOP 分值（tip/cell_remnant 与 v1 相同）
POINTS = {
    "tip": rules.POINTS["tip"][1],
    "cell_remnant": rules.POINTS["cell_remnant"][1],
    "leave": rules.POINTS["leave"][0],
    "park": rules.POINTS["park"][0],
    "flower_bottom": rules.POINTS["flower_bottom"][1],
    "flower_owned": rules.POINTS["flower_owned"][1],
    "garden": rules.POINTS["garden"][1],
    "foul_minor": rules.FOUL_MINOR,
    "foul_major": rules.FOUL_MAJOR,
}


@dataclass
class ScoreEvent:
    t: float
    phase: str
    alliance: str
    kind: str
    points: int
    detail: str = ""

    def as_dict(self) -> dict:
        return {"t": round(self.t, 3), "phase": self.phase,
                "alliance": self.alliance, "kind": self.kind,
                "points": self.points, "detail": self.detail}


@dataclass
class Scoreboard:
    events: List[ScoreEvent] = field(default_factory=list)

    # ---------------- 通用
    def add(self, t: float, phase: str, alliance: str, kind: str,
            points: Optional[int] = None, detail: str = "") -> ScoreEvent:
        pts = 0 if points is None else int(points)
        ev = ScoreEvent(float(t), str(phase), alliance, kind, pts, detail)
        self.events.append(ev)
        return ev

    # ---------------- 各项得分
    def add_tip(self, alliance: str, t: float, phase: str) -> ScoreEvent:
        pts = rules.POINTS["tip"][0] if phase == "AUTO" else rules.POINTS["tip"][1]
        return self.add(t, phase, alliance, "tip", pts, "HIVE TIP")

    def add_remnant(self, alliance: str, count: int, t: float, phase: str) -> ScoreEvent:
        pts = rules.POINTS["cell_remnant"][1] * count
        return self.add(t, phase, alliance, "cell_remnant", pts,
                        f"{count} balls in up cell")

    def add_leave(self, alliance: str, t: float) -> ScoreEvent:
        return self.add(t, "AUTO", alliance, "leave",
                        rules.POINTS["leave"][0], "left perimeter")

    def add_park(self, alliance: str, t: float, phase: str) -> ScoreEvent:
        idx = 0 if phase == "AUTO" else 1
        return self.add(t, phase, alliance, "park", rules.POINTS["park"][idx],
                        "in loading zone")

    def add_flower(self, tally: "rules.FlowerTally", t: float) -> None:
        if tally.owner is None:
            return
        self.add(t, "TELEOP", tally.owner, "flower_owned", tally.owned_points,
                 f"flower {tally.flower_idx}: {tally.count} elements")
        if tally.bottom_color is not None:
            self.add(t, "TELEOP", tally.bottom_color, "flower_bottom",
                     tally.bottom_points, f"flower {tally.flower_idx}: bottom nectar")

    def add_garden(self, alliance: str, count: int, t: float) -> ScoreEvent:
        return self.add(t, "TELEOP", alliance, "garden",
                        rules.POINTS["garden"][1] * count, f"{count} elements")

    def add_foul(self, against: str, t: float, phase: str, major: bool = True,
                 detail: str = "") -> ScoreEvent:
        pts = rules.FOUL_MAJOR if major else rules.FOUL_MINOR
        return self.add(t, phase, against, "foul", pts, detail)

    # ---------------- 查询
    def total(self, alliance: str) -> int:
        return sum(e.points for e in self.events if e.alliance == alliance)

    def count(self, alliance: str, kind: str) -> int:
        return sum(1 for e in self.events if e.alliance == alliance and e.kind == kind)

    def phase_points(self, alliance: str, phase: str) -> int:
        return sum(e.points for e in self.events
                   if e.alliance == alliance and e.phase == phase)

    def leave_park_points(self, alliance: str) -> int:
        return sum(e.points for e in self.events
                   if e.alliance == alliance and e.kind in ("leave", "park"))

    def summary(self) -> Dict[str, dict]:
        out: Dict[str, dict] = {}
        for alliance in ("red", "blue"):
            out[alliance] = {
                "score": self.total(alliance),
                "auto_points": self.phase_points(alliance, "AUTO"),
                "teleop_points": self.phase_points(alliance, "TELEOP"),
                "tips": self.count(alliance, "tip"),
                "auto_tips": sum(1 for e in self.events
                                 if e.alliance == alliance and e.kind == "tip"
                                 and e.phase == "AUTO"),
                "leave_park": self.leave_park_points(alliance),
                "remnant_points": sum(e.points for e in self.events
                                      if e.alliance == alliance
                                      and e.kind == "cell_remnant"),
                "flower_points": sum(e.points for e in self.events
                                     if e.alliance == alliance
                                     and e.kind in ("flower_owned", "flower_bottom")),
                "garden_points": sum(e.points for e in self.events
                                     if e.alliance == alliance and e.kind == "garden"),
                "fouls_gained": sum(e.points for e in self.events
                                    if e.alliance == alliance and e.kind == "foul"),
            }
        return out

    def as_list(self) -> List[dict]:
        return [e.as_dict() for e in self.events]
