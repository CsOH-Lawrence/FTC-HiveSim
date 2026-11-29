"""策略能看到的世界（观测）。策略不直接读 MuJoCo，方便以后换到 2.5D 战术层。"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, Tuple


@dataclass(frozen=True)
class RobotObs:
    key: str
    alliance: str
    x: float
    y: float
    yaw: float
    carried: int
    carrying: Tuple[str, ...] = ()
    cooldown: float = 0.0


@dataclass(frozen=True)
class HiveObs:
    alliance: str
    up_cell: int
    load_g: float
    tipping: bool
    tips: int
    mouth_xy: Tuple[float, float]
    # 两台车各自的发射站位（已避开障碍，沿格口方向错开）
    stances: Tuple[Tuple[float, float], Tuple[float, float]]


@dataclass(frozen=True)
class FlowerObs:
    idx: int
    x: float
    y: float
    count: int = 0
    owner: str = ""


@dataclass(frozen=True)
class BallObs:
    id: int
    kind: str
    x: float
    y: float


@dataclass
class Observation:
    time: float
    phase: str
    remaining: float
    robots: Dict[str, RobotObs] = field(default_factory=dict)
    hives: Dict[str, HiveObs] = field(default_factory=dict)
    balls: Tuple[BallObs, ...] = ()
    flowers: Tuple[FlowerObs, ...] = ()
    scores: Dict[str, int] = field(default_factory=dict)

    def my_robots(self, alliance: str):
        return [r for r in self.robots.values() if r.alliance == alliance]
