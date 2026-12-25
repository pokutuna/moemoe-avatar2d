// ビューア: 入力源 → FaceFrame → Mapper → AvatarParams → キーの絵 → 変形して混ぜる → 仕上げ

import { PARAMS, lerp } from "./params.js";
import { Mapper } from "./mapper.js";
import {
  SliderSource,
  EmulatorSource,
  CameraSource,
  MicMouth,
  VOWELS,
} from "./sources.js";
import { VtsSource } from "./vts.js";
import { makeMatte } from "./matte.js";
import { loadBundle, locate, projectTo, drawParts, rimsAt, ponytailAt, neckAt } from "./rig.js";
import { Renderer } from "./renderer.js";
import { Ponytail } from "./ponytail.js";
import { ColorFade, SimplexHold } from "./colorfade.js";
import { EXPRESSIONS, ExpressionState } from "./expression.js";

const $ = (id) => document.getElementById(id);
const DEG = Math.PI / 180;

// ---- スライダー (入力源 slider の値) ----
const SLIDERS = [
  ["yaw", "左右の向き (度)", -60, 60, 1, 0],
  ["pitch", "上下の向き (度)", -20, 20, 1, 0],
  ["roll", "傾き (度)", -20, 20, 1, 0],
  ["blinkL", "まばたき 画面左の目", 0, 1, 0.01, 0],
  ["blinkR", "まばたき 画面右の目", 0, 1, 0.01, 0],
  ["jaw", "口の開き (jawOpen)", 0, 0.7, 0.01, 0],
  ["pucker", "すぼめ (mouthPucker)", 0, 1, 0.01, 0],
  ["gazeX", "視線 左右", -1, 1, 0.01, 0],
  ["gazeY", "視線 上下", -1, 1, 0.01, 0],
];
const sliderBox = $("sliders");
for (const [id, label, min, max, step, val] of SLIDERS) {
  const l = document.createElement("label");
  l.innerHTML = `<span>${label} <output id="${id}V"></output></span><input id="${id}" type="range" min="${min}" max="${max}" step="${step}" value="${val}">`;
  sliderBox.append(l);
}
const sliderValue = (id) => Number($(id).value);

// 母音のボタン: 口のスライダーを、いまの Mapper の設定でその母音の形になる値にする
{
  const row = document.createElement("div");
  row.className = "vowels";
  for (const v of ["", "a", "i", "u", "e", "o"]) {
    const b = document.createElement("button");
    b.textContent = v ? "あいうえお"["aiueo".indexOf(v)] : "閉じ";
    b.addEventListener("click", () => {
      const o = app.mapper.opts,
        t = v ? VOWELS[v] : { open: 0, round: 0 };
      const set = (id, x) => {
        $(id).value = x;
        $(id).dispatchEvent(new Event("input"));
      };
      set("jaw", t.open ? t.open / o.mouthGain + o.mouthFloor : 0);
      set("pucker", t.round / o.shapeGain);
    });
    row.append(b);
  }
  $("jaw").closest("label").before(row);
}

// 表情のボタン (数字キー 1〜6 でも切り替える)
{
  const box = $("expressions");
  const names = Object.keys(EXPRESSIONS);
  const select = (name) => {
    app.expr.set(name);
    remember("expression", name);
    for (const b of box.querySelectorAll("button"))
      b.setAttribute("aria-pressed", String(b.dataset.name === name));
  };
  names.forEach((name, i) => {
    const b = document.createElement("button");
    b.textContent = `${i + 1} ${EXPRESSIONS[name].label}`;
    b.dataset.name = name;
    b.addEventListener("click", () => select(name));
    box.append(b);
  });
  addEventListener("keydown", (e) => {
    if (e.target.closest?.("input, select, textarea")) return;
    const n = Number(e.key);
    if (n >= 1 && n <= names.length) select(names[n - 1]);
  });
  queueMicrotask(() => select(names.includes(saved.expression) ? saved.expression : "neutral"));
}

// ---- 設定を覚える ----
// 束を替えるとページを開き直すので、変えた設定はこのタブの間だけ sessionStorage に残す。
// 単体の遊び (simplexHold) は束ごとに決めるので残さない
const STORE = "007-viewer";
const saved = JSON.parse(sessionStorage.getItem(STORE) ?? "{}");
function remember(key, value) {
  saved[key] = value;
  sessionStorage.setItem(STORE, JSON.stringify(saved));
}
const SKIP = new Set(["simplexHold", "bundle"]);
const controls = [...document.querySelectorAll("aside input[id], aside select[id]")].filter(
  (e) => !SKIP.has(e.id),
);
for (const e of controls) {
  const v = saved[`#${e.id}`];
  if (v !== undefined) e.type === "checkbox" ? (e.checked = v) : (e.value = v);
  e.addEventListener("change", () => remember(`#${e.id}`, e.type === "checkbox" ? e.checked : e.value));
  e.addEventListener("input", () => remember(`#${e.id}`, e.type === "checkbox" ? e.checked : e.value));
}
for (const d of document.querySelectorAll("aside details[id]")) {
  if (saved[`open:${d.id}`] !== undefined) d.open = saved[`open:${d.id}`];
  d.addEventListener("toggle", () => remember(`open:${d.id}`, d.open));
}
$("reset").addEventListener("click", () => {
  sessionStorage.removeItem(STORE);
  location.reload();
});

// スライダーの値を横に出す。ダブルクリックで既定の値に戻す
for (const inp of document.querySelectorAll("aside input[type=range]")) {
  const show = () => {
    const o = $(`${inp.id}V`);
    if (o) o.textContent = inp.value;
  };
  inp.addEventListener("input", show);
  inp.addEventListener("dblclick", () => {
    inp.value = inp.defaultValue;
    inp.dispatchEvent(new Event("input"));
  });
  show();
}

// 入力源のボタンと、入力源ごとの設定の出し分け
function syncSourceUI() {
  const v = $("source").value;
  for (const b of $("sourceSeg").querySelectorAll("button"))
    b.setAttribute("aria-pressed", String(b.dataset.value === v));
  for (const box of document.querySelectorAll("[data-source]")) box.hidden = box.dataset.source !== v;
  updateVideo();
}
for (const b of $("sourceSeg").querySelectorAll("button"))
  b.addEventListener("click", () => {
    if ($("source").value === b.dataset.value) return;
    $("source").value = b.dataset.value;
    $("source").dispatchEvent(new Event("change"));
  });
// カメラの映像はカメラを使っていて「映像を出す」が入っているときだけ見せる
function updateVideo() {
  const on = $("source").value === "camera" && !!app.sources.camera && $("showVideo").checked;
  $("video").classList.toggle("off", !on);
}
$("showVideo").addEventListener("change", updateVideo);

// 束の説明
function showBundleDesc() {
  $("bundleDesc").textContent = $("bundle").selectedOptions[0]?.dataset.desc ?? "";
}

// ---- 状態 ----
const app = {
  bundle: null,
  renderer: null,
  mapper: new Mapper(),
  sources: {
    emulator: new EmulatorSource(),
    slider: new SliderSource(sliderValue),
    camera: null,
    vts: new VtsSource({
      port: Number(new URLSearchParams(location.search).get("vtsPort")) || undefined,
      onStatus: (s) => ($("status").textContent = s),
    }),
  },
  source: null,
  mic: null,
  tail: new Ponytail(),
  fade: new ColorFade(),
  hold: new SimplexHold(),
  expr: new ExpressionState(),
  frame: null,
  params: null,
  last: 0,
  fps: 0,
};
window.app = app; // デバッグ用

const show = () => ({ eyes: true, mouth: true });

let wanted = null; // 最後に選ばれた入力源。読み込み中に替えられたら、古いほうは捨てる
let camera = null;
async function setSource(name) {
  wanted = name;
  $("status").textContent = "";
  // VTube Studio が同じカメラを使えるように、離れたらカメラを放す
  if (name !== "camera") camera?.stop();
  if (name === "camera" && (!app.source || app.source !== camera)) {
    $("status").textContent = "カメラと顔のモデルを読み込み中…";
    camera ??= new CameraSource($("video"));
    try {
      await camera.start();
      if (wanted !== "camera") return camera.stop();
      app.sources.camera = camera;
      $("status").textContent = "正面を向いて「いまを正面にする」を押す";
    } catch (e) {
      if (wanted !== "camera") return;
      $("status").textContent = `カメラを使えない: ${e.message}`;
      $("source").value = app.source?.name ?? "emulator";
      remember("#source", $("source").value);
      syncSourceUI();
      return;
    }
  }
  // 正面の基準は入力源ごとのもの。VTS の接続は、選んでいる間だけ
  if (app.source && app.source !== app.sources[name]) app.mapper.neutral = { yaw: 0, pitch: 0, roll: 0 };
  if (app.source === app.sources.vts) app.sources.vts.stop();
  app.source = app.sources[name];
  if (name === "vts") app.sources.vts.start();
  // スライダーは手で動かすとき以外はなめらかにする
  app.mapper.opts.smoothing = name !== "slider";
  app.mapper.opts.mirror = $("mirror").checked && name === "camera";
  syncSourceUI();
}

// 瞳と口を描く透明なキャンバス (画面の座標)
const parts = document.createElement("canvas");

/** 単体のキーの値を重みで混ぜる (f は key → [x, y] | null) */
function blendKeys(loc, f) {
  let sw = 0,
    x = 0,
    y = 0;
  loc.simplex.keys.forEach((k, i) => {
    const w = loc.weights[i],
      v = f(app.bundle.keys[k]);
    if (!v || w <= 0) return;
    sw += w;
    x += v[0] * w;
    y += v[1] * w;
  });
  return sw > 0 ? [x / sw, y / sw] : null;
}

function headEllipse(loc) {
  const S = app.bundle.size;
  const eyes = blendKeys(loc, (k) => {
    const es = k.eyes.filter(Boolean);
    if (!es.length) return null;
    return [
      es.reduce((a, e) => a + e.center[0], 0) / es.length,
      es.reduce((a, e) => a + e.center[1], 0) / es.length,
    ];
  }) ?? [S / 2, S / 2];
  const mouth = blendKeys(loc, (k) => k.mouth && k.mouth.mid) ?? [
    S / 2,
    S * 0.69,
  ];
  const ry = Math.max(80, (mouth[1] - eyes[1]) * 1.9);
  return {
    c: [lerp(eyes[0], mouth[0], 0.5), lerp(eyes[1], mouth[1], 0.3)],
    r: [ry * 1.25, ry],
  };
}

function rotateAround(p, c, a) {
  const s = Math.sin(a),
    co = Math.cos(a),
    dx = p[0] - c[0],
    dy = p[1] - c[1];
  return [c[0] + co * dx - s * dy, c[1] + s * dx + co * dy];
}

function frame(now) {
  requestAnimationFrame(frame);
  const B = app.bundle;
  if (!B || !app.source) return;
  const dt = app.last ? (now - app.last) / 1000 : 0;
  app.last = now;
  if (dt > 0) app.fps = lerp(app.fps, 1 / dt, 0.05);

  // 入力 → 値
  let f = app.source.read(now);
  if (app.mic) f = app.mic.apply(f);
  app.frame = f;
  const p = app.mapper.map(f);
  app.params = p;

  // 向き → 単体と重み → 瞳と口
  // 単体は遊びを持たせて選び、替わったら前の単体の絵を時間で溶かす (colorfade.js)
  let loc, prevLoc = null;
  const hold = $("simplexHold").checked;
  if (hold) {
    const h = app.hold.step(B, p.yaw, p.pitch, dt, locate, projectTo);
    loc = h.loc;
    if (h.prev) prevLoc = { ...h.prev, a: h.a };
  } else loc = locate(B, p.yaw, p.pitch);
  app.loc = loc;
  const keys = loc.simplex.keys.map((k) => B.keys[k]);
  const masks = keys.map((key, i) =>
    $("ponytail").checked && key.ponytail && loc.weights[i] > 1e-4 ? key.ponytail.img : null,
  );
  const fadeWeights = $("fade").checked
    ? app.fade.step(loc.simplex.keys, loc.weights, [p.yaw, p.pitch], dt)
    : null;
  const blendSharp = Number($("blendSharp").value);
  const prev = prevLoc && {
    simplex: prevLoc.simplex,
    weights: prevLoc.weights,
    shapeWeights: prevLoc.shape,
    colorWeights: sharpen(prevLoc.weights, blendSharp),
    fadeWeights: fadeWeights && app.fade.weightsFor(prevLoc.simplex.keys),
    keys: prevLoc.simplex.keys.map((k) => B.keys[k]),
    a: prevLoc.a,
  };
  // 瞳・口・首・おさげの位置は、遊びを持たせない単体 (向きを含む単体) の重みで混ぜる。
  // 部品の位置はキーごとに 1 つなので、単体をまたいでも途切れない (遊びの単体を延ばして使うと、替わるときに跳ぶ)
  const at = hold ? locate(B, p.yaw, p.pitch) : loc;
  const ex = app.expr.step(dt);
  const rims = $("glasses").checked ? rimsAt(B, at) : null;
  drawParts(parts.getContext("2d"), B, at, p, show(), ex, rims);

  // 首の付け根 (roll の軸)。口の中央から下へ (あごの下)
  const mouth = neckAt(B, at);
  const neck = [mouth[0], mouth[1] + B.size * 0.15];
  const roll = p.roll * DEG;
  let tail = null;
  const t = $("ponytail").checked ? ponytailAt(B, at) : null;
  if (t) {
    const rootOnScreen = rotateAround(t.root, neck, roll);
    const len = Math.hypot(t.tip[0] - t.root[0], t.tip[1] - t.root[1]);
    app.tail.step(rootOnScreen[0], len, roll, dt);
    tail = { ...t, th1: app.tail.th1, th2: app.tail.th2 };
  }
  app.renderer.draw({
    simplex: loc.simplex,
    weights: loc.weights,
    shapeWeights: loc.shape,
    colorWeights: sharpen(loc.weights, blendSharp),
    keys,
    parts,
    glasses: $("glasses").checked,
    glassesCut: rims?.span,
    masks,
    tail,
    roll,
    neck,
    pitch:
      $("pitchApprox").checked && !B.hasPitch ? p.pitch / PARAMS.pitch.max : 0,
    head: headEllipse(at),
    showMap: $("showMap").checked,
    warp: $("warp").checked,
    margin: Number($("margin").value),
    matte: app.matteReady && $("bg").value !== "white",
    inkSharp: Number($("inkSharp").value),
    occSharp: Number($("occSharp").value),
    fadeWeights,
    prev,
  });

  // 表示
  if (Math.floor(now / 100) !== Math.floor((now - dt * 1000) / 100)) {
    $("fps").textContent = `${app.fps.toFixed(0)} fps`;
    if (!$("paramsBox").open) return;
    const keys = loc.simplex.keys
      .map((k, i) => `${B.keys[k].pose[0]}°×${loc.weights[i].toFixed(2)}`)
      .join(" + ");
    $("readout").textContent =
      Object.entries(p)
        .map(([k, v]) => `${k.padEnd(10)} ${v.toFixed(2).padStart(7)}`)
        .join("\n") +
      `\n\nキー       ${keys}\nおさげ     ${tail ? (tail.th1 / DEG).toFixed(1) + "° / " + (tail.th2 / DEG).toFixed(1) + "°" : "-"}`;
  }
}

// ---- 背景と配信向けの表示 ----
// 白以外を選んだら、キーごとの切り抜きを一度だけ作る (101 キーで 1〜2 秒)。できるまでは白のまま
let matting = null;
async function prepareMattes() {
  const keys = app.bundle.keys;
  // 画面の描き直しに順番を譲る。setTimeout は隠れたタブで 1 秒に遅くなるので使わない
  const yieldNow = () =>
    new Promise((r) => {
      const c = new MessageChannel();
      c.port1.onmessage = r;
      c.port2.postMessage(0);
    });
  for (let i = 0; i < keys.length; i++) {
    keys[i].matteImg = makeMatte(keys[i].baseImg);
    if (i % 8 === 7) {
      $("status").textContent = `背景を切り抜いている… ${i + 1}/${keys.length}`;
      await yieldNow();
    }
  }
  $("status").textContent = "";
  app.matteReady = true;
}
const BG = { white: "#fff", transparent: "", green: "#00ff00", blue: "#0000ff" };
async function setBackground() {
  if ($("bg").value !== "white" && !app.matteReady) {
    $("view").style.visibility = "hidden"; // 白い背景の絵を一瞬出さない
    try {
      await (matting ??= prepareMattes());
    } finally {
      $("view").style.visibility = "";
    }
  }
  const name = $("bg").value;
  $("view").style.background = BG[name] ?? "";
  $("view").classList.toggle("checker", name === "transparent");
}
function showUi(on) {
  document.body.classList.toggle("stage-only", !on);
  document.documentElement.classList.toggle("stage-only", !on);
}
$("bg").addEventListener("change", setBackground);
$("hideUi").addEventListener("click", () => showUi(false));
addEventListener("keydown", (e) => {
  if (e.key === "h" && !e.metaKey && !e.ctrlKey && !e.altKey) showUi(document.body.classList.contains("stage-only"));
});

async function main() {
  // 束の切り替え。ページを開き直す (表情・入力の設定は既定に戻る)
  const sel = $("bundle");
  const cur = new URLSearchParams(location.search).get("bundle") ?? sel.options[0].value;
  if (![...sel.options].some((o) => o.value === cur)) sel.add(new Option(cur, cur));
  sel.value = cur;
  showBundleDesc();
  sel.addEventListener("change", () => {
    const q = new URLSearchParams(location.search);
    q.set("bundle", sel.value);
    location.search = q.toString();
  });
  try {
    // ?bundle=out/<名前>/bundle/manifest.json で別のキャラ・服の束を開く
    app.bundle = await loadBundle(cur);
  } catch (e) {
    $("status").textContent =
      `バンドルを読めない (build/bundle.py を先に実行): ${e.message}`;
    return;
  }
  const B = app.bundle;
  // 全キーで 1 つのメッシュを共有する束 (009 の shared.py) は、単体の境でも形が続くので単体の遊びを使わない
  // (遊びは動かしたときに形を遅らせて跳ばせる)。単体ごとに別のメッシュを持つ束では、遊びが無いと
  // 正面の高さで揺れたときに上下のメッシュが入れ替わり続けて線がちらつくので使う
  $("simplexHold").checked = !B.shared_mesh;
  parts.width = parts.height = B.size;
  const cv = $("view");
  cv.width = cv.height = B.size;
  app.renderer = new Renderer(cv, B.size);
  app.mapper.setRange({ yaw: B.range.yaw });
  $("yaw").min = B.range.yaw[0];
  $("yaw").max = B.range.yaw[1];
  $("info").textContent =
    `キー ${B.keys.length} 枚 (yaw ${B.range.yaw.join("〜")}°${B.hasPitch ? `, pitch ${B.range.pitch.join("〜")}°` : ""})`;
  if (B.hasPitch) $("pitchApproxRow").hidden = $("pitchApproxHint").hidden = true;

  // 口の感度・追う速さ
  const mouthOpts = () => {
    const o = app.mapper.opts;
    o.mouthGain = Number($("mouthGain").value);
    o.mouthFloor = Number($("mouthFloor").value);
    o.shapeGain = Number($("shapeGain").value);
    app.mapper.setMouthSpeed(Number($("mouthSpeed").value));
  };
  for (const id of ["mouthGain", "mouthFloor", "mouthSpeed", "shapeGain"])
    $(id).addEventListener("input", mouthOpts);
  mouthOpts();
  const fadeOpts = () => {
    app.fade.opts.fadeTime = Number($("fadeTime").value);
    app.fade.opts.hold = Number($("fadeHold").value);
    app.hold.opts.fadeTime = Number($("fadeTime").value);
    app.hold.opts.holdDeg = Number($("simplexHoldDeg").value);
  };
  for (const id of ["fadeTime", "fadeHold", "simplexHoldDeg"]) $(id).addEventListener("input", fadeOpts);
  fadeOpts();
  const gain = () => (app.tail.opts.gain = Number($("tailGain").value));
  $("tailGain").addEventListener("input", gain);
  gain();
  $("source").addEventListener("change", (e) => setSource(e.target.value));
  $("mirror").addEventListener("change", () => setSource($("source").value));
  for (const id of ["calibrate", "vtsCalibrate"])
    $(id).addEventListener("click", () => {
      if (app.frame?.confidence >= 0.3) app.mapper.calibrate(app.frame);
    });
  const vtsOpts = () => {
    app.sources.vts.gain = Number($("vtsGain").value);
    app.sources.vts.flip = $("vtsFlip").checked;
  };
  for (const id of ["vtsGain", "vtsFlip"]) $(id).addEventListener("input", vtsOpts);
  vtsOpts();
  $("talk").addEventListener(
    "change",
    (e) => (app.sources.emulator.talk = e.target.checked),
  );
  $("amount").addEventListener(
    "input",
    (e) => (app.sources.emulator.amount = Number(e.target.value)),
  );
  $("mic").addEventListener("change", async (e) => {
    if (e.target.checked) {
      const m = new MicMouth();
      try {
        await m.start();
        app.mic = m;
      } catch (err) {
        $("status").textContent = `マイクを使えない: ${err.message}`;
        e.target.checked = false;
      }
    } else {
      app.mic?.stop?.();
      app.mic = null;
    }
  });
  app.sources.emulator.talk = $("talk").checked;
  app.sources.emulator.amount = Number($("amount").value);
  if ($("mic").checked) $("mic").dispatchEvent(new Event("change"));
  // ?input=vts で入力源を指定して開く (OBS のブラウザソース用)
  const input = new URLSearchParams(location.search).get("input");
  if (input && [...$("source").options].some((o) => o.value === input)) $("source").value = input;
  syncSourceUI();
  await setSource($("source").value);
  // ?bg=transparent|green|blue|white、?ui=0 で操作欄を隠して開く (OBS のブラウザソース用)
  const q = new URLSearchParams(location.search);
  if (q.get("bg") in BG) $("bg").value = q.get("bg");
  if (q.get("ui") === "0") showUi(false);
  requestAnimationFrame(frame);
  await setBackground();
}

main();

/** 重みを γ 乗して足して 1 に戻す。γ = 1 でそのまま。大きいほど一番近いキーの色が勝つ */
function sharpen(w, gamma) {
  const v = w.map((x) => Math.max(0, x) ** gamma);
  const sum = v.reduce((a, b) => a + b, 0) || 1;
  return v.map((x) => x / sum);
}
