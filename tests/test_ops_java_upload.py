"""自定义 Java 代码上传校验、多文件编译、无头评测与网页运维台实时运行测试。"""
from __future__ import annotations

import asyncio
import json
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from biobuzz_sim.javaauto.env import find_jdk
from biobuzz_sim.javaauto.upload import (
    list_presets,
    prepare_uploaded_java,
    run_prepared_headless,
    suggest_config_from_java,
)

SAMPLE_HELPER_JAVA = """\
package org.firstinspires.ftc.teamcode;

import com.qualcomm.robotcore.hardware.DcMotor;

public final class DriveHelper {
    public static void setAll(DcMotor lf, DcMotor rf, DcMotor lb, DcMotor rb, double p) {
        lf.setPower(p);
        rf.setPower(p);
        lb.setPower(p);
        rb.setPower(p);
    }
}
"""

SAMPLE_AUTO_JAVA = """\
package org.firstinspires.ftc.teamcode;

import com.qualcomm.robotcore.eventloop.opmode.Autonomous;
import com.qualcomm.robotcore.eventloop.opmode.LinearOpMode;
import com.qualcomm.robotcore.hardware.DcMotor;

@Autonomous(name = "UploadedDriveTest")
public class UploadedDriveTest extends LinearOpMode {
    @Override
    public void runOpMode() {
        DcMotor lf = hardwareMap.get(DcMotor.class, "leftFront");
        DcMotor rf = hardwareMap.get(DcMotor.class, "rightFront");
        DcMotor lb = hardwareMap.get(DcMotor.class, "leftBack");
        DcMotor rb = hardwareMap.get(DcMotor.class, "rightBack");
        waitForStart();
        DriveHelper.setAll(lf, rf, lb, rb, 0.5);
        sleep(450);
        DriveHelper.setAll(lf, rf, lb, rb, 0.0);
        System.out.println("UPLOADED_JAVA_RAN");
    }
}
"""

SAMPLE_CONFIG_YAML = """\
name: "上传测试红 A"
motors:
  leftFront:
    sim: m_A0
    kind: drive
    inverted: false
  rightFront:
    sim: m_A1
    kind: drive
    inverted: false
  leftBack:
    sim: m_A2
    kind: drive
    inverted: false
  rightBack:
    sim: m_A3
    kind: drive
    inverted: false
"""


def test_list_presets_returns_configs_and_examples():
    data = list_presets()
    assert len(data["configs"]) >= 4
    assert len(data["examples"]) >= 4
    cfg_ids = {c["id"] for c in data["configs"]}
    assert "robot_config_A" in cfg_ids
    assert "robot_config_38361_pedro" in cfg_ids
    ex_ids = {e["id"] for e in data["examples"]}
    assert "AutoShoot" in ex_ids
    assert "AutoPedroDemo" in ex_ids


def test_pedro_pathing_closed_loop_demo():
    """验证 Pedro Pathing 3.x Follower + Foresight + Mecanum + Pinpoint 真实闭环跟线。"""
    if find_jdk() is None:
        pytest.skip("没有 JDK")
    root = Path(__file__).resolve().parents[1]
    demo = (root / "examples" / "java" / "AutoPedroDemo.java").read_text(encoding="utf-8")
    cfg = (root / "examples" / "java" / "robot_config_A_pinpoint.yaml").read_text(encoding="utf-8")
    prep = prepare_uploaded_java([{"name": "AutoPedroDemo.java", "content": demo}], cfg)
    assert prep.ok is True, prep.detail
    out = run_prepared_headless(prep, seed=0, mode="auto_only", max_seconds=5.0)
    assert out["ok"] is True, out
    assert out["moved_m"] > 0.35
    assert "PEDRO_END=" in out["stdout"]


def test_suggest_config_extracts_valid_yaml():
    res = suggest_config_from_java(
        [{"name": "UploadedDriveTest.java", "content": SAMPLE_AUTO_JAVA}],
        alliance="red",
    )
    assert res["ok"] is True
    assert res["mapped_count"] == 4
    assert "m_A0" in res["yaml_text"]
    assert "leftFront" in res["yaml_text"]
    assert res["unmapped"] == []

    if find_jdk() is not None:
        prep = prepare_uploaded_java(
            files=[
                {"name": "DriveHelper.java", "content": SAMPLE_HELPER_JAVA},
                {"name": "UploadedDriveTest.java", "content": SAMPLE_AUTO_JAVA},
            ],
            config_text=res["yaml_text"],
        )
        try:
            assert prep.ok is True, prep.detail
            assert prep.main_class == "org.firstinspires.ftc.teamcode.UploadedDriveTest"
        finally:
            prep.cleanup()


def test_prepare_rejects_bad_filename_and_bad_config():
    res = prepare_uploaded_java(
        files=[{"name": "../Evil.java", "content": SAMPLE_AUTO_JAVA}],
        config_text=SAMPLE_CONFIG_YAML,
    )
    assert res.ok is False
    assert res.stage == "input"

    bad_cfg = SAMPLE_CONFIG_YAML.replace("leftFront:", "wrongName:")
    res2 = prepare_uploaded_java(
        files=[{"name": "UploadedDriveTest.java", "content": SAMPLE_AUTO_JAVA}],
        config_text=bad_cfg,
    )
    assert res2.ok is False
    assert res2.stage == "config"
    assert any("leftFront" in issue for issue in res2.issues)


def test_prepare_reports_compile_error():
    if find_jdk() is None:
        pytest.skip("没有 JDK")
    broken_java = SAMPLE_AUTO_JAVA.replace("sleep(450);", "sleep(450)")
    res = prepare_uploaded_java(
        files=[
            {"name": "DriveHelper.java", "content": SAMPLE_HELPER_JAVA},
            {"name": "UploadedDriveTest.java", "content": broken_java},
        ],
        config_text=SAMPLE_CONFIG_YAML,
    )
    assert res.ok is False
    assert res.stage == "compile"
    assert res.compile_output


def test_prepare_multifile_and_headless_run():
    if find_jdk() is None:
        pytest.skip("没有 JDK")
    prep = prepare_uploaded_java(
        files=[
            {"name": "DriveHelper.java", "content": SAMPLE_HELPER_JAVA},
            {"name": "UploadedDriveTest.java", "content": SAMPLE_AUTO_JAVA},
        ],
        config_text=SAMPLE_CONFIG_YAML,
    )
    assert prep.ok is True, prep.detail
    assert prep.entry_filename == "UploadedDriveTest.java"
    assert prep.main_class == "org.firstinspires.ftc.teamcode.UploadedDriveTest"
    assert prep.alliance == "red"

    out = run_prepared_headless(prep, seed=0, mode="auto_only", max_seconds=1.5)
    assert out["ok"] is True, out
    assert out["moved_m"] > 0.05
    assert "UPLOADED_JAVA_RAN" in out["stdout"]
    assert prep.work_dir is None  # 自动清理


def test_ops_server_upload_api_and_live_run():
    if find_jdk() is None:
        pytest.skip("没有 JDK")

    import socket
    import threading
    from biobuzz_sim.ops.server import OpsServer

    # 选一个空闲本地端口
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]

    ops = OpsServer(host="127.0.0.1", port=port, seed=0, enable_renderer=False)
    ready = threading.Event()
    loop_holder = {}

    def _serve():
        async def _runner():
            server = await asyncio.start_server(ops.handle, ops.host, ops.port)
            ops.session.start_realtime()
            loop_holder["loop"] = asyncio.get_running_loop()
            loop_holder["server"] = server
            ready.set()
            async with server:
                try:
                    await server.serve_forever()
                except asyncio.CancelledError:
                    pass

        asyncio.run(_runner())

    th = threading.Thread(target=_serve, daemon=True)
    th.start()
    assert ready.wait(timeout=15.0)

    base = f"http://127.0.0.1:{port}"

    def _req(method: str, path: str, body: dict | None = None):
        data = None if body is None else json.dumps(body).encode("utf-8")
        headers = {"Content-Type": "application/json"} if data is not None else {}
        req = urllib.request.Request(base + path, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read().decode("utf-8"))

    try:
        # 1. presets
        st, presets = _req("GET", "/api/java/presets")
        assert st == 200 and presets["ok"] is True and presets["jdk_ok"] is True

        # 2. validate error
        st, bad = _req("POST", "/api/java/validate", {
            "files": [{"name": "UploadedDriveTest.java", "content": SAMPLE_AUTO_JAVA}],
            "config_yaml": "motors: {}",
        })
        assert st == 400 and bad["ok"] is False and bad["stage"] == "config"

        # 3. validate ok (multi-file)
        st, val = _req("POST", "/api/java/validate", {
            "files": [
                {"name": "DriveHelper.java", "content": SAMPLE_HELPER_JAVA},
                {"name": "UploadedDriveTest.java", "content": SAMPLE_AUTO_JAVA},
            ],
            "config_yaml": SAMPLE_CONFIG_YAML,
        })
        assert st == 200 and val["ok"] is True

        # 4. start live run in viewport
        st, live = _req("POST", "/api/java/run", {
            "files": [
                {"name": "DriveHelper.java", "content": SAMPLE_HELPER_JAVA},
                {"name": "UploadedDriveTest.java", "content": SAMPLE_AUTO_JAVA},
            ],
            "config_yaml": SAMPLE_CONFIG_YAML,
            "run_kind": "live",
            "mode": "auto_only",
            "seed": 0,
        })
        assert st == 200 and live["ok"] is True
        assert ops.session.mode == "java_live"

        # 等待一小段时间让 live Java 步进物理
        deadline = time.perf_counter() + 10.0
        while time.perf_counter() < deadline:
            if ops.session.runner is not None and ops.session.runner.clock.t > 0.25:
                break
            time.sleep(0.05)
        assert ops.session.runner.clock.t > 0.2

        # 5. stop live run → 回到 AI 模式
        st, stopped = _req("POST", "/api/java/stop", {})
        assert st == 200 and stopped["ok"] is True
        assert ops.session.mode == "ai"
        assert ops.session._live_java is None
    finally:
        loop = loop_holder.get("loop")
        server = loop_holder.get("server")
        if loop and server:
            loop.call_soon_threadsafe(server.close)
        ops.session.close()
        th.join(timeout=5.0)
