# BIOBUZZ HIVE Sim

基于 **MuJoCo** 的 FIRST Tech Challenge 2025-26 «BIOBUZZ» 场地仿真，
专注 HIVE 的投球、翻转与计分行为。带一个 Tkinter 实时沙盒：拖拽旋转视角、
滑条决定投放数量、可分别向红/蓝 HIVE 投花粉与花蜜。

> **非官方项目。** FIRST®、FIRST® Tech Challenge、BIOBUZZ 及相关规则与场地设计
> 归 FIRST 所有。本项目未获 FIRST 认可或背书。

![沙盒截图](docs/images/sandbox.png)

## 特性

- **真实场地几何** — 场地、框架、HIVE、CELL 均按官方 CAD 还原，
  CELL 碰撞体由视觉网格射线实测（20 × 14 × 12 in，与手册 §9.6.2 一致）
- **按载荷翻转** — 手册 §9.6：HIVE 会保持位置「until enough POLLEN or NECTAR
  are LAUNCHED into the upwards-facing CELL」。判据是格内**总质量**
  （POLLEN 24.9 g / NECTAR 41.3 g），不是球数
- **可反复翻转** — 每次翻到对称的另一侧，可再来 8 球翻回去
- **运动学翻转动画** — 4 s cubic 加速曲线（起手慢、越翻越快），
  铰链轴严格固定在框架销轴上
- **实时可视化** — 半透明磨砂 HIVE、花粉黄 / 红队花蜜红 / 蓝队花蜜蓝、
  自适应窗口、30 fps

## 安装

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
pip install -e .
```

需要 Python ≥ 3.10 与 MuJoCo 3.x/4.x。

## 运行

```bash
python -m biobuzz_sim
```

或直接跑脚本：

```bash
python src/biobuzz_sim/gui/sandbox.py
```

### 操作

| 操作 | 说明 |
|---|---|
| 拖拽画面 | 旋转视角 |
| 滚轮 | 缩放 |
| 拉伸窗口 | 自动重建渲染器（上限 2560×1600） |
| 数量滑条 | 决定一次投放多少个球（1–30） |
| 投花粉 / 投花蜜 | 向当前选中的 HIVE 投放 |
| 清空重来 | 所有球归位、HIVE 回到 +30° |

状态栏实时显示两个 HIVE 的角度、格内载荷（克）与翻转阈值。

## 翻转规则

见 [docs/HIVE_TIP_RULES.md](docs/HIVE_TIP_RULES.md)。摘要：

| 组合 | 载荷 | 是否翻转 |
|---|---|---|
| 7 POLLEN | 174.3 g | 否 |
| **8 POLLEN** | **199.2 g** | **是** |
| 4 NECTAR | 165.2 g | 否 |
| **5 NECTAR** | **206.5 g** | **是** |

阈值 = `8 × pollen_mass_kg`，在 `src/biobuzz_sim/config/physics_config.yaml`
的 `tip_threshold_pollen` 一项调整即可。

## 项目结构

```
src/biobuzz_sim/
├── config/          # physics_config.yaml + 参数 dataclass（单一数据源）
├── physics/         # CELL 几何、MJCF 构建、MjMatch 世界、导航
├── gui/             # Tkinter 实时沙盒
├── assets/          # 场地 / HIVE 网格与碰撞 JSON
└── paths.py         # 资源路径解析
tests/               # 几何 / 阈值 / 端到端冒烟测试
docs/                # 规则说明与截图
```

## 测试

```bash
pip install -e ".[dev]"
pytest -q
```

## 许可

代码 MIT（见 [LICENSE](LICENSE)）。
场地 CAD 派生的网格仅用于几何还原，版权归 FIRST / 场地方所有，
不可用于商业用途；详见 [NOTICE.md](NOTICE.md)。
