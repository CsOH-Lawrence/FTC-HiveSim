"""运维大屏仿真会话：MatchRunner + 渲染 + 人手/验收状态。"""
from __future__ import annotations

import base64
import io
import math
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import mujoco
import numpy as np
from PIL import Image

from biobuzz_sim.gui.aim_map import make_overlay
from biobuzz_sim.gui.camera import PRESET_ORDER, OrbitCam, render_rgb
from biobuzz_sim.gui.human_seats import alliance_of_key, resolve_seat
from biobuzz_sim.match.policies import ManualPolicy, ScriptedPolicy
from biobuzz_sim.match.runner import MatchRunner
from biobuzz_sim.ops.telemetry import build_telemetry

ROOT = Path(__file__).resolve().parents[3]
# 降级路径分辨率（独立 OpenGL 观赛时不建 Renderer）
# 640×400 在大屏上会被严重拉伸发糊；720p 在集显上仍可接受
RENDER_W, RENDER_H = 1280, 720
JPEG_QUALITY = 72


class MatchSession:
    def __init__(self, seed: int = 0, prefer_gl_present: bool = True):
        self.seed = int(seed)
        self.speed = 1.0
        self.paused = False
        self.mode = "ai"          # ai | java_live | java_live_teleop
        self.seat = "off"         # off | red_a | blue_c | red_ab
        self.human_on = False
        self.aim_map = False
        self.drive_key = "A"
        self.human_keys: Tuple[str, ...] = ()
        self.accept_status: Dict[str, Any] = {}
        self.java_status: Dict[str, Any] = {"state": "idle"}
        self._live_java: Optional[Dict[str, Any]] = None
        self.hist_score_diff: List[float] = []
        self.hist_tip_red: List[float] = []
        self.hist_speed_a: List[float] = []
        self._axes: Dict[str, Tuple[float, float, float]] = {}
        self._lock = threading.RLock()
        self._wall0 = time.perf_counter()
        self._last_wall = self._wall0
        self._sim_anchor = 0.0
        self._clock_run = False
        self._clock_thread: Optional[threading.Thread] = None
        self._snap_lock = threading.Lock()
        self._published: Optional[dict] = None
        self._pub_t = 0.0
        self.runner: Optional[MatchRunner] = None
        self.renderer = None
        self.orbit = OrbitCam("overview")
        self.cam_obj = mujoco.MjvCamera()
        self._last_jpeg = b""
        self._frame_i = 0
        self.prefer_gl_present = bool(prefer_gl_present)
        # 先按观赛窗路径建，避免先建 MuJoCo Renderer 抢走 OpenGL 上下文
        self.use_gl_present = bool(prefer_gl_present)
        self.rebuild()

    # ---------------------------------------------------------------- build
    def _teardown_live_java_locked(self) -> None:
        lj = self._live_java
        self._live_java = None
        if lj is None:
            return
        jm = lj.get("jm")
        if jm is not None:
            try:
                jm._driving = False
                jm._java_driving = False
                jm._collect_java()
            except Exception:  # noqa: BLE001
                pass
        bus = lj.get("bus")
        if bus is not None:
            try:
                bus.close()
            except Exception:  # noqa: BLE001
                pass
        prepared = lj.get("prepared")
        if prepared is not None:
            try:
                prepared.cleanup()
            except Exception:  # noqa: BLE001
                pass

    def _init_renderer_locked(self) -> None:
        if self.renderer is not None:
            try:
                self.renderer.close()
            except Exception:  # noqa: BLE001
                pass
            self.renderer = None
        if self.use_gl_present or self.runner is None:
            return
        try:
            self.renderer = mujoco.Renderer(
                self.runner.world.model, height=RENDER_H, width=RENDER_W)
        except Exception:  # noqa: BLE001
            self.renderer = None

    def _render_2d_fallback_jpeg(self) -> bytes:
        """无 OpenGL 驱动时的 2D 俯视降级画面，确保网页视口仍可实时看车运动。"""
        from PIL import ImageDraw

        with self._lock:
            m = self.runner
            if m is None:
                return self._last_jpeg
            w = m.world
            robots = {}
            for k, rob in w.robots.items():
                p = w.data.xpos[rob.body]
                robots[k] = (
                    float(p[0]), float(p[1]),
                    float(w.robot_yaw(k)), rob.alliance, len(rob.carried),
                )
            balls = []
            for bid, rec in w.elements.items():
                if rec.get("carried") or rec.get("disabled"):
                    continue
                body = rec.get("body")
                if body is not None:
                    bp = w.data.xpos[body]
                    balls.append((float(bp[0]), float(bp[1]), str(rec.get("kind", ""))))
            t_sim = float(m.clock.t)
            phase = str(m.clock.phase)

        img = Image.new("RGB", (640, 360), (11, 17, 24))
        d = ImageDraw.Draw(img)
        # 场地坐标 [-1.83, +1.83] m 映射到中心正方形
        cx, cy, scale = 320.0, 180.0, 86.0
        half = 1.83 * scale
        d.rectangle([cx - half, cy - half, cx + half, cy + half],
                    outline=(60, 88, 112), width=2)
        d.line([cx, cy - half, cx, cy + half], fill=(35, 50, 66), width=1)
        d.line([cx - half, cy, cx + half, cy], fill=(35, 50, 66), width=1)
        for bx, by, kind in balls:
            px, py = cx + bx * scale, cy - by * scale
            col = (240, 193, 75) if "POLLEN" in kind else (90, 210, 160)
            d.ellipse([px - 3, py - 3, px + 3, py + 3], fill=col)
        for k, (rx, ry, yaw, al, nball) in robots.items():
            px, py = cx + rx * scale, cy - ry * scale
            r = 14
            col = (255, 92, 106) if al == "red" else (78, 163, 255)
            d.rectangle([px - r, py - r, px + r, py + r],
                        fill=(24, 34, 46), outline=col, width=3)
            hx = px + math.cos(yaw) * (r + 7)
            hy = py - math.sin(yaw) * (r + 7)
            d.line([px, py, hx, hy], fill=(250, 230, 120), width=3)
            d.text((px - 4, py - 6), f"{k}", fill=(235, 242, 250))
        d.text((88, 340), f"2D Fallback (No OpenGL) | {phase} t={t_sim:.2f}s",
               fill=(139, 154, 171))
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=JPEG_QUALITY)
        self._last_jpeg = buf.getvalue()
        return self._last_jpeg

    def rebuild(self, seed: Optional[int] = None) -> None:
        running = bool(self._clock_run)
        self.stop_realtime()
        with self._lock:
            self._teardown_live_java_locked()
            if seed is not None:
                self.seed = int(seed)
            if self.runner is not None:
                try:
                    self.runner.close()
                except Exception:  # noqa: BLE001
                    pass
            self.runner = MatchRunner(
                seed=self.seed, visuals=True, field_collision=True)
            # Scripted AI both sides
            self.runner.policies["red"] = ScriptedPolicy(
                "red", self.runner.rng)
            self.runner.policies["blue"] = ScriptedPolicy(
                "blue", self.runner.rng)
            self.runner.manual = None
            self.mode = "ai"
            # GL 观赛时不建 MuJoCo Renderer（全屏卡顿主因，也会抢走 pygame 上下文）
            self._init_renderer_locked()
            self.orbit.apply_preset("overview")
            self._wall0 = time.perf_counter()
            self._last_wall = self._wall0
            self._sim_anchor = float(self.runner.clock.t)
            self.hist_score_diff.clear()
            self.hist_tip_red.clear()
            self.hist_speed_a.clear()
            self.java_status = {"state": "idle"}
            self._published = None
            self._apply_seat_locked()
        if running:
            self.start_realtime()

    def enable_gl_present(self, on: bool) -> None:
        """切换呈现后端；会重建 Renderer（开 GL 时拆掉）。"""
        on = bool(on)
        if on == self.use_gl_present:
            return
        self.use_gl_present = on
        with self._lock:
            if on:
                if self.renderer is not None:
                    try:
                        self.renderer.close()
                    except Exception:  # noqa: BLE001
                        pass
                self.renderer = None
            elif self.runner is not None and self.renderer is None:
                self.renderer = mujoco.Renderer(
                    self.runner.world.model, height=RENDER_H, width=RENDER_W)

    def pose_snapshot(self) -> Optional[dict]:
        # 已发布的快照不走物理锁，避免和 mj_step 互相等待
        if self._clock_run:
            with self._snap_lock:
                snap = self._published
            if snap is not None:
                self._follow_locked(snap)
                return snap
        with self._lock:
            m = self.runner
            if m is None:
                return None
            snap = self._decorate_snap_locked(m.world.pose_snapshot())
            self._follow_locked(snap)
            self._frame_i += 1
            if self._frame_i % 2 == 0:
                self._push_history_locked()
            return snap

    def _follow_locked(self, snap: dict) -> None:
        fk = self.orbit.follow_key
        if fk and fk in (snap.get("robots") or {}):
            p = snap["robots"][fk]["pos"]
            self.orbit.look = [float(p[0]), float(p[1]),
                               float(p[2]) + 0.15]

    def _decorate_snap_locked(self, snap: dict) -> dict:
        m = self.runner
        if m is None:
            return snap
        # 观赛窗 HUD：比分 / 阶段 / TIP 载荷（不经 Renderer）
        try:
            from biobuzz_sim.ops.telemetry import tip_load_pct
            sc = m.score.summary()
            snap["hud"] = {
                "t": float(m.clock.t),
                "phase": str(m.clock.phase),
                "remaining": float(m.clock.remaining),
                "paused": bool(self.paused),
                "speed": float(self.speed),
                "seed": int(self.seed),
                "score": {
                    "red": int(sc["red"]["score"]),
                    "blue": int(sc["blue"]["score"]),
                },
                "tips": {
                    "red": int(sc["red"]["tips"]),
                    "blue": int(sc["blue"]["tips"]),
                },
                "tip_pct": {
                    "red": float(tip_load_pct(m.world, "red")),
                    "blue": float(tip_load_pct(m.world, "blue")),
                },
                "camera": self.orbit.mode,
            }
            evs = []
            for e in list(m.score.events)[-6:]:
                evs.append({
                    "t": round(float(e.t), 1),
                    "alliance": e.alliance,
                    "kind": e.kind,
                    "points": int(e.points),
                })
            snap["hud"]["events"] = evs
        except Exception:  # noqa: BLE001
            snap["hud"] = {"t": float(snap.get("t", 0.0)), "phase": "—"}
        return snap

    def close(self) -> None:
        self.stop_realtime()
        with self._lock:
            self._teardown_live_java_locked()
            if self.runner is not None:
                try:
                    self.runner.close()
                except Exception:  # noqa: BLE001
                    pass
            self.runner = None
            self.renderer = None

    # ---------------------------------------------------------------- seat / control
    def set_seat(self, seat: str) -> None:
        with self._lock:
            self.seat = seat if seat in (
                "off", "red_a", "blue_c", "red_ab") else "off"
            self._apply_seat_locked()

    def _apply_seat_locked(self) -> None:
        m = self.runner
        if m is None:
            return
        for ex in m.executors.values():
            ex.human_locked = False
            ex.manual_intake = None
        if self.seat == "off":
            self.human_on = False
            self.human_keys = ()
            m.manual = None
            return
        keys, drive, _lab = resolve_seat(self.seat)
        self.human_keys = keys
        self.drive_key = drive
        self.human_on = True
        m.manual = ManualPolicy(keys, drive_key=drive)
        for k in keys:
            ex = m.executors.get(k)
            if ex is not None:
                ex.human_locked = True
                ex.manual_intake = False

    def set_manual_axes(self, key: str, vx: float, vy: float, wz: float) -> None:
        with self._lock:
            self._axes[key] = (float(vx), float(vy), float(wz))
            m = self.runner
            if m is None or m.manual is None:
                return
            if key not in m.manual.keys:
                return
            m.manual.set_axes(vx=vx, vy=vy, wz=wz, key=key)

    def apply_manual_drive(self, key: str, vx: float, vy: float, wz: float,
                           intake: bool = False, shoot: bool = False,
                           outtake: bool = False) -> None:
        """网页控制台：速度 + 吸球/出手/吐球。"""
        self.set_manual_axes(key, vx, vy, wz)
        with self._lock:
            m = self.runner
            if m is None:
                return
            ex = m.executors.get(str(key))
            if ex is None:
                return
            ex.manual_intake = bool(intake)
            if shoot:
                try:
                    ex.force_fire(loose_deg=50.0)
                except Exception:  # noqa: BLE001
                    pass
            if outtake:
                try:
                    ex.outtake_one()
                except Exception:  # noqa: BLE001
                    pass

    def set_speed(self, speed: float) -> None:
        with self._lock:
            self.speed = float(max(0.25, min(4.0, speed)))
            self._resync_clock()

    def set_paused(self, paused: bool) -> None:
        with self._lock:
            self.paused = bool(paused)
            if not self.paused:
                self._resync_clock()

    def toggle_pause(self) -> None:
        self.set_paused(not self.paused)

    def set_camera(self, name: str) -> None:
        with self._lock:
            self.orbit.apply_preset(name)

    def orbit_drag(self, dx: float, dy: float) -> None:
        with self._lock:
            self.orbit.orbit(dx, dy)

    def zoom(self, factor: float) -> None:
        with self._lock:
            self.orbit.zoom(factor)

    def set_aim_map(self, on: bool) -> None:
        with self._lock:
            self.aim_map = bool(on)

    def toggle_aim_map(self) -> None:
        with self._lock:
            self.aim_map = not self.aim_map

    def _resync_clock(self) -> None:
        if self.runner is None:
            return
        sp = max(self.speed, 1e-6)
        now = time.perf_counter()
        self._wall0 = now - float(self.runner.clock.t) / sp
        self._last_wall = now
        self._sim_anchor = float(self.runner.clock.t)

    def _apply_teleop_axes_locked(self) -> None:
        m = self.runner
        if m is None:
            return
        if self.human_on and m.clock.phase == "TELEOP":
            for k in self.human_keys:
                ex = m.executors.get(k)
                if ex is not None:
                    ex.human_locked = True
            for k, ax in self._axes.items():
                if m.manual is not None and k in m.manual.keys:
                    m.manual.set_axes(vx=ax[0], vy=ax[1], wz=ax[2], key=k)
        elif self.human_on and m.clock.phase != "TELEOP":
            if m.manual is not None:
                for k in self.human_keys:
                    m.manual.set_axes(0.0, 0.0, 0.0, key=k)

    # ---------------------------------------------------------------- step / render
    def tick(self, *_args, **_kwargs) -> float:
        """没有实时线程时：按墙钟 Δt 推进。线程已启动则由线程独占步进。"""
        if self._clock_run:
            return 0.0
        with self._lock:
            return self._advance_wall_locked()

    def start_realtime(self) -> None:
        """物理与画面拆开：本线程按墙钟推进，绘制只读最近快照。"""
        if self._clock_thread is not None and self._clock_thread.is_alive():
            return
        self._resync_clock()
        self._clock_run = True
        self._clock_thread = threading.Thread(
            target=self._clock_loop, name="biobuzz-physics", daemon=True)
        self._clock_thread.start()

    def stop_realtime(self) -> None:
        self._clock_run = False
        th = self._clock_thread
        self._clock_thread = None
        if th is not None and th.is_alive() and threading.current_thread() is not th:
            th.join(timeout=2.0)

    def _finish_live_java_auto_locked(self, lj: Dict[str, Any]) -> None:
        """LIVE Java AUTO 阶段结束：收尾 JVM、记录得分/日志，full 模式下交回 AI。"""
        import json as _json
        m = self.runner
        if m is None:
            return
        lj["handed_off"] = True
        jm = lj["jm"]
        bus = lj["bus"]
        jm._driving = False
        jm._java_driving = False
        jm._vx = jm._vy = jm._wz = 0.0
        jm._cmd_by_car = {}
        try:
            jm._write_state(bus, m.world, m)
        except Exception:  # noqa: BLE001
            pass
        jm._await_java_exit(timeout=2.5)
        jm._collect_java()
        out = getattr(jm, "java_stdout", "") or ""
        err = getattr(jm, "java_stderr", "") or ""
        auto = m.auto_result()
        pts = int(auto.get("auto_points") or 0)
        bd = auto.get("breakdown") or {}
        ok = ("[ERROR]" not in err) and (
            "[OK]" in out or bool(auto.get("ok")) or not err
        )
        lines = [
            f"main={lj['main_class']}  alliance={lj['alliance']}  seed={self.seed}  mode={lj['mode']}",
            f"auto_points={pts}  tips={bd.get('tips', 0)}  breakdown={_json.dumps(bd, ensure_ascii=False)}",
            f"sim={m.clock.t:.2f}s  live_viewport=true",
        ]
        if out.strip():
            lines.append("--- stdout ---\n" + out.strip()[-1200:])
        if err.strip():
            lines.append("--- stderr ---\n" + err.strip()[-1200:])
        self.java_status = {
            "state": "PASS" if ok else "FAIL",
            "ok": ok,
            "run_kind": "live",
            "which": lj["label"],
            "main_class": lj["main_class"],
            "alliance": lj["alliance"],
            "mode": lj["mode"],
            "seed": int(self.seed),
            "auto_points": pts,
            "breakdown": bd,
            "stdout": out[-2000:],
            "stderr": err[-2000:],
            "detail": "\n".join(lines),
        }
        try:
            bus.close()
        except Exception:  # noqa: BLE001
            pass
        lj["bus"] = None
        prepared = lj.get("prepared")
        if prepared is not None:
            prepared.cleanup()
            lj["prepared"] = None
        if lj["mode"] == "full" and not m.finished:
            m.policies[lj["alliance"]] = ScriptedPolicy(lj["alliance"], lj["rng"])
            self.mode = "java_live_teleop"
            self._resync_clock()
        else:
            self.mode = "java_live"
            self.paused = True
            self._live_java = None

    def _step_live_java_locked(self, behind: float) -> bool:
        """持锁推进一次 live Java 批次；返回是否 idle。"""
        m = self.runner
        lj = self._live_java
        if m is None or lj is None:
            return True
        if m.clock.phase != "AUTO" or m.finished:
            if not lj["handed_off"]:
                self._finish_live_java_auto_locked(lj)
            return True

        jm = lj["jm"]
        bus = lj["bus"]
        if not jm.java_done:
            if jm.proc is not None and jm.proc.poll() is not None:
                jm.java_done = True
                jm.java_exited = True
                jm._vx = jm._vy = jm._wz = 0.0
                jm._cmd_by_car = {}
            else:
                cmd = jm._wait_cmd(bus, lj["prev_seq"], timeout=0.02)
                if cmd is None:
                    if not lj["started_stepping"]:
                        # JVM 刚启动还没发出第一帧命令：锚回墙钟，不攒 lag
                        self._resync_clock()
                    return True
                lj["prev_seq"] = cmd["seq"]
                jm._acked_seq = cmd["seq"]
                if cmd["finished"]:
                    jm.java_done = True
                jm._apply_cmd(m.world, cmd)

        lj["started_stepping"] = True
        ts = float(m.world.model.opt.timestep)
        jm._driving = True
        try:
            for _ in range(lj["steps_per_tick"] * lj["hold_ticks"]):
                if m.finished or m.clock.phase != "AUTO":
                    break
                m.step(ts)
        finally:
            jm._driving = False
        try:
            jm._write_state(bus, m.world, m)
        except Exception:  # noqa: BLE001
            pass
        if m.clock.phase != "AUTO" or m.finished:
            if not lj["handed_off"]:
                self._finish_live_java_auto_locked(lj)
            return True
        return behind < 0.008

    def _clock_loop(self) -> None:
        # 锁只包住步进；观赛窗 draw 在锁外，所以能和物理重叠
        while self._clock_run:
            idle = True
            with self._lock:
                m = self.runner
                if m is None or self.paused or m.finished:
                    if (m is not None and self._live_java is not None
                            and not self._live_java["handed_off"]
                            and (m.finished or m.clock.phase != "AUTO")):
                        self._finish_live_java_auto_locked(self._live_java)
                    now = time.perf_counter()
                    self._last_wall = now
                    if m is not None and not m.finished:
                        sp = max(self.speed, 1e-6)
                        self._wall0 = now - float(m.clock.t) / sp
                else:
                    self._apply_teleop_axes_locked()
                    now = time.perf_counter()
                    self._last_wall = now
                    sp = max(self.speed, 1e-6)
                    behind = (now - self._wall0) * sp - float(m.clock.t)
                    if behind > 0.5:
                        self._resync_clock()
                        behind = 0.0
                    if self._live_java is not None and not self._live_java["handed_off"]:
                        if behind > 1e-4 or not self._live_java["started_stepping"]:
                            idle = self._step_live_java_locked(behind)
                    elif behind > 1e-4:
                        m.advance(float(min(behind, 0.05)))
                        idle = behind < 0.003
                    if now - self._pub_t >= 1.0 / 60.0:
                        snap = self._decorate_snap_locked(m.world.pose_snapshot())
                        with self._snap_lock:
                            self._published = snap
                        self._pub_t = now
                        self._frame_i += 1
                        if self._frame_i % 4 == 0:
                            self._push_history_locked()
            time.sleep(0.002 if idle else 0.0)

    def _advance_wall_locked(self) -> float:
        """持锁。返回推进前落后的仿真秒数。"""
        m = self.runner
        now = time.perf_counter()
        self._last_wall = now
        if m is None or m.finished or self.paused:
            return 0.0
        self._apply_teleop_axes_locked()
        sp = max(self.speed, 1e-6)
        target = (now - self._wall0) * sp
        behind = target - float(m.clock.t)
        if behind > 0.5:
            # 切窗/卡死：锚回墙钟，避免一次补几百毫秒把线程拖死
            self._resync_clock()
            return 0.0
        if behind > 1e-4:
            m.advance(float(behind))
        return float(behind)

    def _overlays_locked(self):
        m = self.runner
        if m is None:
            return None
        if not (self.aim_map or self.human_on):
            return None
        drive = self.drive_key
        keys = self.human_keys or (drive,)
        ex = m.executors.get(drive)
        arc = None
        if ex is not None and ex.robot.carried:
            try:
                arc = ex.predict_shot_arc()
            except Exception:  # noqa: BLE001
                arc = None
        if self.aim_map:
            al = alliance_of_key(drive)
            return make_overlay(m.world, al, keys, arc)
        return arc

    def render_rgb_array(self):
        """本机大屏用：返回 RGB ndarray；失败返回 None。

        锁内只快照渲染所需引用；实际 GL 渲染在锁外，避免后台 Java/验收卡帧。
        """
        with self._lock:
            m = self.runner
            if m is None or self.renderer is None:
                return None
            renderer = self.renderer
            data = m.world.data
            world = m.world
            orbit = self.orbit
            cam_obj = self.cam_obj
            overlays = self._overlays_locked()
        try:
            rgb = render_rgb(
                renderer, data, orbit,
                world=world, cam_obj=cam_obj, overlays=overlays)
        except Exception:  # noqa: BLE001
            return None
        with self._lock:
            self._frame_i += 1
            if self._frame_i % 2 == 0:
                self._push_history_locked()
        return rgb

    def render_jpeg(self) -> bytes:
        rgb = self.render_rgb_array()
        if rgb is None:
            if not self.use_gl_present and self.renderer is None:
                return self._render_2d_fallback_jpeg()
            return self._last_jpeg
        img = Image.fromarray(rgb)
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=JPEG_QUALITY, optimize=True)
        self._last_jpeg = buf.getvalue()
        return self._last_jpeg

    def _push_history_locked(self) -> None:
        m = self.runner
        if m is None:
            return
        sc = m.score.summary()
        diff = float(sc["red"]["score"] - sc["blue"]["score"])
        from biobuzz_sim.ops.telemetry import tip_load_pct
        tip = tip_load_pct(m.world, "red")
        spd = 0.0
        if "A" in m.world.robots:
            va = m.world._qvel_adr(m.world.robots["A"].body)
            spd = float(math.hypot(m.world.data.qvel[va],
                                   m.world.data.qvel[va + 1]))
        self.hist_score_diff.append(diff)
        self.hist_tip_red.append(tip)
        self.hist_speed_a.append(spd)
        if len(self.hist_score_diff) > 180:
            self.hist_score_diff = self.hist_score_diff[-180:]
            self.hist_tip_red = self.hist_tip_red[-180:]
            self.hist_speed_a = self.hist_speed_a[-180:]

    def telemetry(self) -> Dict[str, Any]:
        with self._lock:
            return build_telemetry(self)

    def frame_message(self) -> Dict[str, Any]:
        jpeg = self.render_jpeg()
        b64 = base64.b64encode(jpeg).decode("ascii") if jpeg else ""
        return {
            "type": "frame",
            "t": float(self.runner.clock.t) if self.runner else 0.0,
            "jpeg": b64,
            "w": RENDER_W,
            "h": RENDER_H,
        }

    # ---------------------------------------------------------------- accept / java
    def run_accept_async(self, key: str = "all_auto") -> None:
        def _job():
            self.accept_status[key] = {"state": "running"}
            try:
                from biobuzz_sim.accept import runners
                fn = runners.AUTO_HANDLERS.get(key)
                if fn is None:
                    self.accept_status[key] = {
                        "state": "FAIL", "detail": f"unknown {key}"}
                    return
                ok, detail = fn()
                self.accept_status[key] = {
                    "state": "PASS" if ok else "FAIL",
                    "detail": detail[-1500:],
                    "ok": ok,
                }
            except Exception as e:  # noqa: BLE001
                self.accept_status[key] = {
                    "state": "FAIL", "detail": str(e), "ok": False}

        threading.Thread(target=_job, daemon=True).start()

    def run_java_async(self, which: str = "autoshoot") -> None:
        """后台跑开环/闭环 Java AUTO，结果写入 java_status（不卡推流）。"""
        mapping = {
            "autoshoot": (
                "examples/java/AutoShoot.java",
                "examples/java/robot_config_A.yaml"),
            "pinpoint": (
                "examples/java/AutoShootPinpoint.java",
                "examples/java/robot_config_A_pinpoint.yaml"),
            "dual": (
                "examples/java/DualStarterbotAuto.java",
                "examples/java/robot_config_starterbot_AB.yaml"),
        }
        if which not in mapping:
            self.java_status = {"state": "FAIL", "detail": f"unknown {which}"}
            return

        java_rel, cfg_rel = mapping[which]

        def _job():
            self.java_status = {"state": "running", "which": which}
            try:
                from biobuzz_sim.accept.runners import run_java_auto
                ok, detail = run_java_auto(java_rel, cfg_rel)
                self.java_status = {
                    "state": "PASS" if ok else "FAIL",
                    "which": which,
                    "ok": ok,
                    "detail": detail[-1500:],
                }
            except Exception as e:  # noqa: BLE001
                self.java_status = {
                    "state": "FAIL", "which": which, "detail": str(e)}

        threading.Thread(target=_job, daemon=True).start()

    def start_live_java(
        self,
        files: List[Dict[str, Any]],
        config_text: str,
        entry_name: Optional[str] = None,
        seed: Optional[int] = None,
        mode: str = "auto_only",
        alliance: Optional[str] = None,
        hold_ticks: int = 2,
    ) -> Dict[str, Any]:
        """校验并编译用户上传的 Java 代码，然后在主 MuJoCo 视口里实时运行。"""
        from biobuzz_sim.javaauto.bus import SharedBus
        from biobuzz_sim.javaauto.runner import JavaMatch
        from biobuzz_sim.javaauto.upload import prepare_uploaded_java
        from biobuzz_sim.match.actions import Action

        norm_mode = "full" if mode == "full" else "auto_only"
        prepared = prepare_uploaded_java(
            files=files,
            config_text=config_text,
            entry_name=entry_name,
            alliance=alliance,
        )
        if not prepared.ok:
            res = prepared.to_public_dict()
            self.java_status = {
                "state": "FAIL",
                "ok": False,
                "run_kind": "live",
                "which": prepared.entry_filename or "upload",
                "main_class": prepared.main_class,
                "detail": prepared.detail,
            }
            return res

        running = bool(self._clock_run)
        self.stop_realtime()
        try:
            with self._lock:
                self._teardown_live_java_locked()
                if seed is not None:
                    self.seed = int(seed)
                if self.runner is not None:
                    try:
                        self.runner.close()
                    except Exception:  # noqa: BLE001
                        pass

                al = prepared.alliance
                opp = "blue" if al == "red" else "red"

                class _Null:
                    def act(self, obs):
                        keys = ("A", "B") if al == "red" else ("C", "D")
                        return {k: Action() for k in keys}

                rng = np.random.default_rng(self.seed)
                m = MatchRunner(
                    seed=self.seed,
                    visuals=True,
                    field_collision=True,
                    policies={al: _Null(), opp: ScriptedPolicy(opp, rng)},
                    auto_only=(norm_mode == "auto_only"),
                    auto_alliance=al,
                )
                self.runner = m
                self.runner.manual = None

                assert prepared.work_dir is not None
                assert prepared.classes_dir is not None
                assert prepared.cfg is not None
                bus_dir = prepared.work_dir / "bus"
                bus_dir.mkdir(parents=True, exist_ok=True)
                jm = JavaMatch(
                    prepared.cfg, self.seed, prepared.main_class,
                    bus_dir, prepared.classes_dir, alliance=al,
                )
                jm.attach(m.world, m)
                bus = SharedBus(bus_dir)
                bus.create()
                ts = float(m.world.model.opt.timestep)
                steps_per_tick = max(1, int(round(0.004 / ts)))
                ht = max(1, int(hold_ticks))
                jm._write_state(bus, m.world, m)
                jm._world_ref = m.world
                jm.start_java(step_ms=ts * 1000.0 * steps_per_tick * ht)

                self._init_renderer_locked()

                self.orbit.apply_preset("overview")
                self.hist_score_diff.clear()
                self.hist_tip_red.clear()
                self.hist_speed_a.clear()
                self._published = None
                self.paused = False
                self.mode = "java_live"
                self._apply_seat_locked()
                self._resync_clock()

                label = prepared.entry_filename or prepared.main_class
                self._live_java = {
                    "jm": jm,
                    "bus": bus,
                    "prepared": prepared,
                    "prev_seq": -1,
                    "steps_per_tick": steps_per_tick,
                    "hold_ticks": ht,
                    "mode": norm_mode,
                    "alliance": al,
                    "rng": rng,
                    "handed_off": False,
                    "started_stepping": False,
                    "label": label,
                    "main_class": prepared.main_class,
                }
                self.java_status = {
                    "state": "running",
                    "run_kind": "live",
                    "which": label,
                    "main_class": prepared.main_class,
                    "alliance": al,
                    "mode": norm_mode,
                    "seed": int(self.seed),
                    "detail": (
                        f"正在 3D 视口实时运行：{prepared.main_class}\n"
                        f"联盟={al}  mode={norm_mode}  seed={self.seed}"
                    ),
                }
        except Exception as exc:  # noqa: BLE001
            prepared.cleanup()
            self.java_status = {
                "state": "FAIL",
                "ok": False,
                "run_kind": "live",
                "which": prepared.entry_filename or "upload",
                "detail": f"启动实时仿真失败：{exc}",
            }
            if running:
                self.start_realtime()
            return {"ok": False, "stage": "runtime", "detail": str(exc), "issues": [str(exc)]}

        if running:
            self.start_realtime()
        out = prepared.to_public_dict()
        out.update({
            "state": "running",
            "run_kind": "live",
            "mode": norm_mode,
            "seed": int(self.seed),
        })
        return out

    def run_uploaded_java_headless(
        self,
        files: List[Dict[str, Any]],
        config_text: str,
        entry_name: Optional[str] = None,
        seed: Optional[int] = None,
        mode: str = "auto_only",
        alliance: Optional[str] = None,
    ) -> Dict[str, Any]:
        """校验并编译用户上传的 Java 代码，然后在后台无头全速评测。"""
        from biobuzz_sim.javaauto.upload import (
            prepare_uploaded_java,
            run_prepared_headless,
        )

        norm_mode = "full" if mode == "full" else "auto_only"
        use_seed = int(self.seed if seed is None else seed)
        prepared = prepare_uploaded_java(
            files=files,
            config_text=config_text,
            entry_name=entry_name,
            alliance=alliance,
        )
        if not prepared.ok:
            res = prepared.to_public_dict()
            self.java_status = {
                "state": "FAIL",
                "ok": False,
                "run_kind": "headless",
                "which": prepared.entry_filename or "upload",
                "main_class": prepared.main_class,
                "detail": prepared.detail,
            }
            return res

        label = prepared.entry_filename or prepared.main_class
        self.java_status = {
            "state": "running",
            "run_kind": "headless",
            "which": label,
            "main_class": prepared.main_class,
            "alliance": prepared.alliance,
            "mode": norm_mode,
            "seed": use_seed,
            "detail": f"后台快速评测中：{prepared.main_class}（seed={use_seed}, mode={norm_mode}）…",
        }

        def _job():
            try:
                res = run_prepared_headless(prepared, seed=use_seed, mode=norm_mode)
                self.java_status = res
            except Exception as exc:  # noqa: BLE001
                prepared.cleanup()
                self.java_status = {
                    "state": "FAIL",
                    "ok": False,
                    "run_kind": "headless",
                    "which": label,
                    "main_class": prepared.main_class,
                    "detail": f"运行异常：{exc}",
                }

        threading.Thread(target=_job, daemon=True).start()
        out = prepared.to_public_dict()
        out.update({
            "state": "running",
            "run_kind": "headless",
            "mode": norm_mode,
            "seed": use_seed,
        })
        return out
