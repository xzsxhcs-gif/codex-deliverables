"use strict";
const $ = (id) => document.getElementById(id);
const expressions = [
  "待机",
  "开心",
  "思考",
  "工作",
  "生气",
  "疑惑",
  "震惊",
  "疲劳",
  "睡眠",
  "委屈",
  "得意",
  "庆祝",
  "高负载",
  "错误",
  "连接中",
  "放松",
];
const actions = {
  codex: [
    ["running", "执行任务", "▷"],
    ["testing", "运行测试", "⌁"],
    ["completed", "任务完成", "✓"],
    ["failed", "任务失败", "×"],
    ["idle", "回到待机", "○"],
  ],
  comfyui: [
    ["waiting", "排队等待", "◷"],
    ["loading", "加载模型", "◇"],
    ["sampling", "开始采样", "▷"],
    ["completed", "生成完成", "✓"],
    ["failed", "生成失败", "×"],
    ["idle", "回到待机", "○"],
  ],
};
async function loadPet() {
  const bytes = window.CLAWD_WASM
    ? Uint8Array.from(atob(window.CLAWD_WASM), (c) => c.charCodeAt(0))
    : await (await fetch("pet.wasm")).arrayBuffer();
  const module = await WebAssembly.compile(bytes);
  const engine = (await WebAssembly.instantiate(module)).exports;
  const sampleEngine = (await WebAssembly.instantiate(module)).exports;
  const ctx = $("screen").getContext("2d", { alpha: false }),
    frame = ctx.createImageData(320, 172);
  function draw(core, t, target, buffer) {
    const rgb = new Uint16Array(
        core.memory.buffer,
        core.pet_draw(t),
        320 * 172,
      ),
      rgba = buffer.data;
    for (let i = 0, j = 0; i < rgb.length; i++, j += 4) {
      const c = rgb[i];
      rgba[j] = ((c >> 11) * 255) / 31;
      rgba[j + 1] = (((c >> 5) & 63) * 255) / 63;
      rgba[j + 2] = ((c & 31) * 255) / 31;
      rgba[j + 3] = 255;
    }
    target.putImageData(buffer, 0, 0);
  }
  const off = document.createElement("canvas");
  off.width = 320;
  off.height = 172;
  const oc = off.getContext("2d"),
    thumb = oc.createImageData(320, 172);
  for (const [i, name] of expressions.entries()) {
    const btn = document.createElement("button"),
      icon = document.createElement("canvas");
    btn.className = "face";
    btn.dataset.face = i;
    btn.setAttribute("aria-pressed", "false");
    icon.width = 80;
    icon.height = 52;
    sampleEngine.pet_reset(0);
    sampleEngine.pet_preview(i, 0);
    sampleEngine.pet_draw(0);
    draw(sampleEngine, 550, oc, thumb);
    icon.getContext("2d").drawImage(off, 62, 15, 195, 107, 0, 2, 80, 48);
    btn.append(icon, document.createTextNode(name));
    $("faces").append(btn);
    btn.onclick = () => {
      preview = i;
      engine.pet_preview(i, clock);
    };
  }
  let clock = 0,
    last = performance.now(),
    beat = -Infinity,
    lastFrame = -Infinity;
  let plugged = true,
    locked = false,
    tab = "codex",
    preview = -1,
    active = "",
    lastSummary = "";
  const lines = [],
    encoder = new TextEncoder(),
    faceButtons = [...$("faces").children];
  engine.pet_reset(0);
  function log(s) {
    lines.unshift(s);
    if (lines.length > 40) lines.length = 40;
    $("log").textContent = lines.join("\n");
  }
  function wire(raw) {
    if (!plugged) {
      log("已断开 · 未发送");
      return;
    }
    let result = 0;
    for (const b of encoder.encode(raw + "\n"))
      result = engine.pet_send_byte(b, clock);
    log((result === 1 ? "RX  " : "拒绝  ") + raw.slice(0, 512));
    engine.pet_tick(clock);
  }
  function post(e) {
    wire(JSON.stringify({ version: 1, ...e }));
  }
  function auto() {
    preview = -1;
    engine.pet_preview(-1, clock);
  }
  function task(status) {
    auto();
    active = tab + "/" + status;
    const data = {
      type: "task",
      source: tab,
      status,
      progress: status === "sampling" ? Number($("progress").value) : null,
    };
    if (tab === "comfyui") data.queue = Number($("queue").value);
    post(data);
    markEvent();
  }
  function markEvent() {
    for (const b of $("events").children)
      b.classList.toggle("pressed", active === tab + "/" + b.dataset.status);
  }
  function system() {
    post({
      type: "system",
      cpu: +$("cpu").value,
      gpu: +$("gpu").value,
      locked,
    });
  }
  function choose(which) {
    tab = which;
    for (const b of document.querySelectorAll("[data-tab]"))
      b.classList.toggle("selected", b.dataset.tab === which);
    $("task-controls").hidden = which === "system";
    $("system-controls").hidden = which !== "system";
    $("sample").hidden = which !== "comfyui";
    $("events").replaceChildren();
    if (which === "system") return;
    $("event-title").textContent =
      which === "codex" ? "Codex 任务" : "ComfyUI 生成";
    for (const [status, name, glyph] of actions[which]) {
      const b = document.createElement("button"),
        i = document.createElement("i");
      i.textContent = glyph;
      i.setAttribute("aria-hidden", "true");
      b.dataset.status = status;
      b.append(i, document.createTextNode(name));
      b.onclick = () => task(status);
      b.disabled = !plugged;
      $("events").append(b);
    }
    markEvent();
  }
  for (const b of document.querySelectorAll("[data-tab]"))
    b.onclick = () => choose(b.dataset.tab);
  $("auto").onclick = auto;
  $("progress").oninput = () => {
    $("pct").textContent = $("progress").value + "%";
    task("sampling");
  };
  $("queue").onchange = () => {
    const el = $("queue");
    el.value = Math.min(99, Math.max(0, parseInt(el.value) || 0));
    task("waiting");
  };
  for (const id of ["cpu", "gpu"])
    $(id).oninput = () => {
      auto();
      $(id + "Val").textContent = $(id).value + "%";
      system();
    };
  $("lock").onclick = () => {
    auto();
    locked = !locked;
    $("lock").textContent = locked ? "模拟解锁" : "模拟锁屏";
    system();
  };
  $("link").onclick = () => {
    auto();
    plugged = !plugged;
    $("link").setAttribute("aria-checked", String(plugged));
    if (!plugged) {
      engine.pet_offline(clock);
      log("USB · 已断开");
      active = "";
    } else {
      beat = -Infinity;
      log("USB · 已连接");
    }
    $("link-label").textContent = plugged ? "电脑联动" : "独立宠物";
    for (const id of ["lock", "cpu", "gpu", "progress", "queue"])
      $(id).disabled = !plugged;
    choose(tab);
  };
  $("send").onsubmit = (e) => {
    e.preventDefault();
    auto();
    wire($("raw").value);
  };
  const screen = $("screen");
  const coords = (e) => {
    const r = screen.getBoundingClientRect();
    return [
      Math.round(((e.clientX - r.left) * 320) / r.width),
      Math.round(((e.clientY - r.top) * 172) / r.height),
    ];
  };
  let pointer = null;
  screen.onpointerdown = (e) => {
    if (pointer !== null) return;
    preview = -1;
    pointer = e.pointerId;
    screen.setPointerCapture(pointer);
    engine.pet_contact(1, ...coords(e), clock);
  };
  screen.onpointermove = (e) => {
    if (pointer === e.pointerId) engine.pet_contact(1, ...coords(e), clock);
  };
  screen.onpointerup = (e) => {
    if (pointer === e.pointerId) {
      engine.pet_contact(0, ...coords(e), clock);
      pointer = null;
    }
  };
  screen.onpointercancel = () => {
    pointer = null;
    engine.pet_cancel_touch();
  };
  screen.onkeydown = (e) => {
    if ([" ", "ArrowLeft", "ArrowRight"].includes(e.key)) {
      e.preventDefault();
      preview = -1;
      engine.pet_contact(1, 160, 85, clock);
      engine.pet_contact(
        0,
        e.key === " " ? 160 : e.key === "ArrowLeft" ? 85 : 235,
        85,
        clock,
      );
    }
  };
  function loop(t) {
    clock += Math.min(200, t - last) * Number($("speed").value);
    last = t;
    if (plugged && clock - beat >= 2000) {
      post({ type: "heartbeat" });
      system();
      beat = clock;
    }
    if (clock - lastFrame >= 32) {
      draw(engine, clock, ctx, frame);
      lastFrame = clock;
      const f = engine.pet_face(),
        online = engine.pet_online(),
        p = engine.pet_page();
      const summary = [f, online, p, preview].join(",");
      if (summary !== lastSummary) {
        $("readout").textContent =
          ["宠物", "任务", "负载"][p] + "页 · " + expressions[f];
        $("connection").textContent = online ? "USB 已连接" : "独立模式";
        $("dot").style.background = online ? "#4da27d" : "#d0874f";
        faceButtons.forEach((b, i) => {
          b.classList.toggle("active", i === f);
          b.setAttribute("aria-pressed", String(i === preview));
        });
        lastSummary = summary;
      }
    }
    requestAnimationFrame(loop);
  }
  choose(tab);
  requestAnimationFrame(loop);
}
loadPet().catch((e) => {
  $("readout").textContent = "加载失败，请使用本地 HTTP 服务或离线单文件版。";
  console.error(e);
});
