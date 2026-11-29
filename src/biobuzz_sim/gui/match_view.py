"""比赛模式桌面窗口：AI vs AI，实时记分牌 / 时钟 / 相机 / 重开。

    python run_match.py

键盘（勾选「玩家接管红队」后生效）：
  W/S/A/D  让红队 A 车在场地上移动（按 0.6 m 步进给目标点）
  空格     让 A 车去红方站位投篮
  E        让 A 车去捡最近的球
  Q        停车
"""
from __future__ import annotations

import math
import sys
import time
from pathlib import Path

import mujoco
import numpy as np

try:
    from biobuzz_sim.match import MatchRunner
    from biobuzz_sim.match.actions import Action
    from biobuzz_sim.match.policies import ManualPolicy, ScriptedPolicy
except ImportError:                      # 直接跑脚本时把 src/ 加进 sys.path
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from biobuzz_sim.match import MatchRunner
    from biobuzz_sim.match.actions import Action
    from biobuzz_sim.match.policies import ManualPolicy, ScriptedPolicy

W, H = 960, 640
GUI_BG = "#14181d"
BTN_BG = "#222a33"
BTN_ON = "#2b9dff"

CAMERAS = {
    "overview": {"dist": 4.2, "azimuth": 90.0, "elevation": -52.0,
                 "look": [0.0, 0.0, 0.55]},
    "red": {"dist": 1.9, "azimuth": 200.0, "elevation": -12.0,
            "look": [-0.32, 0.4, 1.35]},
    "blue": {"dist": 1.9, "azimuth": 340.0, "elevation": -12.0,
             "look": [0.32, 0.4, 1.35]},
    "follow": {"dist": 1.6, "azimuth": 90.0, "elevation": -35.0,
               "look": [0.0, 0.0, 0.3]},
}


class MatchView:
    """渲染 + 相机（与 Tk 解耦，便于以后换成别的壳）。"""

    def __init__(self, seed: int = 7, width: int = W, height: int = H):
        self.seed = int(seed)
        self.runner = MatchRunner(seed=self.seed, visuals=True,
                                  field_collision=True)
        self.W, self.H = int(width), int(height)
        self.renderer = mujoco.Renderer(self.runner.world.model,
                                        height=self.H, width=self.W)
        self.cam_obj = mujoco.MjvCamera()
        self.cam_obj.type = mujoco.mjtCamera.mjCAMERA_FREE
        self.cam = dict(CAMERAS["overview"])
        self.cam["look"] = list(self.cam["look"])
        self.paused = False
        self.speed = 1.0
        self.camera_mode = "overview"

    # ------------------------------------------------ 重开
    def restart(self, seed: int | None = None) -> None:
        if seed is not None:
            self.seed = int(seed)
        self.runner.close()
        self.runner = MatchRunner(seed=self.seed, visuals=True,
                                  field_collision=True)
        old = self.renderer
        self.renderer = mujoco.Renderer(self.runner.world.model,
                                        height=self.H, width=self.W)
        try:
            old.close()
        except Exception:
            pass
        self.paused = False
        self.set_camera(self.camera_mode)

    # ------------------------------------------------ 相机
    def set_camera(self, mode: str) -> None:
        if mode not in CAMERAS:
            return
        self.camera_mode = mode
        self.cam = {k: (list(v) if isinstance(v, list) else v)
                    for k, v in CAMERAS[mode].items()}

    def _follow_target(self):
        w = self.runner.world
        if self.camera_mode == "follow" and "A" in w.robots:
            p = w.data.xpos[w.robots["A"].body]
            return [float(p[0]), float(p[1]), float(p[2]) + 0.15]
        return None

    def render(self):
        cam = self.cam_obj
        cam.distance = self.cam["dist"]
        cam.azimuth = self.cam["azimuth"]
        cam.elevation = self.cam["elevation"]
        look = self._follow_target() or self.cam["look"]
        cam.lookat[:] = look
        self.renderer.update_scene(self.runner.world.data, camera=cam)
        try:
            self.renderer.scene.flags[mujoco.mjtRndFlag.mjRND_CULL_FACE] = 0
        except Exception:
            pass
        return self.renderer.render()

    def resize(self, w: int, h: int) -> None:
        w, h = max(200, int(w)), max(150, int(h))
        vg = self.runner.world.model.vis.global_
        w, h = min(w, int(vg.offwidth)), min(h, int(vg.offheight))
        if (w, h) == (self.W, self.H):
            return
        try:
            new = mujoco.Renderer(self.runner.world.model, height=h, width=w)
        except Exception:
            return
        old = self.renderer
        self.renderer, self.W, self.H = new, w, h
        try:
            old.close()
        except Exception:
            pass

    def advance(self, wall_dt: float) -> None:
        if not self.paused and not self.runner.finished:
            self.runner.advance(wall_dt * self.speed)

    def close(self) -> None:
        self.runner.close()
        try:
            self.renderer.close()
        except Exception:
            pass


# ---------------------------------------------------------------- Tk
def _report_startup_error(root, exc: BaseException) -> None:
    import traceback
    from tkinter import messagebox

    traceback.print_exc()
    try:
        messagebox.showerror("比赛模式启动失败",
                             f"{type(exc).__name__}: {exc}\n\n"
                             "常见原因：缺依赖 / 显卡不支持 OpenGL。\n"
                             "依赖：pip install mujoco numpy pyyaml pillow")
    except Exception:
        print(exc)
    try:
        root.destroy()
    except Exception:
        pass


def run_match_gui(seed: int = 7) -> int:
    import tkinter as tk
    from PIL import Image, ImageTk

    root = tk.Tk()
    root.withdraw()
    try:
        view = MatchView(seed=seed)
    except BaseException as exc:          # noqa: BLE001
        _report_startup_error(root, exc)
        return 1
    root.deiconify()
    root.title("BIOBUZZ 比赛模式 · AI vs AI")
    root.configure(bg=GUI_BG)
    root.geometry(f"{W}x{H + 150}")
    root.minsize(560, 400)
    root.grid_rowconfigure(0, weight=1)
    root.grid_columnconfigure(0, weight=1)

    canvas = tk.Canvas(root, highlightthickness=0, bg="black", width=W, height=H)
    canvas.grid(row=0, column=0, sticky="nsew")
    panel = tk.Frame(root, bg=GUI_BG)
    panel.grid(row=1, column=0, sticky="ew", padx=10, pady=(4, 8))

    def mk(parent, text, cmd, primary=False, width=8):
        return tk.Button(parent, text=text, command=cmd, width=width,
                         bg=BTN_ON if primary else BTN_BG, fg="#ffffff",
                         activebackground="#1f2830", activeforeground="#ffffff",
                         relief="flat", font=("Microsoft YaHei UI", 10))

    clock_var = tk.StringVar()
    score_var = tk.StringVar()
    status_var = tk.StringVar()

    tk.Label(panel, textvariable=clock_var, font=("Consolas", 22, "bold"),
             bg=GUI_BG, fg="#ffd166").grid(row=0, column=0, sticky="w")
    tk.Label(panel, textvariable=score_var, font=("Consolas", 22, "bold"),
             bg=GUI_BG, fg="#9fe3b0").grid(row=0, column=1, padx=24, sticky="w")
    tk.Label(panel, textvariable=status_var, font=("Microsoft YaHei UI", 10),
             bg=GUI_BG, fg="#7d8894").grid(row=0, column=2, sticky="w")

    row = tk.Frame(panel, bg=GUI_BG)
    row.grid(row=1, column=0, columnspan=3, sticky="w", pady=(6, 0))

    def toggle_pause():
        view.paused = not view.paused
        btn_pause.config(text="继续" if view.paused else "暂停")

    def restart():
        view.restart()
        btn_pause.config(text="暂停")
        manual_var.set(False)
        view.runner.policies["red"] = ScriptedPolicy("red", view.runner.rng)
        manual["on"] = False

    def set_speed(s):
        view.speed = s
        for b in speed_btns:
            b.config(bg=BTN_ON if b.s == s else BTN_BG)

    def cam(mode):
        view.set_camera(mode)
        for k, b in cam_btns.items():
            b.config(bg=BTN_ON if k == mode else BTN_BG)

    btn_pause = mk(row, "暂停", toggle_pause)
    btn_pause.pack(side="left", padx=3)
    mk(row, "重开", restart).pack(side="left", padx=3)
    speed_btns = []
    for s, txt in ((1.0, "1×"), (2.0, "2×"), (4.0, "4×")):
        b = mk(row, txt, lambda s=s: set_speed(s), width=5,
               primary=(s == 1.0))
        b.s = s
        b.pack(side="left", padx=2)
        speed_btns.append(b)
    tk.Label(row, text="  ", bg=GUI_BG).pack(side="left")
    cam_btns = {}
    for mode, txt in (("overview", "全景"), ("red", "红 HIVE"),
                      ("blue", "蓝 HIVE"), ("follow", "跟随 A")):
        b = mk(row, txt, lambda m=mode: cam(m), width=8,
               primary=(mode == "overview"))
        b.pack(side="left", padx=2)
        cam_btns[mode] = b

    # ---- 玩家接管（预留）：只接管红队 A 车
    manual = {"on": False}
    manual_var = tk.BooleanVar(value=False)

    def toggle_manual():
        if manual_var.get():
            view.runner.manual = ManualPolicy(("A", "B"))
            view.runner.policies["red"] = view.runner.manual
            manual["on"] = True
        else:
            view.runner.manual = None
            view.runner.policies["red"] = ScriptedPolicy("red", view.runner.rng)
            manual["on"] = False

    tk.Checkbutton(row, text="玩家接管红队", variable=manual_var,
                   command=toggle_manual, bg=GUI_BG, fg="#9fe3b0",
                   selectcolor="#222a33", activebackground=GUI_BG,
                   font=("Microsoft YaHei UI", 10)).pack(side="left", padx=(12, 0))

    # ---- 键盘
    def move(dx, dy):
        if not manual["on"] or view.runner.manual is None:
            return
        w = view.runner.world
        p = w.data.xpos[w.robots["A"].body]
        view.runner.manual.set("A", Action("goto", target=(float(p[0] + dx),
                                                           float(p[1] + dy))))

    def key_shoot():
        if not manual["on"] or view.runner.manual is None:
            return
        obs = view.runner.obs or view.runner.observe()
        st = obs.hives["red"].stances[0]
        view.runner.manual.set("A", Action("shoot", target=st, hive="red"))

    def key_pick():
        if not manual["on"] or view.runner.manual is None:
            return
        obs = view.runner.obs or view.runner.observe()
        p = view.runner.world.data.xpos[view.runner.world.robots["A"].body]
        if obs.balls:
            b = min(obs.balls, key=lambda b: (b.x - p[0]) ** 2 + (b.y - p[1]) ** 2)
            view.runner.manual.set("A", Action("collect", ball=b.id))

    def key_idle(_=None):
        if manual["on"] and view.runner.manual is not None:
            view.runner.manual.set("A", Action("idle"))

    root.bind("<KeyPress-w>", lambda e: move(0.0, 0.6))
    root.bind("<KeyPress-s>", lambda e: move(0.0, -0.6))
    root.bind("<KeyPress-a>", lambda e: move(-0.6, 0.0))
    root.bind("<KeyPress-d>", lambda e: move(0.6, 0.0))
    root.bind("<space>", lambda e: key_shoot())
    root.bind("<KeyPress-e>", lambda e: key_pick())
    root.bind("<KeyPress-q>", key_idle)

    # ---- 相机拖拽/缩放
    drag = {"on": False, "x": 0, "y": 0}

    def on_press(e):
        drag.update(on=True, x=e.x, y=e.y)

    def on_move(e):
        if not drag["on"]:
            return
        view.cam["azimuth"] -= (e.x - drag["x"]) * 0.5
        view.cam["elevation"] = max(-89, min(10,
                                             view.cam["elevation"] + (e.y - drag["y"]) * 0.35))
        drag.update(x=e.x, y=e.y)

    def on_release(_):
        drag["on"] = False

    def on_wheel(e):
        view.cam["dist"] = max(0.6, min(8.0, view.cam["dist"] * (0.9 if e.delta > 0 else 1.1)))

    canvas.bind("<ButtonPress-1>", on_press)
    canvas.bind("<B1-Motion>", on_move)
    canvas.bind("<ButtonRelease-1>", on_release)
    canvas.bind("<MouseWheel>", on_wheel)

    # ---- 自适应窗口
    resize = {"job": None}

    def apply_resize():
        resize["job"] = None
        w, h = canvas.winfo_width(), canvas.winfo_height()
        if w > 60 and h > 60:
            view.resize(w, h)

    def schedule_resize(_=None):
        if resize["job"] is not None:
            root.after_cancel(resize["job"])
        resize["job"] = root.after(150, apply_resize)

    canvas.bind("<Configure>", schedule_resize)

    # ---- 主循环
    img_ref = {"photo": None, "item": None}
    last = time.perf_counter()
    fps = {"t": time.perf_counter(), "n": 0, "v": 0.0}
    TARGET_DT = 1.0 / 30.0

    def loop():
        nonlocal last
        now = time.perf_counter()
        dt = min(now - last, 0.1)
        last = now
        view.advance(dt)
        img = view.render()
        photo = ImageTk.PhotoImage(Image.fromarray(img))
        cw, ch = canvas.winfo_width(), canvas.winfo_height()
        ox, oy = max(0, (cw - view.W) // 2), max(0, (ch - view.H) // 2)
        if img_ref["item"] is None:
            img_ref["item"] = canvas.create_image(ox, oy, anchor="nw", image=photo)
        else:
            canvas.coords(img_ref["item"], ox, oy)
            canvas.itemconfig(img_ref["item"], image=photo)
        img_ref["photo"] = photo

        fps["n"] += 1
        if now - fps["t"] >= 0.5:
            fps["v"] = fps["n"] / (now - fps["t"])
            fps["t"], fps["n"] = now, 0

        runner = view.runner
        clock = runner.clock
        phase_cn = {"AUTO": "自动", "TRANSITION": "换场",
                    "TELEOP": "手动", "FINISHED": "结束"}[clock.phase]
        clock_var.set(f"{phase_cn}  {clock.remaining:5.1f}s")
        sc = runner.score.summary()
        score_var.set(f"红 {sc['red']['score']:3d} : {sc['blue']['score']:3d} 蓝")
        extra = (f"TIP {sc['red']['tips']} : {sc['blue']['tips']}    "
                 f"{view.W}×{view.H}  {fps['v']:.0f} fps")
        if runner.finished:
            extra = f"比赛结束  红 {sc['red']['score']} : {sc['blue']['score']} 蓝    " + extra
            if runner.final is not None:
                rr = runner.final["red"].get("rp", {}).get("rp", 0)
                bb = runner.final["blue"].get("rp", {}).get("rp", 0)
                extra += f"    RP {rr}:{bb}"
        if manual["on"]:
            extra += "    玩家：WASD 移动 / 空格投篮 / E 捡球 / Q 停车"
        status_var.set(extra)

        elapsed = time.perf_counter() - now
        root.after(max(1, int((TARGET_DT - elapsed) * 1000)), loop)

    root.after(80, loop)
    root.mainloop()
    view.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(run_match_gui())
