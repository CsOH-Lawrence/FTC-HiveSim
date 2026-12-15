"""用户上传 FTC Java 代码的校验、编译、配置建议与无头/实时运行准备。

供网页运维台（``ops/server.py`` + ``ops/session.py``）与测试共用：
- 安全暂存单文件或多文件 ``.java``（按 ``package`` 声明自动落目录树）；
- 缓存 ``java_shim`` 编译产物（修改 shim 时自动失效），加速二次编译；
- 复用 ``tools/robot_config.py`` 做端口表校验与 Java 源码交叉检查；
- 提供「从代码提取端口配置」辅助（生成显式 YAML 供用户确认，不做静默猜测）。
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

ROOT = Path(__file__).resolve().parents[3]
SHIM_SRC = ROOT / "java_shim" / "src"
EXAMPLES_JAVA_DIR = ROOT / "examples" / "java"

MAX_FILES = 32
MAX_FILE_BYTES = 512 * 1024
MAX_TOTAL_BYTES = 2 * 1024 * 1024

_SHIM_CACHE_LOCK = threading.Lock()
_SHIM_CACHE_KEY: Optional[str] = None
_SHIM_CACHE_DIR: Optional[Path] = None

_BUILTIN_CONFIG_PRESETS: Tuple[Tuple[str, str, str], ...] = (
    ("robot_config_A", "红 A 基础（四驱+吸球+发射+IMU）", "robot_config_A.yaml"),
    ("robot_config_A_pinpoint", "红 A + Pinpoint 闭环", "robot_config_A_pinpoint.yaml"),
    ("robot_config_38361_pedro", "Team 38361 实车 PedroPath 映射", "robot_config_38361_pedro.yaml"),
    ("robot_config_AB", "红 A+B 双车", "robot_config_AB.yaml"),
    ("robot_config_starterbot_A", "StarterBot 红 A", "robot_config_starterbot_A.yaml"),
    ("robot_config_starterbot_AB", "StarterBot 红 A+B", "robot_config_starterbot_AB.yaml"),
)

_BUILTIN_JAVA_EXAMPLES: Tuple[Tuple[str, str, str, str], ...] = (
    ("AutoShoot", "AutoShoot（单车开环投篮）", "AutoShoot.java", "robot_config_A"),
    ("AutoPedroDemo", "AutoPedroDemo（Pedro 3.x 路径跟随）", "AutoPedroDemo.java", "robot_config_A_pinpoint"),
    ("AutoShootPinpoint", "AutoShootPinpoint（Pinpoint 闭环）", "AutoShootPinpoint.java", "robot_config_A_pinpoint"),
    ("DualShoot", "DualShoot（A+B 双车协同）", "DualShoot.java", "robot_config_AB"),
    ("DriveBack", "DriveBack（最小起步示例）", "DriveBack.java", "robot_config_A"),
    ("AutoPark", "AutoPark（离开+停车）", "AutoPark.java", "robot_config_A"),
    ("SimpleDrive", "SimpleDrive（直行基础）", "SimpleDrive.java", "robot_config_A"),
)


def _import_robot_config():
    tools_dir = str(ROOT / "tools")
    if tools_dir not in sys.path:
        sys.path.insert(0, tools_dir)
    import robot_config  # type: ignore[import-not-found]
    return robot_config


def _strip_comments(text: str) -> str:
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    text = re.sub(r"//[^\n]*", "", text)
    return text


def _extract_package(code: str) -> str:
    clean = _strip_comments(code)
    m = re.search(r"^\s*package\s+([\w.]+)\s*;", clean, re.M)
    return m.group(1) if m else ""


def _extract_class_name(code: str, fallback_stem: str) -> str:
    clean = _strip_comments(code)
    m = re.search(r"\b(?:public\s+)?(?:final\s+)?class\s+(\w+)", clean)
    return m.group(1) if m else fallback_stem


def _is_opmode_candidate(code: str) -> int:
    """给候选入口打分：越高越可能是主 OpMode。"""
    clean = _strip_comments(code)
    score = 0
    if re.search(r"@\s*Autonomous\b", clean):
        score += 10
    if re.search(r"@\s*TeleOp\b", clean):
        score += 6
    if re.search(r"\bextends\s+LinearOpMode\b", clean):
        score += 5
    elif re.search(r"\bextends\s+OpMode\b", clean):
        score += 4
    if re.search(r"\babstract\s+class\b", clean):
        score -= 20
    return score


def detect_alliance(cfg: dict) -> str:
    """从端口映射自动识别联盟（C/D 车 → blue，否则 red）。"""
    from biobuzz_sim.javaauto.runner import car_key_from_sim
    for section in ("motors", "servos", "sensors"):
        for spec in (cfg.get(section) or {}).values():
            if not isinstance(spec, dict):
                continue
            car = car_key_from_sim(str(spec.get("sim", "")))
            if car in ("C", "D"):
                return "blue"
            if car in ("A", "B"):
                return "red"
    return "red"


def list_presets() -> Dict[str, Any]:
    """列出内置配置模板、Java 示例与 JDK 状态。"""
    from biobuzz_sim.javaauto.env import find_jdk

    jdk = find_jdk()
    configs: List[Dict[str, str]] = []
    for pid, label, fname in _BUILTIN_CONFIG_PRESETS:
        p = EXAMPLES_JAVA_DIR / fname
        if p.is_file():
            configs.append({
                "id": pid,
                "label": label,
                "filename": fname,
                "content": p.read_text(encoding="utf-8"),
            })

    examples: List[Dict[str, str]] = []
    for eid, label, fname, default_cfg in _BUILTIN_JAVA_EXAMPLES:
        p = EXAMPLES_JAVA_DIR / fname
        if p.is_file():
            examples.append({
                "id": eid,
                "label": label,
                "filename": fname,
                "default_config": default_cfg,
                "content": p.read_text(encoding="utf-8"),
            })

    return {
        "jdk_ok": jdk is not None,
        "jdk_path": str(jdk) if jdk is not None else "",
        "configs": configs,
        "examples": examples,
    }


def _safe_java_filename(raw_name: str) -> str:
    """校验上传文件名：仅允许合法 .java 文件名，禁止路径穿越与绝对路径。"""
    raw = (raw_name or "").replace("\\", "/").strip()
    if not raw or raw.startswith("/") or ":" in raw:
        raise ValueError(f"非法文件名：{raw_name!r}")
    parts = raw.split("/")
    if any(p in ("", ".", "..") for p in parts):
        raise ValueError(f"非法路径（禁止目录穿越）：{raw_name!r}")
    name = parts[-1]
    if not name.lower().endswith(".java"):
        raise ValueError(f"仅支持 .java 源文件：{name!r}")
    if not re.match(r"^[A-Za-z_][A-Za-z0-9_]*\.java$", name):
        raise ValueError(f"Java 文件名不合法（需为合法类标识符）：{name!r}")
    return name


def _normalize_files(files: Sequence[Dict[str, Any]]) -> List[Tuple[str, str]]:
    if not files:
        raise ValueError("请至少上传或输入一个 .java 文件")
    if len(files) > MAX_FILES:
        raise ValueError(f"单次最多上传 {MAX_FILES} 个 .java 文件")
    out: List[Tuple[str, str]] = []
    seen = set()
    total = 0
    for item in files:
        if not isinstance(item, dict):
            raise ValueError("files 元素必须是 {name, content} 对象")
        fname = _safe_java_filename(str(item.get("name", "")))
        content = item.get("content")
        if not isinstance(content, str) or not content.strip():
            raise ValueError(f"文件内容为空：{fname}")
        size = len(content.encode("utf-8"))
        if size > MAX_FILE_BYTES:
            raise ValueError(f"文件过大（>{MAX_FILE_BYTES // 1024} KB）：{fname}")
        total += size
        if total > MAX_TOTAL_BYTES:
            raise ValueError(f"上传代码总大小超过限制（>{MAX_TOTAL_BYTES // 1024} KB）")
        key = fname.lower()
        if key in seen:
            raise ValueError(f"存在重名文件：{fname}")
        seen.add(key)
        out.append((fname, content))
    return out


def suggest_config_from_java(
    files: Sequence[Dict[str, Any]],
    alliance: str = "red",
) -> Dict[str, Any]:
    """扫描上传 Java 源码里的 hardwareMap.get(...)，生成显式 YAML 模板供用户核对。"""
    rc = _import_robot_config()
    norm_files = _normalize_files(files)
    car = "C" if alliance == "blue" else "A"

    found: Dict[str, List[str]] = {}
    for _fname, code in norm_files:
        clean = _strip_comments(code)
        matches = rc._HM_RE.findall(clean)
        if not matches:
            matches = rc._HM_RE_ALT.findall(clean)
        for cls, name in matches:
            found.setdefault(name, []).append(rc._short_class(cls))

    motors: Dict[str, Dict[str, Any]] = {}
    servos: Dict[str, Dict[str, Any]] = {}
    sensors: Dict[str, Dict[str, Any]] = {}
    used_ports = set()
    unmapped: List[str] = []

    def _pick(port: str) -> Optional[str]:
        if port not in used_ports:
            used_ports.add(port)
            return port
        return None

    drive_fallback = [f"m_{car}0", f"m_{car}1", f"m_{car}2", f"m_{car}3"]
    intake_fallback = [f"m_{car}_intake", f"m_{car}_intake2"]
    launch_fallback = [f"m_{car}_launch0", f"m_{car}_launch1"]
    servo_fallback = [
        f"servo_{car}_hood",
        f"servo_{car}_claw",
        f"servo_{car}_aux0",
        f"servo_{car}_aux1",
        f"servo_{car}_aux2",
        f"servo_{car}_aux3",
    ]

    def _first_free(cands: Sequence[str]) -> Optional[str]:
        for c in cands:
            if c not in used_ports:
                used_ports.add(c)
                return c
        return None

    for name, classes in sorted(found.items()):
        low = name.lower()
        section = None
        for cls in classes:
            sec = rc._CLASS_TO_SECTION.get(cls)
            if sec:
                section = sec
                break

        if section == "motors":
            sim: Optional[str] = None
            kind = "drive"
            if any(k in low for k in ("shoot", "launch", "fly")):
                kind = "launch"
                sim = _first_free(launch_fallback)
            elif any(k in low for k in ("intake", "feed", "collect", "transfer")):
                kind = "intake"
                sim = _first_free(intake_fallback)
            elif ("left" in low or low.startswith("lf") or low.startswith("fl")) and any(
                k in low for k in ("front", "f")
            ) and not any(k in low for k in ("back", "rear", "b", "r")):
                sim = _pick(f"m_{car}0") or _first_free(drive_fallback)
            elif ("right" in low or low.startswith("rf") or low.startswith("fr")) and any(
                k in low for k in ("front", "f")
            ) and not any(k in low for k in ("back", "rear", "b")):
                sim = _pick(f"m_{car}1") or _first_free(drive_fallback)
            elif ("left" in low or low.startswith("lb") or low.startswith("bl")) and any(
                k in low for k in ("back", "rear", "b", "r")
            ):
                sim = _pick(f"m_{car}2") or _first_free(drive_fallback)
            elif ("right" in low or low.startswith("rb") or low.startswith("br")) and any(
                k in low for k in ("back", "rear", "b", "r")
            ):
                sim = _pick(f"m_{car}3") or _first_free(drive_fallback)
            else:
                sim = _first_free(drive_fallback) or _first_free(intake_fallback) or _first_free(launch_fallback)
                if sim and "intake" in sim:
                    kind = "intake"
                elif sim and "launch" in sim:
                    kind = "launch"

            if sim:
                entry: Dict[str, Any] = {"sim": sim, "kind": kind}
                if kind == "drive":
                    entry["inverted"] = False
                motors[name] = entry
            else:
                unmapped.append(f"{name} (motor)")

        elif section == "servos":
            sim = _first_free(servo_fallback)
            if sim:
                servos[name] = {"sim": sim, "range_deg": [0, 180]}
            else:
                unmapped.append(f"{name} (servo: 模拟器当前仅提供 hood/claw 2 个舵机位)")

        elif section == "sensors":
            sim = None
            kind = ""
            if "pinpoint" in low or any(c == "GoBildaPinpointDriver" for c in classes):
                sim = _pick(f"sensor_{car}_pinpoint")
                kind = "pinpoint"
            elif "limelight" in low or any(c == "Limelight3A" for c in classes):
                sim = _pick(f"sensor_{car}_limelight")
                kind = "limelight"
            elif "imu" in low or any(c in ("IMU", "BNO055IMU") for c in classes):
                sim = _pick(f"imu_{car}")
                kind = "imu"
            elif "color" in low or any("Color" in c for c in classes):
                sim = _pick(f"sensor_{car}_color")
                kind = "color"
            elif "touch" in low or any(c == "TouchSensor" for c in classes):
                sim = _pick(f"sensor_{car}_touch")
                kind = "touch"
            elif "dist" in low or any("Distance" in c for c in classes):
                sim = _pick(f"sensor_{car}_front")
                kind = "distance"
            if sim:
                sensors[name] = {"sim": sim, "kind": kind}
            else:
                unmapped.append(f"{name} ({'/'.join(sorted(set(classes)))})")
        else:
            unmapped.append(f"{name} ({'/'.join(sorted(set(classes)))})")

    lines = [
        f"# 自动从上传 Java 提取的端口映射（{'蓝 C' if car == 'C' else '红 A'}），请核对后再运行",
        f'name: "自定义上传配置（{"蓝 C" if car == "C" else "红 A"}）"',
        "",
    ]
    if motors:
        lines.append("motors:")
        for name, spec in motors.items():
            lines.append(f"  {name}:")
            lines.append(f"    sim: {spec['sim']}")
            lines.append(f"    kind: {spec['kind']}")
            if "inverted" in spec:
                lines.append(f"    inverted: {'true' if spec['inverted'] else 'false'}")
    if servos:
        lines.append("")
        lines.append("servos:")
        for name, spec in servos.items():
            lines.append(f"  {name}:")
            lines.append(f"    sim: {spec['sim']}")
            lines.append("    range_deg: [0, 180]")
    if sensors:
        lines.append("")
        lines.append("sensors:")
        for name, spec in sensors.items():
            lines.append(f"  {name}:")
            lines.append(f"    sim: {spec['sim']}")
            lines.append(f"    kind: {spec['kind']}")
    if not (motors or servos or sensors):
        lines.append("# 未扫描到 hardwareMap.get(...) 调用，保留基础红 A 四驱模板：")
        lines.append("motors:")
        lines.append(f"  leftFront: {{ sim: m_{car}0, kind: drive, inverted: false }}")
        lines.append(f"  rightFront: {{ sim: m_{car}1, kind: drive, inverted: false }}")
        lines.append(f"  leftBack: {{ sim: m_{car}2, kind: drive, inverted: false }}")
        lines.append(f"  rightBack: {{ sim: m_{car}3, kind: drive, inverted: false }}")

    return {
        "ok": True,
        "yaml_text": "\n".join(lines) + "\n",
        "mapped_count": len(motors) + len(servos) + len(sensors),
        "unmapped": unmapped,
    }


def ensure_shim_classes() -> Tuple[bool, str, Optional[Path]]:
    """编译并缓存 java_shim（同一版本 shim 只编一次）。"""
    global _SHIM_CACHE_KEY, _SHIM_CACHE_DIR
    from biobuzz_sim.javaauto.env import find_jdk, javac_executable

    jdk = find_jdk()
    if jdk is None:
        return False, "未找到 JDK，请安装 JDK 17+ 或设置 JAVA_HOME", None

    srcs = sorted(SHIM_SRC.rglob("*.java"))
    if not srcs:
        return False, f"找不到 java_shim 源码目录：{SHIM_SRC}", None

    h = hashlib.sha256()
    h.update(str(jdk).encode("utf-8"))
    for p in srcs:
        st = p.stat()
        h.update(f"{p.relative_to(SHIM_SRC)}:{st.st_mtime_ns}:{st.st_size};".encode("utf-8"))
    key = h.hexdigest()[:16]

    with _SHIM_CACHE_LOCK:
        if _SHIM_CACHE_KEY == key and _SHIM_CACHE_DIR is not None and _SHIM_CACHE_DIR.is_dir():
            return True, "", _SHIM_CACHE_DIR
        cache_dir = Path(tempfile.gettempdir()) / f"biobuzz_shim_cache_{key}"
        marker = cache_dir / ".ready"
        if marker.is_file():
            _SHIM_CACHE_KEY = key
            _SHIM_CACHE_DIR = cache_dir
            return True, "", cache_dir

        tmp_dir = Path(tempfile.mkdtemp(prefix="biobuzz_shim_build_"))
        try:
            javac = javac_executable(jdk)
            r = subprocess.run(
                [str(javac), "-encoding", "UTF-8", "-d", str(tmp_dir), *(str(p) for p in srcs)],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
            )
            if r.returncode != 0:
                shutil.rmtree(tmp_dir, ignore_errors=True)
                return False, (r.stderr or r.stdout).strip(), None
            (tmp_dir / ".ready").write_text(key, encoding="utf-8")
            if cache_dir.exists():
                shutil.rmtree(cache_dir, ignore_errors=True)
            shutil.move(str(tmp_dir), str(cache_dir))
            _SHIM_CACHE_KEY = key
            _SHIM_CACHE_DIR = cache_dir
            return True, "", cache_dir
        except Exception as exc:  # noqa: BLE001
            shutil.rmtree(tmp_dir, ignore_errors=True)
            return False, str(exc), None


@dataclass
class PreparedJavaRun:
    ok: bool
    stage: str                     # "ok" | "input" | "config" | "jdk" | "shim" | "compile"
    detail: str = ""
    issues: List[str] = field(default_factory=list)
    compile_output: str = ""
    main_class: str = ""
    entry_filename: str = ""
    alliance: str = "red"
    ports_summary: str = ""
    cfg: Optional[dict] = None
    work_dir: Optional[Path] = None
    classes_dir: Optional[Path] = None
    entry_java: Optional[Path] = None

    def cleanup(self) -> None:
        if self.work_dir is not None:
            shutil.rmtree(self.work_dir, ignore_errors=True)
            self.work_dir = None

    def to_public_dict(self) -> Dict[str, Any]:
        return {
            "ok": self.ok,
            "stage": self.stage,
            "detail": self.detail,
            "issues": list(self.issues),
            "compile_output": self.compile_output,
            "main_class": self.main_class,
            "entry_filename": self.entry_filename,
            "alliance": self.alliance,
            "ports_summary": self.ports_summary,
        }


def prepare_uploaded_java(
    files: Sequence[Dict[str, Any]],
    config_text: str,
    entry_name: Optional[str] = None,
    alliance: Optional[str] = None,
) -> PreparedJavaRun:
    """暂存、校验配置、编译上传的 Java 文件。

    成功时返回 ``PreparedJavaRun(ok=True, ...)``，调用方负责在用完后调用 ``cleanup()``。
    失败时内部自动清理临时目录。
    """
    try:
        norm_files = _normalize_files(files)
    except ValueError as exc:
        return PreparedJavaRun(ok=False, stage="input", detail=str(exc), issues=[str(exc)])

    if not isinstance(config_text, str) or not config_text.strip():
        msg = "端口配置（YAML / JSON）不能为空"
        return PreparedJavaRun(ok=False, stage="config", detail=msg, issues=[msg])

    work_dir = Path(tempfile.mkdtemp(prefix="biobuzz_upload_"))
    try:
        src_root = work_dir / "src"
        src_root.mkdir()
        staged_paths: Dict[str, Path] = {}
        staged_codes: Dict[str, str] = {}

        for fname, code in norm_files:
            pkg = _extract_package(code)
            target_dir = src_root / Path(*pkg.split(".")) if pkg else src_root
            target_dir.mkdir(parents=True, exist_ok=True)
            dst = target_dir / fname
            dst.write_text(code, encoding="utf-8")
            staged_paths[fname] = dst
            staged_codes[fname] = code

        # 确定入口 .java 文件
        chosen_name: Optional[str] = None
        if entry_name:
            want = entry_name.replace("\\", "/").rsplit("/", 1)[-1].strip()
            for fname in staged_paths:
                if fname.lower() == want.lower():
                    chosen_name = fname
                    break
            if chosen_name is None:
                msg = f"指定的入口文件不在上传列表中：{entry_name}"
                shutil.rmtree(work_dir, ignore_errors=True)
                return PreparedJavaRun(ok=False, stage="input", detail=msg, issues=[msg])
        else:
            best_score = -999
            for fname, code in staged_codes.items():
                sc = _is_opmode_candidate(code)
                if sc > best_score:
                    best_score = sc
                    chosen_name = fname
            if chosen_name is None:
                chosen_name = norm_files[0][0]

        entry_java = staged_paths[chosen_name]
        entry_code = staged_codes[chosen_name]
        pkg = _extract_package(entry_code)
        cls_simple = _extract_class_name(entry_code, entry_java.stem)
        main_class = f"{pkg}.{cls_simple}" if pkg else cls_simple

        # 写入并校验端口配置
        stripped_cfg = config_text.lstrip()
        cfg_ext = ".json" if stripped_cfg.startswith("{") else ".yaml"
        cfg_path = work_dir / f"robot_config{cfg_ext}"
        cfg_path.write_text(config_text, encoding="utf-8")

        rc = _import_robot_config()
        try:
            cfg = rc.load_and_check(cfg_path, entry_java)
        except rc.ConfigError as exc:
            shutil.rmtree(work_dir, ignore_errors=True)
            return PreparedJavaRun(
                ok=False,
                stage="config",
                detail="端口配置校验未通过：\n" + "\n".join(f"- {x}" for x in exc.issues),
                issues=list(exc.issues),
                main_class=main_class,
                entry_filename=chosen_name,
            )

        ports_summary = rc.summarize(cfg)
        resolved_alliance = alliance if alliance in ("red", "blue") else detect_alliance(cfg)

        # 准备 shim 缓存
        ok_shim, shim_msg, shim_dir = ensure_shim_classes()
        if not ok_shim or shim_dir is None:
            shutil.rmtree(work_dir, ignore_errors=True)
            return PreparedJavaRun(
                ok=False,
                stage="jdk" if "JDK" in shim_msg else "shim",
                detail=shim_msg,
                issues=[shim_msg],
                main_class=main_class,
                entry_filename=chosen_name,
                alliance=resolved_alliance,
                ports_summary=ports_summary,
            )

        classes_dir = work_dir / "classes"
        shutil.copytree(shim_dir, classes_dir)

        from biobuzz_sim.javaauto.env import find_jdk, javac_executable
        jdk = find_jdk()
        if jdk is None:
            shutil.rmtree(work_dir, ignore_errors=True)
            msg = "未找到 JDK，请安装 JDK 17+ 或设置 JAVA_HOME"
            return PreparedJavaRun(ok=False, stage="jdk", detail=msg, issues=[msg])

        javac = javac_executable(jdk)
        all_java = [str(p) for p in staged_paths.values()]
        r = subprocess.run(
            [
                str(javac),
                "-encoding", "UTF-8",
                "-cp", str(classes_dir),
                "-sourcepath", str(src_root),
                "-d", str(classes_dir),
                *all_java,
            ],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        compile_out = (r.stderr or r.stdout or "").strip()
        if r.returncode != 0:
            shutil.rmtree(work_dir, ignore_errors=True)
            return PreparedJavaRun(
                ok=False,
                stage="compile",
                detail=f"Java 编译失败：\n{compile_out}",
                issues=[compile_out] if compile_out else ["javac 编译失败"],
                compile_output=compile_out,
                main_class=main_class,
                entry_filename=chosen_name,
                alliance=resolved_alliance,
                ports_summary=ports_summary,
            )

        return PreparedJavaRun(
            ok=True,
            stage="ok",
            detail=f"校验与编译通过：{main_class}（联盟：{resolved_alliance}）",
            compile_output=compile_out,
            main_class=main_class,
            entry_filename=chosen_name,
            alliance=resolved_alliance,
            ports_summary=ports_summary,
            cfg=cfg,
            work_dir=work_dir,
            classes_dir=classes_dir,
            entry_java=entry_java,
        )
    except Exception as exc:  # noqa: BLE001
        shutil.rmtree(work_dir, ignore_errors=True)
        return PreparedJavaRun(ok=False, stage="input", detail=str(exc), issues=[str(exc)])


def run_prepared_headless(
    prepared: PreparedJavaRun,
    seed: int = 0,
    mode: str = "auto_only",
    wall_budget: Optional[float] = None,
    max_seconds: float = 30.0,
) -> Dict[str, Any]:
    """用已编译的 PreparedJavaRun 在后台无头跑完整场或 30s AUTO，完成后自动清理。"""
    import math as _m
    from biobuzz_sim.javaauto.runner import JavaMatch

    norm_mode = "full" if mode == "full" else "auto_only"
    budget = float(wall_budget) if wall_budget is not None else (420.0 if norm_mode == "full" else 180.0)
    try:
        assert prepared.cfg is not None
        assert prepared.work_dir is not None
        assert prepared.classes_dir is not None

        bus_dir = prepared.work_dir / "bus"
        jm = JavaMatch(
            prepared.cfg, int(seed), prepared.main_class,
            bus_dir, prepared.classes_dir, alliance=prepared.alliance,
        )
        info = jm.run(max_seconds=float(max_seconds), wall_budget=budget, mode=norm_mode)
        proc = jm.proc
        out = getattr(jm, "java_stdout", "") or ""
        err = getattr(jm, "java_stderr", "") or ""
        auto = info.get("auto") if isinstance(info.get("auto"), dict) else {}
        ok = ("[OK]" in out and "[ERROR]" not in err)
        if not ok and not info.get("timed_out") and auto.get("ok") and not err:
            ok = True
        if info.get("timed_out"):
            ok = False

        trace = info.get("trace") or []
        moved = 0.0
        if len(trace) >= 2:
            by_key: Dict[str, List[Tuple[float, float]]] = {}
            for t in trace:
                if "x" in t and "y" in t:
                    by_key.setdefault(str(t.get("key", "")), []).append((t["x"], t["y"]))
            for pts in by_key.values():
                if len(pts) >= 2:
                    x0, y0 = pts[0]
                    moved = max(moved, max(_m.hypot(x - x0, y - y0) for x, y in pts))

        pts = int(auto.get("auto_points") or 0)
        bd = auto.get("breakdown") or {}
        detail_lines = [
            f"main={prepared.main_class}  alliance={prepared.alliance}  seed={seed}  mode={norm_mode}",
            f"auto_points={pts}  tips={bd.get('tips', 0)}  breakdown={json.dumps(bd, ensure_ascii=False)}",
            f"moved_m={moved:.3f}  sim={info.get('sim_seconds', 0.0)}s  ticks={info.get('ticks', 0)}",
        ]
        if out.strip():
            detail_lines.append("--- stdout ---\n" + out.strip()[-1200:])
        if err.strip():
            detail_lines.append("--- stderr ---\n" + err.strip()[-1200:])

        return {
            "ok": ok,
            "state": "PASS" if ok else "FAIL",
            "run_kind": "headless",
            "which": prepared.entry_filename or prepared.main_class,
            "main_class": prepared.main_class,
            "alliance": prepared.alliance,
            "mode": norm_mode,
            "seed": int(seed),
            "auto_points": pts,
            "breakdown": bd,
            "moved_m": round(moved, 4),
            "sim_seconds": info.get("sim_seconds", 0.0),
            "ticks": info.get("ticks", 0),
            "timed_out": bool(info.get("timed_out", False)),
            "returncode": None if proc is None else proc.returncode,
            "auto": auto,
            "match": info.get("match"),
            "stdout": out[-2000:],
            "stderr": err[-2000:],
            "detail": "\n".join(detail_lines),
        }
    finally:
        prepared.cleanup()
