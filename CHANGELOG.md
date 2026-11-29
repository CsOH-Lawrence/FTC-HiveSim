# Changelog

## v0.2.0 — 2026-11-29

### 新增
- **AI 比赛模式**：红 A/B vs 蓝 C/D，4 台简化底盘，AUTO 30 s → 换场 8 s → TELEOP 120 s。
- **完整计分**（TU09 Table 10‑2 / 10‑3）：LEAVE、PARK、HIVE TIP、CELL 残留、
  FLOWER（所有权 / 底部 NECTAR）、GARDEN、SWARM / POLLINATOR 1/2 / 胜负 RP。
- `run_match.py`：比赛窗口（时钟、比分、TIP、1×/2×/4×、相机、玩家接管红队）。
- `run_batch.py`：headless 批量，JSONL 输出 + 胜率 / 均分 / RP 汇总。
- `docs/MATCH.md`：实现说明、实测数据、参数表与设计取舍。

### 物理
- 4 台机器人复活（`with_robots=True`）：轮速伺服驱动、转向/前进控制。
- 车-车、车-球真实碰撞；18 in 围挡 + 低底盘，实测撞球时车体只抬 0.2 mm。
- 占用图改用体素碰撞并按高度过滤；跳过体素里的错位 perimeter「幽灵墙」。

### 规则 / AI
- 红蓝场地按 CAD 胶带 180° 旋转对称修正（红 LOADING 西南、蓝东北）。
- T−60 前不捡 NECTAR、不投 HIVE；T−60 后每基花放 1 个 NECTAR 抢所有权。
- 最后 12 s 多余 POLLEN 放自家 GARDEN；最后 10 s 回 LOADING ZONE 停车。
- G408（不 CONTROL 对手 NECTAR）与 G410（T−60 前 NECTAR 入花 → MAJOR +20）检测。

### 测试 / 数据
- `pytest -q` → 38 passed。
- 8 场批量：红均 100.8 / 蓝均 106.2，7.0 TIP/场，RP 4.12/场，胜率 50/50。
- headless 整场约 27–41 s；GUI 960×640 约 49.8 fps。

### 已知限制
- 花/花园为运动学放置，不是真实机构推球。
- 自动判罚只有 G408 / G410；其余 G4xx 未实现。
- 初始 5 个 NECTAR 在场内（手册中属于场外 ALLIANCE AREA）。
