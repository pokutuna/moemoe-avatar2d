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
    }),
  );
  // 密なメッシュ (009 の densify.py) は points / tris を別のバイナリに置く:
  // 点は 1/8 px の int16 (キー数 × 点数 × 2)、続けて三角形の頂点番号 uint16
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
  const q = bundle.hasPitch ? [yaw, pitch] : [yaw, 0];
  let best = null;
  for (const s of bundle.simplices) {
    const P = s.keys.map((k) => bundle.keys[k].pose);
    const w = s.keys.length === 2 ? segWeights(P, q) : triWeights(P, q);
    const proj = P.reduce(
      (acc, p, i) => [acc[0] + p[0] * w[i], acc[1] + p[1] * w[i]],
      [0, 0],
    );
    const d = Math.hypot(proj[0] - q[0], proj[1] - q[1]);
    if (!best || d < best.d - 1e-9) best = { simplex: s, weights: w, d };
  }
  return best;
}

function segWeights([a, b], q) {
  const dx = b[0] - a[0],
    dy = b[1] - a[1];
  const t = Math.max(
    0,
    Math.min(
      1,
      ((q[0] - a[0]) * dx + (q[1] - a[1]) * dy) / (dx * dx + dy * dy),
    ),
  );
  return [1 - t, t];
}

function triWeights([a, b, c], q) {
  const v0 = [b[0] - a[0], b[1] - a[1]],
    v1 = [c[0] - a[0], c[1] - a[1]],
    v2 = [q[0] - a[0], q[1] - a[1]];
  const den = v0[0] * v1[1] - v1[0] * v0[1];
  let u = (v2[0] * v1[1] - v1[0] * v2[1]) / den,
    v = (v0[0] * v2[1] - v2[0] * v0[1]) / den;
  let w = [1 - u - v, u, v];
  if (w.every((x) => x >= -1e-9)) return w;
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
 */
export function drawParts(ctx, bundle, loc, p, show) {
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.clearRect(0, 0, ctx.canvas.width, ctx.canvas.height);
  const lc = blend(bundle, loc, (k) => k.line_color);
  const line = rgb(lc ? lc.mix((v) => v) : [20, 20, 20]);
  const mb = blend(bundle, loc, (k) => k.mouth);
  const thick = mb ? mb.mix((m) => m.thickness) : 12;
  if (show.eyes)
    for (const i of [0, 1]) {
      const eb = blend(bundle, loc, (k) => k.eyes[i]);
      if (!eb) continue;
      const e = {
        rect: eb.mix((e) => e.rect),
        center: eb.mix((e) => e.center),
        w: eb.mix((e) => e.w),
        h: eb.mix((e) => e.h),
        // 重いキーから順に重ね、あとのものほど薄く: 結果は Σ w img / Σ w
        imgs: [...eb.items]
          .sort((a, b) => b.w - a.w)
          .map((it) => ({ img: it.v.img, w: it.w })),
      };
      ctx.globalAlpha = 1;
      drawEye(
        ctx,
        e,
        i === 0 ? p.blinkL : p.blinkR,
        p.gazeX,
        p.gazeY,
        line,
        thick,
        Math.min(1, eb.sw * 1.5),
      );
    }
  if (show.mouth && mb) {
    const m = {
      left: mb.mix((m) => m.left),
      right: mb.mix((m) => m.right),
      mid: mb.mix((m) => m.mid),
      thickness: thick,
    };
    drawMouth(ctx, m, p.mouthOpen, p.mouthRound, p.yaw, line);
  }
  ctx.globalAlpha = 1;
}

/**
 * 瞳を下端を軸に縦につぶし、ほぼ閉じたら弧の線 (閉じた目) に替える。
 * 眼鏡は瞳より手前の層 (renderer が後から重ねる) なので、ここで何をしても枠は欠けない
 */
function drawEye(ctx, e, blink, gx, gy, line, thick, alpha) {
  const [x, y, w, h] = e.rect;
  const ox = gx * e.w * 0.12,
    oy = gy * e.h * 0.08;
  const open = 1 - blink;
  const bottom = y + h;
  const fade = Math.min(1, Math.max(0, (blink - 0.7) / 0.2)); // 0.7〜0.9 で閉じた線に替える
  if (fade < 1) {
    const hh = h * Math.max(open, 0.08);
    let acc = 0;
    for (const it of e.imgs) {
      acc += it.w;
      ctx.globalAlpha = alpha * (1 - fade) * (it.w / acc);
      ctx.drawImage(it.img, x + ox, bottom - hh + oy * open, w, hh);
    }
  }
  if (fade > 0) {
    // 閉じた目: 下にふくらむ弧。太さは口の線と同じくらい
    const cx = e.center[0],
      cy = y + h * 0.72;
    const half = e.w * 0.6,
      sag = e.h * 0.12;
    ctx.globalAlpha = alpha * fade;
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
function drawMouth(ctx, m, open, round, yaw, line) {
  const { left: L, right: R, mid: P } = m;
  const M = lerp2(L, R, 0.5);
  const dx = R[0] - L[0],
    dy = R[1] - L[1],
    len = Math.hypot(dx, dy);
  const half = len / 2;
  const ex = [dx / len, dy / len],
    ey = [-dy / len, dx / len];
  const vs = half / Math.max(0.55, Math.cos((yaw * Math.PI) / 180)); // 縦の単位
  const s = ((P[0] - M[0]) * ey[0] + (P[1] - M[1]) * ey[1]) / vs;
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
