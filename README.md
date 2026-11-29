# BIOBUZZ HIVE Sim

FTC 2025-26 赛季 «BIOBUZZ» 的 HIVE 仿真程序。

**作者**：FTC 38361

## 这是什么

一个能玩的 HIVE 模拟器。往朝上的格子里投花粉和花蜜，攒够了 HIVE 就会翻过去，
翻到另一边还能继续投。

![BIOBUZZ HIVE Sim 运行截图](docs/images/screenshot.png)

## 怎么用

**Windows 下双击 `run.py`**，或者在仓库文件夹里打开命令行：

```bash
python run.py
```

第一次跑之前装依赖：

```bash
pip install mujoco numpy pyyaml pillow
```

装成包以后也可以用命令启动（推荐，顺便能用上测试和 lint）：

```bash
pip install -e ".[dev]"
biobuzz-sim          # 或者 python -m biobuzz_sim
```

### 环境要求

| 项目 | 要求 |
|---|---|
| Python | 3.10+ |
| MuJoCo | 3.x / 4.x（`mujoco>=3.0,<5`） |
| 显卡 | **需要可用的 OpenGL 3.1+**；虚拟机、远程桌面、老驱动下 3D 画面起不来 |

如果启动失败，程序会弹窗说明原因（依赖没装 / 没有 OpenGL），不再只丢一串 traceback。

### 打开的窗口

- **左边黑框**：3D 画面。按住左键拖动转视角，滚轮缩放。
- **红色 HIVE / 蓝色 HIVE**：点一下切换你要投哪一边。
- **数量滑条 / 预设按钮 1·4·7·8·10**：一次投几个球。
- **投花粉 / 投花蜜**：把球投进当前选中那边的格子。
- **清空重来**：所有球回原位，HIVE 回正。
- **暂停 / 1× 0.5× 0.1×**：暂停物理、慢放观察翻转过程。
- 底部绿字：两边的角度、格子里有多少克球、翻了几次、还剩几个球、帧率。

窗口可以随便拉大，画面会跟着变清晰。

## 开发

```bash
pip install -e ".[dev]"
pytest -q          # 26 个测试，headless，不需要 OpenGL
ruff check src tests run.py
```

目录结构：

```
src/biobuzz_sim/
  physics/mj_match.py     MuJoCo 世界：场地、HIVE、56 个球、翻转状态机、计分
  physics/cell_geometry.py CELL 碰撞盒（唯一来源，mj_match 与测试共用）
  physics/mj_scene.py     把 CAD 导出的 OBJ 装进 MJCF（纯视觉）
  physics/nav.py          占用栅格 + A*（机器人已停用，当前不被调用）
  physics/robot_model.py  精细机器人 MJCF（同上，存量代码）
  config/                 physics_config.yaml + 参数加载
  gui/sandbox.py          Tkinter 界面 + 实时渲染循环
assets/field/             CAD 导出的场地/HIVE 网格与碰撞数据
```

## 历史版本

### v0.1.1
- 修复：预设按钮（1/4/7/8/10）只移动滑条、不改实际投放数量
  （`tk.Scale.set()` 不触发 `command`）
- 修复：`score()` 的翻转次数永远是 0 —— 一次翻转只有 60°，按「累计转角 // π」
  计数永远到不了 π；改为状态机计数，读数栏也显示翻转次数
- 修复：每帧 `int(dt / timestep)` 截断少算一个子步，仿真比墙钟慢 12%
  （实测 14 s 墙钟只推进 12.3 s）；改成累计余数，长跑不漂移
- 修复：启动失败（缺依赖 / 无 OpenGL）时静默退出 → 现在弹窗说明原因
- 修复：`collision_parts.json` 的四元数是 xyzw，原来按 wxyz 解包（朝向全错）；
  `wheel_contacts` 找的 geom 名字不存在
- 新增：CI（ruff + pytest，Windows × Python 3.10/3.11/3.12）、
  19 个回归测试、`pyproject` 的 ruff/pytest 配置
- 文档：`sandbox.py` / `mj_match.py` 的文件头不再声称「翻转由刚体动力学产生」
  （实际是状态机动画），并标明机器人模块当前停用

### v0.1.0
- 第一个能用的版本
- 红蓝两个 HIVE，各自独立翻转，可以反复翻
- 花粉（黄）和花蜜（红/蓝）分开投
- 载荷按重量算：8 个花粉或 5 个花蜜触发翻转
