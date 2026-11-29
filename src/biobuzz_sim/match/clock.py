"""比赛时钟：AUTO 30 s → 换场 8 s → TELEOP 120 s（手册 §10 / physics_config.yaml）。"""
from __future__ import annotations

from dataclasses import dataclass

AUTO = "AUTO"
TRANSITION = "TRANSITION"
TELEOP = "TELEOP"
FINISHED = "FINISHED"


@dataclass
class MatchClock:
    auto_s: float = 30.0
    transition_s: float = 8.0
    teleop_s: float = 120.0
    t: float = 0.0

    @classmethod
    def from_config(cls, match_cfg) -> "MatchClock":
        return cls(auto_s=float(match_cfg.auto_s),
                   transition_s=float(match_cfg.transition_s),
                   teleop_s=float(match_cfg.teleop_s))

    # ---------------- 基本信息
    @property
    def total_s(self) -> float:
        return self.auto_s + self.transition_s + self.teleop_s

    @property
    def remaining(self) -> float:
        return max(0.0, self.total_s - self.t)

    @property
    def phase(self) -> str:
        if self.t >= self.total_s:
            return FINISHED
        if self.t < self.auto_s:
            return AUTO
        if self.t < self.auto_s + self.transition_s:
            return TRANSITION
        return TELEOP

    @property
    def finished(self) -> bool:
        return self.t >= self.total_s

    @property
    def nectar_unlocked(self) -> bool:
        """最后 60 s NECTAR 才能进花（G410）。v1 的 HIVE 计分不受影响，供后续使用。"""
        return self.remaining <= 60.0

    # ---------------- 推进
    def update(self, dt: float) -> None:
        self.t = min(self.total_s, self.t + float(dt))

    def reset(self) -> None:
        self.t = 0.0
