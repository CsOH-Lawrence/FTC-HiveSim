"""事件计分：比分 = 事件之和，不靠最后读世界猜。

v1 只统计 HIVE（按用户确认的范围）：
  · TIP            +20 / 次
  · CELL 残留      +2 / 个（赛末朝上格里的球）
以后加花 / 花园 / RP 时，只在这里加 kind，不动比赛主循环。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List

POINTS = {
    "tip": 20,
    "cell_remnant": 2,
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

    # ---------------- 记录
    def add(self, t: float, phase: str, alliance: str, kind: str,
            points: int | None = None, detail: str = "") -> ScoreEvent:
        pts = POINTS[kind] if points is None else int(points)
        ev = ScoreEvent(float(t), str(phase), alliance, kind, pts, detail)
        self.events.append(ev)
        return ev

    def add_tip(self, alliance: str, t: float, phase: str) -> ScoreEvent:
        return self.add(t, phase, alliance, "tip", detail="HIVE TIP")

    def add_remnant(self, alliance: str, count: int, t: float, phase: str) -> ScoreEvent:
        return self.add(t, phase, alliance, "cell_remnant", points=POINTS["cell_remnant"] * count,
                        detail=f"{count} balls in up cell")

    # ---------------- 查询
    def total(self, alliance: str) -> int:
        return sum(e.points for e in self.events if e.alliance == alliance)

    def count(self, alliance: str, kind: str) -> int:
        return sum(1 for e in self.events if e.alliance == alliance and e.kind == kind)

    def summary(self) -> Dict[str, dict]:
        out: Dict[str, dict] = {}
        for alliance in ("red", "blue"):
            out[alliance] = {
                "score": self.total(alliance),
                "tips": self.count(alliance, "tip"),
                "remnant_points": sum(e.points for e in self.events
                                      if e.alliance == alliance and e.kind == "cell_remnant"),
            }
        return out

    def as_list(self) -> List[dict]:
        return [e.as_dict() for e in self.events]
