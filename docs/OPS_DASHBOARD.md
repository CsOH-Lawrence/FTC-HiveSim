# 本机运维控制台（网页壳 + MuJoCo Renderer）

浏览器控制台负责座位、倍速、验收灯与遥测；**中间视口仍是降级路径的 MuJoCo Renderer**（1280×720 JPEG），不是 pygame/OpenGL 观赛窗，也不是 MuJoCo 自带 viewer。

## 启动

```powershell
cd local
python run_ops.py
python run_ops.py --seed 3
python run_ops.py --port 8766 --no-browser
python run_ops.py --tk          # 旧 Tk + OpenGL 观赛窗
```

默认打开 `http://127.0.0.1:8765/`。

## 布局

| 区域 | 内容 |
|---|---|
| **中间视口** | MuJoCo `Renderer` 离屏画面，MJPEG `/stream` 推到 `<img>` |
| 顶栏 | 阶段、时钟、seed、倍速、连接 |
| 左轨 | 暂停/重开/seed、倍速、人手座位、相机、AIM MAP、Java、验收 |
| 右轨 | 红蓝比分、TIP 载荷条、四车位姿、飞轮/对准、事件 |
| 底条 | 比分差 / 红 TIP% / A 车速 曲线；验收灯 |

拖拽视口旋转、滚轮缩放。物理在独立线程按墙钟推进；网页线程只渲最近一帧。

## 键位

| 键 | 作用 |
|---|---|
| P / Esc | 暂停 |
| 1–8 | 相机预设 |
| G | AIM MAP |
| WASD / QE | 主驾（座位非 off 且 TELEOP） |
| IJKL / UO | 副驾（红 A+B） |
| Shift · Ctrl · Space | 吸球 / 吐球 / 出手 |

## 与其它入口分工

| 入口 | 用途 |
|---|---|
| **`run_ops.py`** | 网页控制台 + Renderer 视口 |
| `run_ops.py --tk` | 旧 Tk 控制台；可再开 pygame 观赛窗 |
| `run_match.py` | 人机/观赛（比赛向 HUD） |
| `run_accept.py` | 纯命令行验收 REPL |
| `web/simulator.html` | 第三方浏览器练车，**不是**本控制台 |

## 上传自定义 Java 代码测试

在左轨 **Java AUTO** 区点击 **「上传 / 编辑 Java 测试」**，支持：

- 上传单个或多个 `.java` 文件（自动按 `package` 目录树暂存并识别主 OpMode 入口），也可直接在网页中编辑源码或载入内置示例（含 `AutoPedroDemo` 真实 Pedro Pathing 3.x 闭环示例）；
- 选择内置端口映射模板（含 `Team 38361 实车 PedroPath 映射`）、导入自定义 `.yaml/.json`，或点击 **「从代码提取」** 扫描 `hardwareMap.get(...)` 生成显式 YAML 供核对；
- **仅校验与编译**：通过 `tools/robot_config.py` + `javac -encoding UTF-8` 立即返回端口或语法报错；
- **在 3D 视口实时运行**：将上传的 Java OpMode 接入主 MuJoCo 视口实时观赛（支持暂停、0.25×–4× 倍速、视角旋转及 `full` 模式下 AUTO 结束无缝接力 TELEOP）；
- **后台快速评测**：无渲染全速跑完 30 s，直接展示 AUTO 得分明细、移动距离与 Java `stdout/stderr`。

对应 HTTP 接口：`GET /api/java/presets`、`POST /api/java/suggest-config`、`POST /api/java/validate`、`POST /api/java/run`、`POST /api/java/stop`。

## 备注

- Java AUTO / 验收项在后台线程跑，不卡视口。
- 不走 pygame `try_open_present`；OpenGL 观赛窗见 [OPS_PRESENT.md](OPS_PRESENT.md) 与 `--tk`。
