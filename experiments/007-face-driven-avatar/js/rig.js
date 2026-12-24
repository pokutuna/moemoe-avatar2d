// バンドル (build/bundle.py の出力) の読み込み、向きからキーと重みを選ぶ、キーの絵を組み立てる。
// GL は使わない。組み立てた絵 (キーの座標のまま) を renderer.js がメッシュで変形して混ぜる。

import { lerp, lerp2 } from "./params.js";

const loadImage = (src) =>
  new Promise((ok, ng) => {
    const im = new Image();
    im.onload = () => ok(im);
    im.onerror = () => ng(new Error(`読めない: ${src}`));
    im.src = src;
  });

/**
 * 目を囲むレンズを眼鏡の層の不透明度から測る: [左, 上, 右, 下, 枠の上辺の外側] (束の座標)。
 * 目の中心から上下左右へたどり、最初に当たる枠の内側の端。上は枠を抜けた所 (外側) も。
 * 眼鏡が無い・枠に当たらない向きは、目の枠 (rect) を少し広げた値で代える
 */
function measureLens(k, e) {
  const [x, y, w, h] = e.rect;
  const fb = [x - w * 0.3, y - h * 0.25, x + w * 1.3, y + h * 1.2, y - h * 0.45];
  if (k.rims) return rimLens(k.rims.v, e.center, k.rims.width) ?? fb;
  const g = k.glasses;
  if (!g?.img) return fb;
  const [gx, gy, gw, gh] = g.rect;
  const c = document.createElement("canvas");
  c.width = gw;
  c.height = gh;
  const cx2 = c.getContext("2d", { willReadFrequently: true });
  cx2.drawImage(g.img, 0, 0, gw, gh);
  const a = cx2.getImageData(0, 0, gw, gh).data;
  const op = (px, py) =>
    px >= 0 && py >= 0 && px < gw && py < gh && a[(py * gw + px) * 4 + 3] > 128;
  const ex = Math.round(e.center[0] - gx),
    ey = Math.round(e.center[1] - gy);
  const walk = (dx, dy) => {
    let px = ex,
      py = ey;
    for (let n = 0; n < 400; n++, px += dx, py += dy) {
      if (px < 0 || py < 0 || px >= gw || py >= gh) return null;
      if (op(px, py)) return [px, py];
    }
    return null;
  };
  const up = walk(0, -1),
    dn = walk(0, 1),
    lf = walk(-1, 0),
    rt = walk(1, 0);
  if (!up || !dn || !lf || !rt) return fb;
  let ft = up[1];
  while (ft > 0 && op(ex, ft - 1)) ft--;
  return [lf[0] + 1 + gx, up[1] + 1 + gy, rt[0] + gx, dn[1] + gy, ft + gy];
}

// ---- 眼鏡の枠 ----
// 枠を値で持つ束 (011 の bake.py --rims) では、枠とブリッジも瞳や口と同じく、値をキーの重みで混ぜて画面の座標で描く。
// 絵をメッシュで寄せると、顔の輪郭の外に出る奥の枠は対応点が粗くてにじむ。つるだけは絵のまま、眼鏡の層に残っている

/** 枠の曲線 (角の丸い楕円) の点。v = [中心 x, y, 半径 x, y, 傾き, 角ばり]。角ばり 2 で楕円 */
function rimCurve([cx, cy, rx, ry, rot, sq], n = 120) {
  const co = Math.cos(rot),
    si = Math.sin(rot);
  const pw = (t) => Math.sign(t) * Math.abs(t) ** (2 / sq);
  return Array.from({ length: n }, (_, i) => {
    const t = (i / n) * Math.PI * 2;
    const x = rx * pw(Math.cos(t)),
      y = ry * pw(Math.sin(t));
    return [cx + co * x - si * y, cy + si * x + co * y];
  });
}

/** 閉じた折れ線が、座標 a (0: x, 1: y) = v の直線と交わる所の、もう一方の座標 (小さい順) */
function crossings(pts, a, v) {
  const out = [];
  pts.forEach((p, i) => {
    const q = pts[(i + 1) % pts.length];
    if (p[a] < v !== q[a] < v) out.push(lerp(p[1 - a], q[1 - a], (v - p[a]) / (q[a] - p[a])));
  });
  return out.sort((x, y) => x - y);
}

/** measureLens と同じ値を、枠の値から求める。目の中心を囲む枠が無ければ null */
function rimLens(rims, c, width) {
  for (const v of rims) {
    const pts = rimCurve(v);
    const xs = crossings(pts, 1, c[1]),
      ys = crossings(pts, 0, c[0]);
    const h = width / 2;
    if (xs.length < 2 || ys.length < 2) continue;
    const [l, r, t, b] = [xs[0], xs.at(-1), ys[0], ys.at(-1)];
    if (l + h < c[0] && c[0] < r - h && t + h < c[1] && c[1] < b - h) return [l + h, t + h, r - h, b - h, t - h];
  }
  return null;
}

/** 向きでの枠 2 つとブリッジの線。枠の値が無い束では null */
export function rimsAt(bundle, loc) {
  if (!bundle.rims) return null;
  const b = blend(bundle, loc, (k) => k.rims);
  if (!b) return null;
  const v = [0, 1].map((s) => b.mix((r) => r.v[s]));
  const curves = v.map((x) => rimCurve(x));
  // ブリッジ: 左の枠の右側と右の枠の左側を、同じ高さで結ぶ
  const y = (v[0][1] + v[1][1]) / 2 + b.mix((r) => r.bridge);
  const x0 = crossings(curves[0], 1, y).at(-1),
    x1 = crossings(curves[1], 1, y)[0];
  const xs = curves.map((c) => c.map((p) => p[0]));
  // 横を向くと、奥のレンズ越しに奥のつるが見える。その側だけ、切る位置を枠の端からレンズの中央へ 15°〜25° の間でずらす
  const yaw = blend(bundle, loc, (k) => k.pose).mix((q) => q[0]);
  const far = Math.min(Math.max((Math.abs(yaw) - 15) / 10, 0), 1);
  const toCenter = (edge, s) => edge + (v[s][0] - edge) * far;
  const left = Math.min(...xs[0]),
    right = Math.max(...xs[1]);
  return {
    curves,
    bridge: x0 != null && x1 != null && x0 < x1 ? [[x0, y], [x1, y]] : null,
    // つるの絵はこの範囲の外側だけに描く (renderer.js)。手前側は枠の線の芯まで
    span: yaw < 0 ? [toCenter(left, 0), right] : [left, toCenter(right, 1)],
  };
}

/** 枠とブリッジを描く。瞳・眉・記号より手前なので、drawParts の最後に呼ぶ */
function drawRims(ctx, rims, { width, bridge_width }, line) {
  ctx.globalAlpha = 1;
  ctx.strokeStyle = line;
  ctx.lineJoin = "round";
  ctx.lineCap = "butt";
  if (rims.bridge) {
    ctx.lineWidth = bridge_width;
    ctx.beginPath();
    ctx.moveTo(...rims.bridge[0]);
    ctx.lineTo(...rims.bridge[1]);
    ctx.stroke();
  }
  ctx.lineWidth = width;
  for (const c of rims.curves) {
    ctx.beginPath();
    c.forEach((p) => ctx.lineTo(...p));
    ctx.closePath();
    ctx.stroke();
  }
}

export async function loadBundle(url) {
  const res = await fetch(url);
  if (!res.ok) throw new Error(`${url}: ${res.status}`);
  const m = await res.json();
  const dir = url.replace(/[^/]*$/, "");
  await Promise.all(
    m.keys.map(async (k) => {
      const jobs = [loadImage(dir + k.base).then((im) => (k.baseImg = im))];
      for (const e of k.eyes)
        if (e) jobs.push(loadImage(dir + e.src).then((im) => (e.img = im)));
      if (k.glasses)
        jobs.push(
          loadImage(dir + k.glasses.src).then((im) => (k.glasses.img = im)),
        );
      if (k.ponytail)
        jobs.push(
          loadImage(dir + k.ponytail.mask).then((im) => (k.ponytail.img = im)),
        );
      await Promise.all(jobs);
      if (k.rims) k.rims.width = m.rims.width;
      for (const e of k.eyes) if (e) e.lens = measureLens(k, e);
    }),
  );
  // 密なメッシュ (009 の densify.py) は points / tris を別のバイナリに置く:
  // 点は 1/8 px の int16 (キー数 × 点数 × 2)、続けて三角形の頂点番号 uint16、あれば occ (uint8)
  await Promise.all(
    m.simplices.map(async (s) => {
      if (!s.mesh) {
        s.points = s.points.map((a) => Float32Array.from(a));
        s.tris = Uint16Array.from(s.tris);
        return;
      }
      const r = await fetch(dir + s.mesh.src);
      if (!r.ok) throw new Error(`${s.mesh.src}: ${r.status}`);
      const buf = await r.arrayBuffer();
      const n2 = s.mesh.n * 2;
      const pts = new Int16Array(buf, 0, s.keys.length * n2);
      s.points = s.keys.map((_, k) =>
        Float32Array.from(pts.subarray(k * n2, (k + 1) * n2), (v) => v / 8),
      );
      s.tris = new Uint16Array(buf.slice(pts.byteLength), 0, s.mesh.nt);
      // occ (あれば): 点ごとの「キーどうしで線が合わない」度合い。三角形の後ろ、4 バイト境界から uint8。
      // occ = true は点の数だけ (単体で 1 つ)、occ = "key" (009 の shared.py) はキー数 × 点数 (キーごと)。
      // どちらも点ごとに 3 つ並べ (キー 0, 1, 2)、シェーダが重みで混ぜる。単体で 1 つのものは 3 つに同じ値を入れる
      if (s.mesh.occ) {
        const off = pts.byteLength + Math.ceil((s.mesh.nt * 2) / 4) * 4;
        const n = s.mesh.n,
          K = s.mesh.occ === "key" ? s.keys.length : 1;
        const raw = new Uint8Array(buf, off, K * n);
        s.occ = new Float32Array(n * 3);
        for (let i = 0; i < n; i++)
          for (let k = 0; k < 3; k++) s.occ[i * 3 + k] = raw[Math.min(k, K - 1) * n + i] / 255;
      }
    }),
  );
  const ys = m.keys.map((k) => k.pose[0]),
    ps = m.keys.map((k) => k.pose[1]);
  m.range = {
    yaw: [Math.min(...ys), Math.max(...ys)],
    pitch: [Math.min(...ps), Math.max(...ps)],
  };
  m.hasPitch = m.range.pitch[1] - m.range.pitch[0] > 1;
  return m;
}

/**
 * 向き (yaw, pitch) を含む単体と、その中の重み (重心座標) を返す。
 * 外なら一番近い単体の境界に寄せる。単体は 2 キー (線分) か 3 キー (三角形)
 */
export function locate(bundle, yaw, pitch) {
  let best = null;
  for (const s of bundle.simplices) {
    const r = projectTo(bundle, s, yaw, pitch);
    if (!best || r.d < best.d - 1e-9) best = r;
  }
  return best;
}

/**
 * 単体 s の中で向きに一番近い点の重み (weights) と、そこまでの距離 d (度)。中なら d = 0。
 * raw は単体の外へ延ばした重み (負になりうる)。メッシュの形は重みに線形なので、少しの外なら raw で延ばして描ける
 */
export function projectTo(bundle, s, yaw, pitch) {
  const q = bundle.hasPitch ? [yaw, pitch] : [yaw, 0];
  const P = s.keys.map((k) => bundle.keys[k].pose);
  const w = s.keys.length === 2 ? segWeights(P, q) : triWeights(P, q);
  const raw = s.keys.length === 2 ? segWeights(P, q, false) : triWeights(P, q, false);
  const proj = P.reduce(
    (acc, p, i) => [acc[0] + p[0] * w[i], acc[1] + p[1] * w[i]],
    [0, 0],
  );
  return { simplex: s, weights: w, raw, d: Math.hypot(proj[0] - q[0], proj[1] - q[1]) };
}

/** clamp = false なら線分の外へ延ばした重み */
function segWeights([a, b], q, clamp = true) {
  const dx = b[0] - a[0],
    dy = b[1] - a[1];
  const t0 = ((q[0] - a[0]) * dx + (q[1] - a[1]) * dy) / (dx * dx + dy * dy);
  const t = clamp ? Math.max(0, Math.min(1, t0)) : t0;
  return [1 - t, t];
}

/** clamp = false なら三角形の外へ延ばした重心座標 */
function triWeights([a, b, c], q, clamp = true) {
  const v0 = [b[0] - a[0], b[1] - a[1]],
    v1 = [c[0] - a[0], c[1] - a[1]],
    v2 = [q[0] - a[0], q[1] - a[1]];
  const den = v0[0] * v1[1] - v1[0] * v0[1];
  let u = (v2[0] * v1[1] - v1[0] * v2[1]) / den,
    v = (v0[0] * v2[1] - v2[0] * v0[1]) / den;
  let w = [1 - u - v, u, v];
  if (!clamp || w.every((x) => x >= -1e-9)) return w;
  // 外: 3 辺それぞれへの射影のうち一番近いもの
  let best = null;
  for (const [i, j] of [
    [0, 1],
    [1, 2],
    [0, 2],
  ]) {
    const [s, t] = segWeights([[a, b, c][i], [a, b, c][j]], q);
    const P = [[a, b, c][i], [a, b, c][j]];
    const p = [P[0][0] * s + P[1][0] * t, P[0][1] * s + P[1][1] * t];
    const d = Math.hypot(p[0] - q[0], p[1] - q[1]);
    if (!best || d < best.d) {
      const ww = [0, 0, 0];
      ww[i] = s;
      ww[j] = t;
      best = { d, ww };
    }
  }
  return best.ww;
}

// ---- 瞳と口を描く (画面の座標で、混ぜた後に 1 回だけ) ----
// キーごとに描いてからメッシュで混ぜると、キー間の位置の差がそのまま二重の線になる。
// 部品の位置 (キーごとに測ったもの) を重みで混ぜれば、メッシュの頂点 Σ w P と同じ混ぜ方になる

const INSIDE = "#7b2a33",
  TONGUE = "#e98a90";
const rgb = (c) => `rgb(${c.map(Math.round).join(",")})`;

/** 単体のキーの値を重みで混ぜる。値が無いキーは除いて重みを配り直す。{v, sw} を返す (sw は値があったキーの重みの和) */
function blend(bundle, loc, get) {
  const items = [];
  loc.simplex.keys.forEach((k, i) => {
    const v = get(bundle.keys[k]);
    if (v != null && loc.weights[i] > 1e-4)
      items.push({ v, w: loc.weights[i] });
  });
  const sw = items.reduce((a, b) => a + b.w, 0);
  if (!items.length) return null;
  const mix = (f) => {
    const first = f(items[0].v);
    if (typeof first === "number")
      return items.reduce((a, it) => a + f(it.v) * it.w, 0) / sw;
    return first.map(
      (_, j) => items.reduce((a, it) => a + f(it.v)[j] * it.w, 0) / sw,
    );
  };
  return { items, sw, mix };
}

/**
 * @param {CanvasRenderingContext2D} ctx  バンドルと同じ大きさ。透明で描く
 * @param {import("./params.js").AvatarParams} p
 * @param {{eyes:boolean, mouth:boolean}} show
 * @param {import("./expression.js").Expression} ex  表情
 * @param {ReturnType<typeof rimsAt>} rims  眼鏡の枠。描かないときは null
 */
export function drawParts(ctx, bundle, loc, p, show, ex, rims = null) {
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.clearRect(0, 0, ctx.canvas.width, ctx.canvas.height);
  const lc = blend(bundle, loc, (k) => k.line_color);
  const line = rgb(lc ? lc.mix((v) => v) : [20, 20, 20]);
  const mb = blend(bundle, loc, (k) => k.mouth);
  const thick = mb ? mb.mix((m) => m.thickness) : 12;
  const mouthX = mb ? (mb.mix((m) => m.left)[0] + mb.mix((m) => m.right)[0]) / 2 : ctx.canvas.width / 2;
  // 目ごとの、顔の内側 (眉頭・目頭) の向き。もう片方の目の方。片目しか無ければ口の方
  const eyeC = [0, 1].map((i) => blend(bundle, loc, (k) => k.eyes[i])?.mix((e) => e.center));
  const inner = (i) => {
    const o = eyeC[1 - i];
    const c = eyeC[i];
    if (!c) return i === 0 ? 1 : -1;
    return Math.sign((o ? o[0] : mouthX) - c[0]) || (i === 0 ? 1 : -1);
  };
  if (show.eyes) for (const i of [0, 1]) drawBrow(ctx, bundle, loc, i, inner(i), ex, line);
  const eyeInfo = [];
  if (show.eyes)
    for (const i of [0, 1]) {
      const eb = blend(bundle, loc, (k) => k.eyes[i]);
      if (!eb) continue;
      const e = {
        rect: eb.mix((e) => e.rect),
        center: eb.mix((e) => e.center),
        w: eb.mix((e) => e.w),
        h: eb.mix((e) => e.h),
        lens: eb.mix((e) => e.lens),
        // 重いキーから順に重ね、あとのものほど薄く: 結果は Σ w img / Σ w
        imgs: [...eb.items]
          .sort((a, b) => b.w - a.w)
          .map((it) => ({ img: it.v.img, w: it.w })),
      };
      ctx.globalAlpha = 1;
      const alpha = Math.min(1, eb.sw * 1.5);
      drawEye(
        ctx,
        e,
        i === 0 ? p.blinkL : p.blinkR,
        p.gazeX,
        p.gazeY,
        line,
        thick,
        alpha,
        ex,
        inner(i),
      );
      eyeInfo.push({ e, alpha, inner: inner(i) });
    }
  if (show.mouth && mb) {
    const m = {
      left: mb.mix((m) => m.left),
      right: mb.mix((m) => m.right),
      mid: mb.mix((m) => m.mid),
      thickness: thick,
    };
    const mz = blend(bundle, loc, (k) => k.mouth?.muzzle);
    if (mz) {
      for (const k of ["n", "ml", "mr", "tl", "tr", "tb"]) m[k] = mz.mix((v) => v[k]);
      drawMuzzle(ctx, m, p.mouthOpen, p.mouthRound, p.yaw, line, ex.mouthCurve);
    } else drawMouth(ctx, m, p.mouthOpen, p.mouthRound, p.yaw, line, ex.mouthCurve);
  }
  drawMarks(ctx, eyeInfo, ex, line, thick);
  if (rims) drawRims(ctx, rims, bundle.rims, line);
  ctx.globalAlpha = 1;
}

// ---- 眉 ----
// 眉は build/brows.py で土台から消し、キーごとに芯の両端 a (眉頭), b (眉尻)、中ほどの点 mid、太さを持つ。
// 値をキーの重みで混ぜ、表情の分だけ回し・上下に動かし・反りを変えて、太い線で描き直す (口と同じ)

function drawBrow(ctx, bundle, loc, i, innerSign, ex, line) {
  const bb = blend(bundle, loc, (k) => k.brows?.[i]);
  if (!bb) return;
  const a = bb.mix((b) => b.a),
    b = bb.mix((b) => b.b),
    m = bb.mix((b) => b.mid),
    thick = bb.mix((b) => b.thick);
  const eb = blend(bundle, loc, (k) => k.eyes[i]);
  const eh = eb?.mix((e) => e.h) ?? 70;
  const c = [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2];
  // 反り: 弦の中点から mid へのずれ。平らにするほど縮める
  const sag = [(m[0] - c[0]) * (1 - ex.browFlat), (m[1] - c[1]) * (1 - ex.browFlat)];
  // 眉頭が画面の右 (innerSign > 0) なら、時計回り (canvas の + の角) で眉頭が下がる
  const t = ((ex.browTilt * Math.PI) / 180) * innerSign;
  const co = Math.cos(t),
    si = Math.sin(t);
  const dy = -ex.browLift * eh;
  const tf = (p) => {
    const x = p[0] - c[0],
      y = p[1] - c[1];
    return [c[0] + co * x - si * y, c[1] + si * x + co * y + dy];
  };
  let A = tf(a),
    B = tf(b),
    M = tf([c[0] + sag[0], c[1] + sag[1]]);
  // 下げても眼鏡の枠の上辺には触れさせない。表情の無い眉がもともと枠にかかる向きでは、それより下げない
  if (eb) {
    const limit = eb.mix((e) => e.lens[4]) - thick * 0.8;
    const low = (p, q, r) => curveBottom(p, q, r) + thick / 2;
    const allowed = Math.max(limit, low(a, b, m));
    const over = low(A, B, M) - allowed;
    if (over > 0) [A, B, M] = [A, B, M].map((p) => [p[0], p[1] - over]);
  }
  // 2 次ベジエが t = 0.5 で M を通る制御点
  const C = [2 * M[0] - (A[0] + B[0]) / 2, 2 * M[1] - (A[1] + B[1]) / 2];
  ctx.globalAlpha = Math.min(1, bb.sw * 1.5);
  ctx.strokeStyle = line;
  ctx.lineCap = "round";
  ctx.lineWidth = thick;
  ctx.beginPath();
  ctx.moveTo(...A);
  ctx.quadraticCurveTo(...C, ...B);
  ctx.stroke();
  ctx.globalAlpha = 1;
}

/** 両端 A, B を通り、t = 0.5 で M を通る 2 次ベジエのいちばん下 (y の最大) */
function curveBottom(A, B, M) {
  const cy = 2 * M[1] - (A[1] + B[1]) / 2;
  let y = Math.max(A[1], B[1]);
  for (let t = 0.1; t < 1; t += 0.1)
    y = Math.max(y, (1 - t) ** 2 * A[1] + 2 * (1 - t) * t * cy + t * t * B[1]);
  return y;
}

// ---- 記号 (怒りマーク・涙) ----

function drawMarks(ctx, eyes, ex, line, thick) {
  if (!eyes.length) return;
  ctx.lineCap = "round";
  ctx.lineJoin = "round";
  if (ex.anger > 0.01) {
    // 怒りマーク: 画面右の目の斜め上 (額の端)。4 つの弧が中心へふくらむ
    const it = eyes[eyes.length - 1];
    const { e } = it;
    const r = e.h * 0.42 * (0.6 + 0.4 * ex.anger);
    const x = e.center[0] + e.w * 1.25,
      y = e.center[1] - e.h * 2.1;
    ctx.globalAlpha = Math.min(1, ex.anger * 1.5);
    ctx.strokeStyle = "#e0333d";
    ctx.lineWidth = Math.max(4, thick * 0.55);
    for (const [sx, sy] of [
      [1, 1],
      [1, -1],
      [-1, 1],
      [-1, -1],
    ]) {
      ctx.beginPath();
      ctx.moveTo(x + sx * r * 0.25, y + sy * r);
      ctx.quadraticCurveTo(x + sx * r * 0.25, y + sy * r * 0.25, x + sx * r, y + sy * r * 0.25);
      ctx.stroke();
    }
  }
  if (ex.tear > 0.01) {
    // 涙: 目尻の下 (頬の上) のしずく
    for (const { e, alpha, inner } of eyes) {
      const r = e.h * 0.11;
      const x = e.center[0] - inner * e.w * 0.42,
        y = e.rect[1] + e.rect[3] + e.h * 0.28 + (1 - ex.tear) * e.h * -0.2;
      ctx.globalAlpha = alpha * Math.min(1, ex.tear * 1.5);
      ctx.beginPath();
      ctx.moveTo(x, y - r * 1.9);
      ctx.quadraticCurveTo(x + r * 1.1, y - r * 0.5, x + r, y);
      ctx.arc(x, y, r, 0, Math.PI);
      ctx.quadraticCurveTo(x - r * 1.1, y - r * 0.5, x, y - r * 1.9);
      ctx.closePath();
      ctx.fillStyle = "#8fd0f5";
      ctx.fill();
      ctx.strokeStyle = "#3a8fd0";
      ctx.lineWidth = Math.max(2.5, thick * 0.3);
      ctx.stroke();
    }
  }
  ctx.globalAlpha = 1;
}

/**
 * 瞳を下端を軸に縦につぶし、ほぼ閉じたら弧の線 (閉じた目) に替える。
 * 眼鏡は瞳より手前の層 (renderer が後から重ねる) なので、ここで何をしても枠は欠けない
 */
function drawEye(ctx, e, blink, gx, gy, line, thick, alpha, ex, innerSign) {
  const [x, y, w, h] = e.rect;
  const ox = gx * e.w * 0.12,
    oy = gy * e.h * 0.08;
  const open = 1 - blink;
  const bottom = y + h;
  const fade = Math.min(1, Math.max(0, (blink - 0.7) / 0.2)); // 0.7〜0.9 で閉じた線に替える
  const happy = Math.max(0, Math.min(1, ex.happy));
  const pupilA = alpha * (1 - fade) * (1 - happy);
  if (pupilA > 0.001) {
    const hh = h * Math.max(open, 0.08);
    const top = bottom - hh + oy * open;
    // 上まぶた: 瞳の上を、目頭か目尻へ傾いた線で隠す (怒り・ジト目・悲しみ)
    const lid = Math.max(0, Math.min(0.9, ex.lid));
    const cx = e.center[0] + ox;
    const slope = Math.tan((ex.lidTilt * Math.PI) / 180) * innerSign;
    const y0 = top + lid * hh;
    const lidY = (px) => y0 + (px - cx) * slope;
    ctx.save();
    if (lid > 0.001) {
      ctx.beginPath();
      ctx.moveTo(x - w, lidY(x - w));
      ctx.lineTo(x + 2 * w, lidY(x + 2 * w));
      ctx.lineTo(x + 2 * w, bottom + h);
      ctx.lineTo(x - w, bottom + h);
      ctx.closePath();
      ctx.clip();
    }
    let acc = 0;
    for (const it of e.imgs) {
      acc += it.w;
      ctx.globalAlpha = pupilA * (it.w / acc);
      ctx.drawImage(it.img, x + ox, top, w, hh);
    }
    if (ex.sparkle > 0.01) drawSparkle(ctx, x + ox + w / 2, top + hh / 2, w, h, hh / h, pupilA * ex.sparkle, ex.time ?? 0);
    ctx.restore();
    if (lid > 0.001) {
      // まぶたの線: 瞳より少し広い直線。傾けると端が枠の上に出るので、レンズの内側で切る。
      // 楕円は枠の太さの半分だけ広げる (はみ出した分は手前の眼鏡の層が隠す)
      const half = e.w * 0.62;
      const [l, t, r, b, ft] = e.lens;
      const m = (t - ft) / 2;
      ctx.save();
      ctx.beginPath();
      ctx.ellipse((l + r) / 2, (t + b) / 2, (r - l) / 2 + m, (b - t) / 2 + m, 0, 0, Math.PI * 2);
      ctx.clip();
      ctx.globalAlpha = pupilA * Math.min(1, lid * 5);
      ctx.lineCap = "round";
      ctx.lineWidth = Math.max(5, thick * 0.8);
      ctx.strokeStyle = line;
      ctx.beginPath();
      ctx.moveTo(cx - half, lidY(cx - half));
      ctx.lineTo(cx + half, lidY(cx + half));
      ctx.stroke();
      ctx.restore();
    }
  }
  if (happy > 0) {
    // 笑った閉じ目: 上にふくらむ弧
    const cx = e.center[0],
      cy = y + h * 0.62;
    const half = e.w * 0.6,
      sag = e.h * 0.13;
    ctx.globalAlpha = alpha * happy;
    ctx.lineCap = "round";
    ctx.lineWidth = Math.max(5, thick * 0.75);
    ctx.strokeStyle = line;
    ctx.beginPath();
    ctx.moveTo(cx - half, cy + sag * 0.6);
    ctx.quadraticCurveTo(cx, cy - sag * 2.0, cx + half, cy + sag * 0.6);
    ctx.stroke();
  }
  if (fade > 0 && happy < 1) {
    // 閉じた目: 下にふくらむ弧。太さは口の線と同じくらい
    const cx = e.center[0],
      cy = y + h * 0.72;
    const half = e.w * 0.6,
      sag = e.h * 0.12;
    ctx.globalAlpha = alpha * fade * (1 - happy);
    ctx.lineCap = "round";
    ctx.lineWidth = Math.max(5, thick * 0.75);
    ctx.strokeStyle = line;
    ctx.beginPath();
    ctx.moveTo(cx - half, cy - sag * 0.3);
    ctx.quadraticCurveTo(cx, cy + sag * 1.7, cx + half, cy - sag * 0.3);
    ctx.stroke();
  }
  ctx.globalAlpha = 1;
}

// ---- きらめき ----
// 瞳の上寄りに白い 4 つ角の星、星と対角の右下に小さい丸を 2 つ。位置は瞳の幅 w・高さ h に対する割合で置き、
// まばたきで瞳がつぶれる分 (sy) だけ縦に縮める。source-atop で描くので瞳の黒からはみ出さない。
// 瞳の上端は眼鏡の枠の下に隠れることがあり、上下もすぼまるので、星は中心のすぐ上に置く。
// 星だけ、約 1.6 秒の周期で大きさを ±12% 変えて瞬かせる

function drawSparkle(ctx, cx, cy, w, h, sy, alpha, time) {
  if (alpha < 0.001) return;
  ctx.save();
  ctx.globalCompositeOperation = "source-atop";
  ctx.globalAlpha = Math.min(1, alpha);
  ctx.fillStyle = "#fff";
  ctx.translate(cx, cy);
  ctx.scale(1, sy);
  // 星: 4 つの先を、中心寄りの制御点を通る 2 次ベジエでつなぐ (辺が内側にくぼむ)
  const R = Math.min(w, h) * 0.29 * (1 + 0.12 * Math.sin((time * 2 * Math.PI) / 1.6));
  const x0 = -w * 0.07,
    y0 = -h * 0.05;
  const k = R * 0.12;
  ctx.beginPath();
  ctx.moveTo(x0, y0 - R);
  ctx.quadraticCurveTo(x0 + k, y0 - k, x0 + R, y0);
  ctx.quadraticCurveTo(x0 + k, y0 + k, x0, y0 + R);
  ctx.quadraticCurveTo(x0 - k, y0 + k, x0 - R, y0);
  ctx.quadraticCurveTo(x0 - k, y0 - k, x0, y0 - R);
  ctx.fill();
  // 丸: 大きいものと、その左下の小さいもの
  for (const [dx, dy, r] of [
    [0.21, 0.24, 0.1],
    [0.05, 0.35, 0.055],
  ]) {
    ctx.beginPath();
    ctx.arc(dx * w, dy * h, r * w, 0, Math.PI * 2);
    ctx.fill();
  }
  ctx.restore();
}

// ---- 口の形 ----
// 口の形は 閉じ・あ・う の 3 つだけを持ち、開き o (0〜1) とすぼめ r (0〜1) で混ぜる。
// お は「開いてすぼめる」で、あ と う の中間として出る。い・え は小さく・中くらいに開いた あ で代わりにする
// (Live2D の口の開閉 × 口の変形と同じく、2 つのパラメータで足りる形にする)。
//
// 形は口の両端 L, R から作る座標で書く。原点は L, R の中点、x は L→R (両端が ±1)、y は下向き。
// s はキーの口の中央が両端の線からどれだけ下にあるか (元の絵の笑った口の反り)。
// 各形は、角 (±cx, cy)、上の線の中央の深さ du と制御点の x (ux)、下の線の中央の深さ dl と制御点の x (lx)。
// 上の線と下の線は、どちらも両端の角を結ぶ 3 次ベジエ曲線
const MOUTH_SHAPES = {
  //           cx     cy    ux    du        lx    dl
  N: (s) => [1.0, 0.0, 0.45, s, 0.45, s], // 閉じ: 元の絵の笑った線
  A: (s) => [0.72, 0.4, 0.72, -0.1, 0.72, 0.92], // あ: 大きく開いた丸い口 (角を高さの中ほどに置き、制御点の x を角と同じにして楕円に近づける)
  U: (s) => [0.38, 0.19, 0.38, -0.1, 0.38, 0.48], // う: 小さな楕円 (制御点の x を角と同じにすると楕円に近い)
};

/**
 * 開き o (0〜1) とすぼめ r (0〜1) から、口の形の値を混ぜる。
 * 閉じ → あ を o で混ぜ、そこから う へ r で寄せる。開いているときは う へ半分までしか寄せない
 * (o = 1, r = 1 が あ と う の中間 = お)
 */
export function mouthShape(o, r, s) {
  const N = MOUTH_SHAPES.N(s),
    A = MOUTH_SHAPES.A(s),
    U = MOUTH_SHAPES.U(s);
  // 下の線 (lx, dl) は開きに比例して下げ、角と上の線 (cx, cy, ux, du) は開きの 2 乗で寄せる。
  // 小さく開くあいだは元の絵の半月の形のまま開き、大きく開くと丸い口になる
  const o2 = o * o;
  const t = r * (1 - 0.5 * o);
  return N.map((v, i) => lerp(lerp(v, A[i], i < 4 ? o2 : o), U[i], t));
}

/**
 * 口を描く。両端 L, R と中央 mid はキーの口の値を混ぜたもの。
 * open 開き 0〜1、round すぼめ 0〜1。
 * yaw (度): 横を向くと両端の間が縮むので、縦の大きさは正面の幅に戻して決める
 */
function drawMouth(ctx, m, open, round, yaw, line, curve = 1) {
  const { left: L, right: R, mid: P } = m;
  const M = lerp2(L, R, 0.5);
  const dx = R[0] - L[0],
    dy = R[1] - L[1],
    len = Math.hypot(dx, dy);
  const half = len / 2;
  const ex = [dx / len, dy / len],
    ey = [-dy / len, dx / len];
  const vs = half / Math.max(0.55, Math.cos((yaw * Math.PI) / 180)); // 縦の単位
  // curve: 表情で閉じた口の反りを変える (1 で元の絵の笑った口、− でへの字)
  const s = (((P[0] - M[0]) * ey[0] + (P[1] - M[1]) * ey[1]) / vs) * curve;
  const [cx, cy, ux, du, lx, dl] = mouthShape(
    Math.max(0, Math.min(1, open)),
    Math.max(0, Math.min(1, round)),
    s,
  );
  const at = (x, y) => [
    M[0] + ex[0] * x * half + ey[0] * y * vs,
    M[1] + ex[1] * x * half + ey[1] * y * vs,
  ];
  // 中央の深さ d を通る 3 次ベジエの制御点の y: 中点 = (cy + 3c) / 4
  const cu = (4 * du - cy) / 3,
    cl = (4 * dl - cy) / 3;
  const Lc = at(-cx, cy),
    Rc = at(cx, cy);
  const upper = new Path2D();
  upper.moveTo(...Lc);
  upper.bezierCurveTo(...at(-ux, cu), ...at(ux, cu), ...Rc);
  const shape = new Path2D();
  shape.moveTo(...Lc);
  shape.bezierCurveTo(...at(-ux, cu), ...at(ux, cu), ...Rc);
  shape.bezierCurveTo(...at(lx, cl), ...at(-lx, cl), ...Lc);
  shape.closePath();

  ctx.lineCap = "round";
  ctx.lineJoin = "round";
  const lw = m.thickness * 0.95;
  ctx.lineWidth = lw;
  ctx.strokeStyle = line;
  const gap = (dl - du) * vs;
  if (gap < 1) {
    ctx.stroke(upper);
    return;
  }
  ctx.fillStyle = INSIDE;
  ctx.fill(shape);
  ctx.save();
  ctx.clip(shape);
  // 舌: 下の線の中央に寄せた楕円
  const T = at(0, dl);
  ctx.fillStyle = TONGUE;
  ctx.beginPath();
  ctx.ellipse(T[0], T[1], half * Math.min(cx, 0.75) * 0.75, gap * 0.42, Math.atan2(dy, dx), 0, Math.PI * 2);
  ctx.fill();
  ctx.restore();
  ctx.strokeStyle = line;
  ctx.lineWidth = lw;
  ctx.stroke(shape);
}

const MUZZLE_TONGUE = "#f0a596"; // flatten.py の TONGUE と同じ色

/** 鼻の下で山形になる口。閉じたときは元の絵の線をなぞり、開くと舌の下の線が下がる */
function drawMuzzle(ctx, m, open, round, yaw, line, curve = 1) {
  const o = Math.max(0, Math.min(1, open)),
    r = Math.max(0, Math.min(1, round));
  const half = (m.right[0] - m.left[0]) / 2;
  const vs = half / Math.max(0.55, Math.cos((yaw * Math.PI) / 180)); // 縦の単位
  // 表情で口の端を上下させる。鼻の下から離れた点ほど大きく動かし、すぼめると鼻の下へ寄せる
  const tf = (q) => {
    const x = (q[0] - m.n[0]) / half;
    return [m.n[0] + (q[0] - m.n[0]) * (1 - 0.45 * r), q[1] + (1 - curve) * 0.2 * vs * Math.min(1, x * x)];
  };
  const h = m.thickness / 2;
  const N = m.n,
    L = tf([m.left[0] + h, m.left[1]]),
    R = tf([m.right[0] - h, m.right[1]]),
    ML = tf(m.ml),
    MR = tf(m.mr),
    // 開くと口の左右の端も、山形の線に沿って外へ広がる
    TL = lerp2(tf(m.tl), ML, 0.8 * o),
    TR = lerp2(tf(m.tr), MR, 0.8 * o);
  const TB = tf(m.tb);
  TB[1] += o * vs * 0.55;
  // 2 次ベジエが t = 0.5 で q を通る制御点
  const through = (a, q, b) => [2 * q[0] - (a[0] + b[0]) / 2, 2 * q[1] - (a[1] + b[1]) / 2];
  // 下の線は、開くほど丸くふくらむ 3 次ベジエ (中点が TB)
  const w = 0.15 + 0.35 * o;
  const cy = (8 * TB[1] - TL[1] - TR[1]) / 6;
  const jaw = [
    [TL[0] - (TR[0] - TL[0]) * (w - 0.35), cy],
    [TR[0] + (TR[0] - TL[0]) * (w - 0.35), cy],
  ];
  const inside = new Path2D();
  inside.moveTo(...N);
  inside.lineTo(...TL);
  inside.bezierCurveTo(...jaw[0], ...jaw[1], ...TR);
  inside.closePath();
  ctx.fillStyle = MUZZLE_TONGUE;
  ctx.fill(inside);
  if (o > 0.02) {
    ctx.save();
    ctx.clip(inside);
    const a = ctx.globalAlpha;
    ctx.globalAlpha = a * Math.min(1, o / 0.25);
    ctx.fillStyle = INSIDE;
    ctx.fill(inside);
    ctx.globalAlpha = a;
    ctx.fillStyle = MUZZLE_TONGUE;
    ctx.beginPath();
    ctx.ellipse(TB[0], TB[1], (TR[0] - TL[0]) * 0.5, (TB[1] - N[1]) * 0.5, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.restore();
  }
  ctx.lineCap = "round";
  ctx.lineJoin = "round";
  ctx.lineWidth = m.thickness * 0.95;
  ctx.strokeStyle = line;
  ctx.beginPath();
  ctx.moveTo(...TL);
  ctx.bezierCurveTo(...jaw[0], ...jaw[1], ...TR);
  ctx.moveTo(...L);
  ctx.quadraticCurveTo(...through(L, ML, N), ...N);
  ctx.quadraticCurveTo(...through(N, MR, R), ...R);
  ctx.stroke();
}

/** 単体のキーのおさげ (付け根・毛先) を重みで混ぜる。見えないキーは除いて重みを配り直す */
export function ponytailAt(bundle, loc) {
  let sw = 0,
    root = [0, 0],
    tip = [0, 0];
  loc.simplex.keys.forEach((k, i) => {
    const t = bundle.keys[k].ponytail,
      w = loc.weights[i];
    if (!t || w <= 0) return;
    sw += w;
    root = [root[0] + t.root[0] * w, root[1] + t.root[1] * w];
    tip = [tip[0] + t.tip[0] * w, tip[1] + t.tip[1] * w];
  });
  if (sw <= 0) return null;
  return {
    root: [root[0] / sw, root[1] / sw],
    tip: [tip[0] / sw, tip[1] / sw],
  };
}

/** 首の付け根 (roll の回転軸) をキーの口の位置から見積もる */
export function neckAt(bundle, loc) {
  let x = 0,
    y = 0;
  loc.simplex.keys.forEach((k, i) => {
    const m = bundle.keys[k].mouth,
      w = loc.weights[i];
    const c = m
      ? [(m.left[0] + m.right[0]) / 2, m.mid[1]]
      : [bundle.size / 2, bundle.size * 0.69];
    x += c[0] * w;
    y += c[1] * w;
  });
  return [x, y];
}
