(() => {
  const $ = (id) => document.getElementById(id);
  const LAMPS = [
    "all_auto", "env", "cad_frame", "java_autoshoot", "java_pinpoint", "java_dual",
  ];
  const SEATS = [
    ["off", "关闭"], ["red_a", "红 A"], ["blue_c", "蓝 C"], ["red_ab", "红 A+B"],
  ];

  let ws = null;
  let presets = [];
  let labels = {};
  let lastTele = {};
  let dragging = false;
  let lastXY = [0, 0];
  const keys = new Set();
  let shootEdge = false;
  let outtakeEdge = false;

  function send(obj) {
    if (ws && ws.readyState === 1) ws.send(JSON.stringify(obj));
  }

  function spark(id, data, color) {
    const c = $(id);
    if (!c) return;
    const dpr = window.devicePixelRatio || 1;
    const w = c.clientWidth || 120;
    const h = 56;
    c.width = w * dpr;
    c.height = h * dpr;
    const g = c.getContext("2d");
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
    g.clearRect(0, 0, w, h);
    if (!data || data.length < 2) return;
    const lo = Math.min(...data);
    const hi = Math.max(...data);
    const span = (hi - lo) || 1;
    g.beginPath();
    data.forEach((v, i) => {
      const x = 2 + i * (w - 4) / (data.length - 1);
      const y = h - 4 - ((v - lo) / span) * (h - 8);
      if (i === 0) g.moveTo(x, y);
      else g.lineTo(x, y);
    });
    g.strokeStyle = color;
    g.lineWidth = 1.6;
    g.stroke();
  }

  function connect() {
    const proto = location.protocol === "https:" ? "wss" : "ws";
    ws = new WebSocket(`${proto}://${location.host}/ws`);
    ws.onopen = () => {
      $("conn").textContent = "已连接";
      $("conn").className = "conn ok";
      attachStream();
    };
    ws.onclose = () => {
      $("conn").textContent = "断开 · 重连";
      $("conn").className = "conn bad";
      setTimeout(connect, 800);
    };
    ws.onmessage = (ev) => {
      let msg;
      try { msg = JSON.parse(ev.data); } catch { return; }
      if (msg.type === "hello") {
        presets = msg.presets || [];
        labels = msg.labels || {};
        renderCams();
        return;
      }
      if (msg.type === "tele" || msg.phase) applyTele(msg);
    };
  }

  function renderCams() {
    const box = $("cams");
    box.innerHTML = "";
    presets.forEach((name) => {
      const b = document.createElement("button");
      b.type = "button";
      b.textContent = labels[name] || name;
      b.dataset.cam = name;
      b.onclick = () => send({ type: "camera", value: name });
      box.appendChild(b);
    });
  }

  function renderSeats() {
    const box = $("seats");
    box.innerHTML = "";
    SEATS.forEach(([val, lab]) => {
      const b = document.createElement("button");
      b.type = "button";
      b.textContent = lab;
      b.dataset.seat = val;
      b.onclick = () => send({ type: "seat", value: val });
      box.appendChild(b);
    });
  }

  function renderLamps() {
    const row = $("lamps");
    LAMPS.forEach((k) => {
      const s = document.createElement("span");
      s.className = "lamp";
      s.id = `lamp_${k}`;
      s.textContent = k;
      row.appendChild(s);
    });
  }

  function applyTele(t) {
    lastTele = t;
    const phase = t.phase || "—";
    const chip = $("phaseChip");
    chip.textContent = phase;
    chip.className = `phase-chip ${phase}`;
    $("clockPill").textContent =
      `t=${Number(t.t || 0).toFixed(1)} · rem=${Number(t.remaining || 0).toFixed(0)}`;
    $("seedPill").textContent = `seed ${t.seed ?? 0}`;
    if (document.activeElement !== $("seedInput")) {
      $("seedInput").value = String(t.seed ?? 0);
    }
    $("speedPill").textContent = `×${t.speed ?? 1}`;
    $("hudPhase").textContent =
      `${phase}  ·  t=${Number(t.t || 0).toFixed(1)}s  rem=${Number(t.remaining || 0).toFixed(0)}`;
    const sc = t.score || {};
    $("hudRed").textContent = sc.red ?? 0;
    $("hudBlue").textContent = sc.blue ?? 0;
    $("scoreR").textContent = sc.red ?? 0;
    $("scoreB").textContent = sc.blue ?? 0;
    $("hudMeta").textContent =
      `seed=${t.seed}  ×${t.speed}  seat=${t.seat}  cam=${t.camera}  ` +
      `${t.aim_map ? "AIM" : "—"}  ${t.paused ? "PAUSE" : "RUN"}`;
    const tip = t.tip_pct || {};
    const ht = t.hive_tips || {};
    $("tipRLab").textContent = `红 TIP载荷 ${Number(tip.red || 0).toFixed(0)}%  ·  tips=${ht.red ?? 0}`;
    $("tipBLab").textContent = `蓝 TIP载荷 ${Number(tip.blue || 0).toFixed(0)}%  ·  tips=${ht.blue ?? 0}`;
    $("tipRBar").style.width = `${Math.min(100, Number(tip.red || 0))}%`;
    $("tipBBar").style.width = `${Math.min(100, Number(tip.blue || 0))}%`;

    const robots = t.robots || {};
    $("robots").innerHTML = ["A", "B", "C", "D"].map((k) => {
      const r = robots[k] || {};
      const side = (k === "A" || k === "B") ? "red" : "blue";
      if (!r.alive) return `<div class="robot ${side}"><b>${k}</b>—</div>`;
      return `<div class="robot ${side}"><b>${k}</b>` +
        `(${Number(r.x).toFixed(2)}, ${Number(r.y).toFixed(2)}) ` +
        `θ${Number(r.yaw_deg).toFixed(0)}°  v=${Number(r.speed).toFixed(2)}  n=${r.carried}</div>`;
    }).join("");

    const prim = t.primary || {};
    $("fly").textContent =
      `飞轮 ω=${Number(prim.fly_omega || 0).toFixed(0)}  rpm≈${Number(prim.fly_rpm || 0).toFixed(0)}  shots=${prim.shots || 0}`;
    $("aim").textContent =
      `对准 ${Number(prim.aim_err_deg || 0).toFixed(1)}°  ok=${Number(prim.turret_ok || 0).toFixed(0)}`;

    const evs = (t.events || []).slice().reverse();
    $("events").innerHTML = evs.map((e) =>
      `<div>${Number(e.t).toFixed(1)} ${(e.alliance || "?")[0]} ${e.kind || ""} +${e.points || 0}</div>`
    ).join("");

    const hist = t.history || {};
    spark("cDiff", hist.score_diff || [], "#4ec4d9");
    spark("cTip", hist.tip_red || [], "#f0c14b");
    spark("cSpd", hist.speed_a || [], "#3dcf8e");

    document.querySelectorAll("#cams button").forEach((b) => {
      b.classList.toggle("active", b.dataset.cam === t.camera);
    });
    document.querySelectorAll("#seats button").forEach((b) => {
      b.classList.toggle("active", b.dataset.seat === t.seat);
    });
    $("btnAim").classList.toggle("active", !!t.aim_map);
    $("btnPause").textContent = t.paused ? "继续" : "暂停";
    $("btnPause").classList.toggle("active", !!t.paused);

    const acc = t.accept || {};
    LAMPS.forEach((k) => {
      const el = $(`lamp_${k}`);
      if (!el) return;
      const st = (acc[k] || {}).state || "";
      el.className = `lamp ${st}`;
      el.textContent = st ? `${k} ${st === "PASS" ? "✓" : st === "FAIL" ? "✗" : "…"}` : k;
    });
    const java = t.java || {};
    if (java.state && java.state !== "idle") {
      const head = `${java.which || "?"} [${java.state}]${java.run_kind ? " · " + java.run_kind : ""}`;
      $("javaDetail").textContent = `${head}\n${(java.detail || "").slice(0, 600)}`;
      if (uploadState.watchingHeadless && java.run_kind === "headless" && java.state !== "running") {
        uploadState.watchingHeadless = false;
        setUploadOutput(`${head}\n${java.detail || ""}`, java.state === "PASS" ? "ok" : "err");
      }
    } else if (java.state === "idle") {
      $("javaDetail").textContent = "";
    }
    const isLive = t.mode === "java_live" || t.mode === "java_live_teleop";
    const liveBar = $("javaLiveBar");
    if (liveBar) {
      liveBar.classList.toggle("hidden", !isLive);
      if (isLive) {
        const cls = (java.main_class || java.which || "Java").split(".").pop();
        $("javaLiveLabel").textContent =
          (t.mode === "java_live_teleop" ? "TELEOP · " : "LIVE · ") + cls;
      }
    }
    const key = $("acceptKey").value;
    for (const k of ["all_auto", key]) {
      if (acc[k] && acc[k].detail) {
        $("acceptDetail").textContent = `[${k}] ${acc[k].state}\n${acc[k].detail}`;
        break;
      }
    }
  }

  function axisFromKeys(map) {
    let vx = 0, vy = 0, wz = 0;
    if (keys.has(map.fwd)) vx += 1;
    if (keys.has(map.back)) vx -= 1;
    if (keys.has(map.left)) vy += 1;
    if (keys.has(map.right)) vy -= 1;
    if (keys.has(map.ccw)) wz += 1;
    if (keys.has(map.cw)) wz -= 1;
    return { vx, vy, wz };
  }

  function pumpDrive() {
    const seat = lastTele.seat || "off";
    if (seat === "off" || lastTele.phase !== "TELEOP") {
      requestAnimationFrame(pumpDrive);
      return;
    }
    const pri = axisFromKeys({
      fwd: "w", back: "s", left: "a", right: "d", ccw: "q", cw: "e",
    });
    const msg = {
      type: "manual_drive",
      key: seat === "blue_c" ? "C" : "A",
      vx: pri.vx, vy: pri.vy, wz: pri.wz,
      intake: keys.has("shift"),
      shoot: shootEdge,
      outtake: outtakeEdge,
    };
    shootEdge = false;
    outtakeEdge = false;
    send(msg);
    if (seat === "red_ab") {
      const sec = axisFromKeys({
        fwd: "i", back: "k", left: "j", right: "l", ccw: "u", cw: "o",
      });
      send({ type: "manual_drive", key: "B", vx: sec.vx, vy: sec.vy, wz: sec.wz });
    }
    requestAnimationFrame(pumpDrive);
  }

  let blobUrl = null;
  let pulling = false;
  function attachStream() {
    if (pulling) return;
    pulling = true;
    const img = $("view");
    const tick = async () => {
      try {
        const r = await fetch(`/frame.jpg?t=${Date.now()}`, { cache: "no-store" });
        if (r.ok) {
          const blob = await r.blob();
          if (blob.size > 200) {
            const url = URL.createObjectURL(blob);
            img.src = url;
            if (blobUrl) URL.revokeObjectURL(blobUrl);
            blobUrl = url;
          }
        }
      } catch (_) { /* 下一拍再试 */ }
      setTimeout(tick, 50);
    };
    tick();
  }

  function bind() {
    renderSeats();
    renderLamps();
    $("btnPause").onclick = () => send({ type: "toggle_pause" });
    $("btnRestart").onclick = () => send({
      type: "restart", seed: Number($("seedInput").value || 0),
    });
    $("speed").oninput = (e) => send({ type: "speed", value: Number(e.target.value) });
    $("btnAim").onclick = () => send({ type: "toggle_aim_map" });
    $("btnJava").onclick = () => send({ type: "run_java", which: $("javaWhich").value });
    $("btnAccept").onclick = () => send({ type: "run_accept", key: $("acceptKey").value });

    const hit = $("hit");
    hit.addEventListener("mousedown", (e) => {
      dragging = true;
      hit.classList.add("dragging");
      lastXY = [e.clientX, e.clientY];
    });
    window.addEventListener("mouseup", () => {
      dragging = false;
      hit.classList.remove("dragging");
    });
    window.addEventListener("mousemove", (e) => {
      if (!dragging) return;
      send({ type: "orbit", dx: e.clientX - lastXY[0], dy: e.clientY - lastXY[1] });
      lastXY = [e.clientX, e.clientY];
    });
    hit.addEventListener("wheel", (e) => {
      e.preventDefault();
      send({ type: "zoom", factor: e.deltaY < 0 ? 0.9 : 1.1 });
    }, { passive: false });

    window.addEventListener("keydown", (e) => {
      if (!$("uploadModal").classList.contains("hidden")) {
        if (e.key === "Escape") {
          closeUploadModal();
          e.preventDefault();
        }
        return;
      }
      const tag = (e.target && e.target.tagName) || "";
      if (tag === "INPUT" || tag === "SELECT" || tag === "TEXTAREA") return;
      const k = e.key.length === 1 ? e.key.toLowerCase() : e.key.toLowerCase();
      if (k === "p" || k === "escape") {
        send({ type: "toggle_pause" });
        e.preventDefault();
        return;
      }
      if (k === "g") {
        send({ type: "toggle_aim_map" });
        e.preventDefault();
        return;
      }
      if (k >= "1" && k <= "8") {
        const idx = Number(k) - 1;
        if (presets[idx]) send({ type: "camera", value: presets[idx] });
        return;
      }
      if (k === " " || k === "x") {
        shootEdge = true;
        e.preventDefault();
      }
      if (k === "control") outtakeEdge = true;
      keys.add(k === " " ? "space" : k);
    });
    window.addEventListener("keyup", (e) => {
      const k = e.key.length === 1 ? e.key.toLowerCase() : e.key.toLowerCase();
      keys.delete(k === " " ? "space" : k);
    });
    window.addEventListener("blur", () => keys.clear());
    bindUploadUI();
  }

  // ---------------- 自定义 Java 上传与测试 ----------------
  const uploadState = {
    loaded: false,
    presets: { configs: [], examples: [], jdk_ok: false, jdk_path: "" },
    files: [],          // [{ name, content }]
    activeIdx: 0,
    entryName: "",
    watchingHeadless: false,
  };

  function setUploadOutput(text, tone) {
    const el = $("uploadOutput");
    if (!el) return;
    el.textContent = text;
    el.className = "upload-output" + (tone ? " " + tone : "");
  }

  function syncActiveEditorToState() {
    if (uploadState.files.length > 0 && uploadState.files[uploadState.activeIdx]) {
      uploadState.files[uploadState.activeIdx].content = $("javaCodeEditor").value;
    }
  }

  function renderFileTabs() {
    const box = $("javaFileTabs");
    box.innerHTML = "";
    uploadState.files.forEach((f, idx) => {
      const tab = document.createElement("div");
      tab.className = "file-tab" + (idx === uploadState.activeIdx ? " active" : "");
      const isEntry = f.name === uploadState.entryName;

      const star = document.createElement("span");
      star.className = "entry-star";
      star.title = isEntry ? "当前入口 OpMode" : "点击设为入口 OpMode";
      star.textContent = isEntry ? "★" : "☆";
      star.onclick = (ev) => {
        ev.stopPropagation();
        uploadState.entryName = f.name;
        renderFileTabs();
      };

      const label = document.createElement("span");
      label.textContent = f.name;

      const del = document.createElement("span");
      del.className = "tab-x";
      del.textContent = "×";
      del.title = "移除文件";
      del.onclick = (ev) => {
        ev.stopPropagation();
        syncActiveEditorToState();
        uploadState.files.splice(idx, 1);
        if (uploadState.entryName === f.name) {
          uploadState.entryName = uploadState.files[0] ? uploadState.files[0].name : "";
        }
        uploadState.activeIdx = Math.max(0, Math.min(uploadState.activeIdx, uploadState.files.length - 1));
        renderFileTabs();
        loadActiveEditor();
      };

      tab.onclick = () => {
        syncActiveEditorToState();
        uploadState.activeIdx = idx;
        renderFileTabs();
        loadActiveEditor();
      };
      tab.appendChild(star);
      tab.appendChild(label);
      tab.appendChild(del);
      box.appendChild(tab);
    });
  }

  function loadActiveEditor() {
    const ed = $("javaCodeEditor");
    const cur = uploadState.files[uploadState.activeIdx];
    ed.value = cur ? cur.content : "";
  }

  function upsertJavaFile(name, content, makeEntry) {
    syncActiveEditorToState();
    const clean = (name || "MyAuto.java").replace(/^.*[\\/]/, "");
    const existing = uploadState.files.findIndex((f) => f.name.toLowerCase() === clean.toLowerCase());
    if (existing >= 0) {
      uploadState.files[existing].content = content;
      uploadState.activeIdx = existing;
    } else {
      uploadState.files.push({ name: clean, content });
      uploadState.activeIdx = uploadState.files.length - 1;
    }
    if (makeEntry || !uploadState.entryName) {
      uploadState.entryName = uploadState.files[uploadState.activeIdx].name;
    }
    renderFileTabs();
    loadActiveEditor();
  }

  async function ensureUploadPresets() {
    if (uploadState.loaded) return;
    try {
      const r = await fetch("/api/java/presets", { cache: "no-store" });
      const data = await r.json();
      uploadState.presets = data;
      uploadState.loaded = true;

      const pill = $("uploadJdkPill");
      if (data.jdk_ok) {
        pill.textContent = "JDK 就绪 ✓";
        pill.style.color = "var(--green)";
      } else {
        pill.textContent = "未检测到 JDK";
        pill.style.color = "var(--red)";
      }

      const cfgSel = $("uploadConfigPreset");
      cfgSel.innerHTML = "";
      (data.configs || []).forEach((c) => {
        const opt = document.createElement("option");
        opt.value = c.id;
        opt.textContent = c.label;
        cfgSel.appendChild(opt);
      });
      if ((data.configs || []).length > 0 && !$("configYamlEditor").value.trim()) {
        $("configYamlEditor").value = data.configs[0].content;
      }

      const exSel = $("uploadExampleSelect");
      exSel.innerHTML = '<option value="">载入内置示例…</option>';
      (data.examples || []).forEach((ex) => {
        const opt = document.createElement("option");
        opt.value = ex.id;
        opt.textContent = ex.label;
        exSel.appendChild(opt);
      });

      if (uploadState.files.length === 0 && (data.examples || []).length > 0) {
        const first = data.examples[0];
        upsertJavaFile(first.filename, first.content, true);
      }
    } catch (err) {
      setUploadOutput(`加载预设失败：${err}`, "err");
    }
  }

  function openUploadModal() {
    $("uploadSeed").value = $("seedInput").value || "0";
    $("uploadModal").classList.remove("hidden");
    ensureUploadPresets();
  }

  function closeUploadModal() {
    syncActiveEditorToState();
    $("uploadModal").classList.add("hidden");
  }

  function collectUploadPayload() {
    syncActiveEditorToState();
    return {
      files: uploadState.files.map((f) => ({ name: f.name, content: f.content })),
      entry: uploadState.entryName || (uploadState.files[0] && uploadState.files[0].name) || "",
      config_yaml: $("configYamlEditor").value,
      mode: $("uploadRunMode").value,
      alliance: $("uploadAlliance").value || null,
      seed: Number($("uploadSeed").value || 0),
    };
  }

  async function handlePickedFiles(fileList) {
    if (!fileList || fileList.length === 0) return;
    let addedJava = 0;
    let addedCfg = 0;
    for (const file of Array.from(fileList)) {
      const text = await file.text();
      const lower = file.name.toLowerCase();
      if (lower.endsWith(".java")) {
        const looksOpMode = /@(Autonomous|TeleOp)\b|extends\s+(LinearOpMode|OpMode)\b/.test(text);
        upsertJavaFile(file.name, text, looksOpMode || uploadState.files.length === 0);
        addedJava++;
      } else if (lower.endsWith(".yaml") || lower.endsWith(".yml") || lower.endsWith(".json")) {
        $("configYamlEditor").value = text;
        addedCfg++;
      }
    }
    if (addedJava || addedCfg) {
      setUploadOutput(
        `已载入 ${addedJava} 个 Java 文件、${addedCfg} 份配置文件。可点击「仅校验与编译」或直接运行。`,
        "ok",
      );
    } else {
      setUploadOutput("未识别到 .java / .yaml / .json 文件。", "err");
    }
  }

  async function postJson(url, payload) {
    const r = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await r.json();
    return { ok: r.ok && data.ok, status: r.status, data };
  }

  function bindUploadUI() {
    $("btnOpenUpload").onclick = openUploadModal;
    $("btnCloseUpload").onclick = closeUploadModal;
    $("uploadModal").addEventListener("click", (e) => {
      if (e.target === $("uploadModal")) closeUploadModal();
    });

    $("btnStopJava").onclick = async () => {
      try {
        await fetch("/api/java/stop", { method: "POST" });
      } catch (_) {}
    };

    const dz = $("javaDropZone");
    const fi = $("javaFileInput");
    dz.onclick = () => fi.click();
    fi.onchange = async (e) => {
      await handlePickedFiles(e.target.files);
      fi.value = "";
    };
    dz.addEventListener("dragover", (e) => {
      e.preventDefault();
      dz.classList.add("dragover");
    });
    dz.addEventListener("dragleave", () => dz.classList.remove("dragover"));
    dz.addEventListener("drop", async (e) => {
      e.preventDefault();
      dz.classList.remove("dragover");
      await handlePickedFiles(e.dataTransfer && e.dataTransfer.files);
    });

    $("btnUploadCfg").onclick = () => $("cfgFileInput").click();
    $("cfgFileInput").onchange = async (e) => {
      await handlePickedFiles(e.target.files);
      $("cfgFileInput").value = "";
    };

    $("uploadConfigPreset").onchange = (e) => {
      const hit = (uploadState.presets.configs || []).find((c) => c.id === e.target.value);
      if (hit) $("configYamlEditor").value = hit.content;
    };

    $("uploadExampleSelect").onchange = (e) => {
      const hit = (uploadState.presets.examples || []).find((ex) => ex.id === e.target.value);
      if (!hit) return;
      uploadState.files = [];
      uploadState.entryName = "";
      upsertJavaFile(hit.filename, hit.content, true);
      if (hit.default_config) {
        const cfg = (uploadState.presets.configs || []).find((c) => c.id === hit.default_config);
        if (cfg) {
          $("uploadConfigPreset").value = cfg.id;
          $("configYamlEditor").value = cfg.content;
        }
      }
      setUploadOutput(`已载入示例：${hit.filename}（可修改后直接运行）`, "ok");
      e.target.value = "";
    };

    $("btnNewJava").onclick = () => {
      const name = window.prompt("新 Java 文件名（例如 MyAuto.java）：", "MyAuto.java");
      if (!name) return;
      const fname = name.endsWith(".java") ? name : `${name}.java`;
      const cls = fname.replace(/\.java$/i, "");
      const tmpl =
        `package org.firstinspires.ftc.teamcode;\n\n` +
        `import com.qualcomm.robotcore.eventloop.opmode.Autonomous;\n` +
        `import com.qualcomm.robotcore.eventloop.opmode.LinearOpMode;\n` +
        `import com.qualcomm.robotcore.hardware.DcMotor;\n\n` +
        `@Autonomous(name = "${cls}")\n` +
        `public class ${cls} extends LinearOpMode {\n` +
        `    @Override\n` +
        `    public void runOpMode() {\n` +
        `        DcMotor lf = hardwareMap.get(DcMotor.class, "leftFront");\n` +
        `        DcMotor rf = hardwareMap.get(DcMotor.class, "rightFront");\n` +
        `        DcMotor lb = hardwareMap.get(DcMotor.class, "leftBack");\n` +
        `        DcMotor rb = hardwareMap.get(DcMotor.class, "rightBack");\n` +
        `        waitForStart();\n` +
        `        lf.setPower(0.5); rf.setPower(0.5); lb.setPower(0.5); rb.setPower(0.5);\n` +
        `        sleep(800);\n` +
        `        lf.setPower(0); rf.setPower(0); lb.setPower(0); rb.setPower(0);\n` +
        `    }\n` +
        `}\n`;
      upsertJavaFile(fname, tmpl, true);
    };

    $("javaCodeEditor").addEventListener("keydown", (e) => {
      if (e.key === "Tab") {
        e.preventDefault();
        const el = e.target;
        const s = el.selectionStart;
        const end = el.selectionEnd;
        el.value = el.value.slice(0, s) + "    " + el.value.slice(end);
        el.selectionStart = el.selectionEnd = s + 4;
      }
    });

    $("btnSuggestConfig").onclick = async () => {
      const payload = collectUploadPayload();
      if (!payload.files.length) {
        setUploadOutput("请先上传或新建一个 .java 文件。", "err");
        return;
      }
      setUploadOutput("正在扫描 hardwareMap.get(...) 生成端口配置…", "run");
      try {
        const { ok, data } = await postJson("/api/java/suggest-config", {
          files: payload.files,
          alliance: payload.alliance || "red",
        });
        if (ok && data.yaml_text) {
          $("configYamlEditor").value = data.yaml_text;
          const warn = (data.unmapped || []).length
            ? `\n未自动映射项（请按需手动确认）：\n- ${data.unmapped.join("\n- ")}`
            : "";
          setUploadOutput(`已生成端口配置模板（自动映射 ${data.mapped_count} 项），请核对后运行。${warn}`, "ok");
        } else {
          setUploadOutput(data.detail || "提取失败", "err");
        }
      } catch (err) {
        setUploadOutput(`请求失败：${err}`, "err");
      }
    };

    $("btnUploadValidate").onclick = async () => {
      const payload = collectUploadPayload();
      setUploadOutput("正在校验端口映射并调用 javac 编译…", "run");
      try {
        const { ok, data } = await postJson("/api/java/validate", payload);
        if (ok) {
          setUploadOutput(
            `✓ ${data.detail}\n\n${data.ports_summary || ""}`,
            "ok",
          );
        } else {
          setUploadOutput(`✗ [${data.stage || "error"}]\n${data.detail || "校验失败"}`, "err");
        }
      } catch (err) {
        setUploadOutput(`请求失败：${err}`, "err");
      }
    };

    $("btnUploadRunLive").onclick = async () => {
      const payload = collectUploadPayload();
      payload.run_kind = "live";
      setUploadOutput("正在编译并在 3D 视口启动实时仿真…", "run");
      try {
        const { ok, data } = await postJson("/api/java/run", payload);
        if (ok) {
          setUploadOutput(`✓ 已在主视口启动：${data.main_class}（${data.alliance} · ${data.mode}）`, "ok");
          closeUploadModal();
        } else {
          setUploadOutput(`✗ [${data.stage || "error"}]\n${data.detail || "启动失败"}`, "err");
        }
      } catch (err) {
        setUploadOutput(`请求失败：${err}`, "err");
      }
    };

    $("btnUploadRunHeadless").onclick = async () => {
      const payload = collectUploadPayload();
      payload.run_kind = "headless";
      uploadState.watchingHeadless = true;
      setUploadOutput("正在编译并启动后台快速评测…", "run");
      try {
        const { ok, data } = await postJson("/api/java/run", payload);
        if (ok) {
          setUploadOutput(
            `⏳ 后台全速评测运行中：${data.main_class}（seed=${data.seed}, mode=${data.mode}）\n完成后会自动在此显示得分与 stdout…`,
            "run",
          );
        } else {
          uploadState.watchingHeadless = false;
          setUploadOutput(`✗ [${data.stage || "error"}]\n${data.detail || "启动失败"}`, "err");
        }
      } catch (err) {
        uploadState.watchingHeadless = false;
        setUploadOutput(`请求失败：${err}`, "err");
      }
    };
  }

  bind();
  connect();
  pumpDrive();
})();
