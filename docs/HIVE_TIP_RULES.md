# BIOBUZZ 官方手册中的 HIVE 翻转规则（TU09 摘录 + 落地）

> 来源：`TU09_text.txt`（`BIOBUZZ Competition Manual - TU09.htm` 的纯文本版）

## 1. 手册原文（§9.6 HIVE Structure）

> Each HIVE is on a pivot and can tip so that one of the CELLS is facing upwards
> at any given time. **Each HIVE is bi-stable and will hold its position until
> enough POLLEN or NECTAR are LAUNCHED into the upwards-facing CELL.**

**关键结论**：手册**没有给出具体球数**。翻转是由「向上那一格里的载荷」决定的物理现象，
不是规则阈值。判据是 **POLLEN 或 NECTAR 的载荷**，两者等价计入（按重量，不按个数）。

## 2. 手册给出的硬尺寸（§9.6.1 Frame / §9.6.2 HIVE and CELL）

| 项目 | 手册值 | 本模型 | 状态 |
|---|---|---|---|
| 铰链销轴轴线离 TILES 高度 | **43.95 in = 111.65 cm** | `bearing_z_m` = 1.1163 m | ✅ 已对齐 |
| 两 CELL 间距（内缘） | 18.8 in = 47.8 cm | 0.480 m = 18.9 in | ✅ |
| CELL 开口宽 | 20 in = 50.8 cm | 2×0.256 = 51.2 cm | ✅ |
| CELL 开口高 | 14 in = 35.6 cm | 0.257−(−0.103) = 36.0 cm | ✅ |
| CELL 深 | 12 in = 30.5 cm | 0.305 m | ✅ |
| Frame 宽 / 深 | 49.46 in × 38.95 in | `frame_corner_x` 24.73 in（半宽） | ✅ |

## 3. 计分元素（§9.8 SCORING ELEMENTS）

| | 直径 | 颜色/料号 | 质量 | 数量 |
|---|---|---|---|---|
| POLLEN | 2.8 in = 7.1 cm | 黄 `am-5851_yellow` | 24.9 g | 40 |
| NECTAR（红） | 3.6 in = 9.1 cm | 红 `am-5852_red` | 41.3 g | 8 |
| NECTAR（蓝） | 3.6 in = 9.1 cm | 蓝 `am-5852_blue` | 41.3 g | 8 |

质量来自 AndyMark 产品页（1 个 NECTAR ≈ 1.66 个 POLLEN）。
手册本身不给质量，只给料号与直径。

## 4. 翻转判定（§10.5.1 HIVE Scoring Criteria）

> The HIVE is considered TIPPED when:
> A. it moves from one stable state to the other stable state with the
>    downwards-facing CELL becoming the upwards-facing CELL, and
> B. subsequently, the damper on the HIVE that was previously not contacting
>    the frame begins to contact the frame.

即：**下格翻上来成为上格，且原本不接触框架的阻尼器开始接触框架**。
`HIVE TIP` 计 **20 分**（§10.5 计分表）。

## 5. 本模型的实现

`src/biobuzz_sim/physics/mj_match.py` → `_update_hive_tipping()`：

```python
load_kg = Σ mass(球)   # 只统计「严格在朝上那一格内」的球
if load_kg >= self.tip_mass_kg:   # 默认 0.1992 kg = 8 × 24.9 g
    开始翻转动画（+30° → −30°，4.0 s，cubic 加速曲线）
```

`tip_mass_kg` 在 `src/biobuzz_sim/config/physics_config.yaml` 里由
`tip_threshold_pollen × pollen_mass_kg` 自动推导（默认 8 × 24.9 g = 199.2 g）。

由此得到的实际阈值：

| 组合 | 载荷 | 结果 |
|---|---|---|
| 4 NECTAR | 165.2 g | 不翻 |
| **5 NECTAR** | **206.5 g** | **翻** |
| 7 POLLEN | 174.3 g | 不翻 |
| **8 POLLEN** | **199.2 g** | **翻** |
| 3N+3P | 198.6 g | 不翻（差 0.6 g） |
| 3N+5P | 248.4 g | 翻 |

> 说明：`8 个 pollen` 只是社区常用的经验参考值，**不是官方规则**。
> 手册只要求「enough POLLEN or NECTAR」，所以同载荷下 NECTAR 数量应少于 POLLEN。
> 若现场校准出不同阈值，只需改 `tip_threshold_pollen`（等效 pollen 数）一个数。

## 6. 与旧实现的差异

| 项 | 旧 | 新 |
|---|---|---|
| 判据 | 格内**球数** ≥ 8 | 格内**总质量** ≥ 199.2 g |
| NECTAR | 与 POLLEN 完全等价（1 个抵 1 个） | 1 个 NECTAR 抵 1.66 个 POLLEN |
| 铰链高度 | 1.113 m（网格实测） | 1.1163 m（手册 43.95 in） |
