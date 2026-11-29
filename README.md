# BIOBUZZ HIVE Sim

用 MuJoCo 复刻 FTC 2025-26 «BIOBUZZ» 的 HIVE：往朝上的格子投花粉/花蜜，
载荷够了 HIVE 就翻过去，翻到另一侧还能继续投。

带一个 Tkinter 沙盒，拖鼠标转视角、拉滑条定投球数量、红蓝两边分开投。

![沙盒](docs/images/sandbox.png)

## 快速开始

```bash
pip install -e .
python -m biobuzz_sim
```

需要 Python 3.10+。MuJoCo 会随依赖自动装上。

## 界面

| 操作 | 效果 |
|---|---|
| 拖拽画面 | 转视角 |
| 滚轮 | 缩放 |
| 拉窗口 | 自动改变渲染分辨率（上限 2560×1600） |
| 数量滑条 | 一次投几个球（1–30） |
| 投花粉 / 投花蜜 | 投到当前选中的 HIVE |
| 清空重来 | 球归位，HIVE 回到 +30° |

底部状态栏显示两边 HIVE 的角度、格内载荷（克）和翻转阈值。

## 翻转怎么判

手册 §9.6 写的是「enough POLLEN or NECTAR」——**按重量，不按个数**。

- 花粉 24.9 g，花蜜 41.3 g（AndyMark am-5851 / am-5852）
- 阈值 = 8 × 花粉 = **199.2 g**

| 组合 | 载荷 | 翻不翻 |
|---|---|---|
| 7 花粉 | 174 g | 不翻 |
| 8 花粉 | 199 g | **翻** |
| 4 花蜜 | 165 g | 不翻 |
| 5 花蜜 | 207 g | **翻** |

想改阈值，改 `src/biobuzz_sim/config/physics_config.yaml` 里的
`tip_threshold_pollen`（等效花粉个数）就行。

## 一些细节

- CELL 碰撞盒是从视觉网格射线实测出来的，20×14×12 in，和手册 §9.6.2 对得上
- 铰链轴固定在框架销轴上（手册 §9.6.1：离地 43.95 in），翻转时零漂移
- 翻转动画 4 秒，cubic 加速（起手慢、越翻越快）
- 两格背靠背，翻到 −30° 时新朝上的那格开口依然朝外，可以继续投

## 目录

```
src/biobuzz_sim/
├── config/      physics_config.yaml + 参数（所有可调项都在这）
├── physics/     CELL 几何、MJCF 构建、MjMatch 世界
├── gui/         Tkinter 沙盒
└── assets/      场地 / HIVE 网格与碰撞数据
tests/           几何、阈值、端到端冒烟
docs/            说明与截图
```

## 测试

```bash
pip install -e ".[dev]"
pytest -q
```

---

非官方项目，和 FIRST 没有关系。场地网格是从官方 CAD 转出来的，仅用于几何还原；
规则以官方手册为准。
