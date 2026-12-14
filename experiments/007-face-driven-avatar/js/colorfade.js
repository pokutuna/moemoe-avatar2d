// 線がキーどうしで合わない所の色を、どのキーから取るかを決める。
//
// 以前は重みを γ 乗して尖らせ、キーの中間を越えた瞬間に近いキーの絵へ切り替えていた (角度で一気に切り替える)。
// 線の位置がキーどうしで数画素違う所 (髪が頬を隠す所など) では、中間で線が跳ぶ。
// カメラの値は細かく揺れるので、中間あたりで顔を止めていると線が 2 つのキーの間を行ったり来たりしてちらつく。
//
// ここでは次の 2 つで切り替える。
// - 遊び (hold): 勝っているキーは、別のキーの重みが hold 以上上回るまで勝ったままにする。揺れで行き来しない
// - 溶かす (fadeTime 秒): 勝つキーが替わったら、時間で直線的に混ぜて替える。角度で跳ばない
// 向きが 1 コマで大きく飛んだとき (スライダーを動かした、一覧を撮る) は溶かさずすぐ替える。

export class ColorFade {
  constructor(opts = {}) {
    this.opts = { fadeTime: 0.15, hold: 0.15, snapDeg: 5, ...opts };
    this.cur = new Map(); // キーの番号 → 今の混ぜの重み
    this.win = null;
    this.pose = null;
  }

  /**
   * @param {number[]} keys 単体のキーの番号 (bundle.keys の添字)
   * @param {number[]} w    形の重み (keys と同じ並び)
   * @param {number[]} pose [yaw, pitch] (度)。大きく飛んだら溶かさない
   * @param {number} dt 秒
   * @returns {number[]} keys と同じ並びの、足して 1 の重み
   */
  step(keys, w, pose, dt) {
    const o = this.opts;
    const jumped =
      !this.pose ||
      Math.hypot(pose[0] - this.pose[0], pose[1] - this.pose[1]) > o.snapDeg ||
      dt > 0.5;
    this.pose = pose;
    let iw = keys.indexOf(this.win);
    const best = w.indexOf(Math.max(...w));
    if (iw < 0 || w[best] > w[iw] + o.hold) {
      this.win = keys[best];
      iw = best;
    }
    // 単体を出たキーは 0 に向けて減らす (溶かしている前の単体で使う)。0 になったら消す
    for (const [k, c] of [...this.cur]) {
      if (keys.includes(k)) continue;
      if (c <= 0 || jumped) this.cur.delete(k);
      else this.cur.set(k, Math.max(0, c - (jumped || o.fadeTime <= 0 ? Infinity : dt / o.fadeTime)));
    }
    const r = jumped || o.fadeTime <= 0 ? Infinity : dt / o.fadeTime;
    for (const k of keys) {
      const c = this.cur.get(k) ?? 0,
        t = k === this.win ? 1 : 0;
      this.cur.set(k, c + Math.max(-r, Math.min(r, t - c)));
    }
    return this.weightsFor(keys);
  }

  /** 今の混ぜの重みを keys の並びで返す (溶かしている前の単体のキーにも使う)。無ければ勝っているキーだけ */
  weightsFor(keys) {
    const out = keys.map((k) => this.cur.get(k) ?? 0);
    const s = out.reduce((a, b) => a + b, 0);
    return s > 1e-6 ? out.map((x) => x / s) : keys.map((k) => (k === this.win ? 1 : 0));
  }
}

/**
 * 単体 (向きの空間の三角形) の選び方。単体ごとに密なメッシュが別にあり、隣の単体とは境の上でも絵が数画素ずれる
 * (正面の高さ pitch 0 で、上の三角形と下の三角形を比べると、0.1° またぐだけで 400〜3000 画素変わる)。
 * カメラは pitch 0 を正面に合わせるので、顔がちょうど境の上で揺れ、メッシュが入れ替わって線がちらつく。
 * - 遊び (holdDeg): 新しい単体が今の単体と辺 (キー 2 つ) を共有し、今の単体から holdDeg 度以内で、
 *   単体の外へ延ばした重みがどれも -maxExtrap 以上なら、今の単体のまま描く。
 *   形はその延ばした重み (shape) で、境で止めずに動かす (境に寄せると、遊びの間は絵が止まり、替わったときに一気に追いつく)
 *   - 辺を共有するときだけ遊ぶ: pitch 0 を yaw の向きに掃くと、キーの頂点で上の単体と下の単体が入れ替わる (共有するのは頂点だけ)。
 *     頂点の上ではどちらもそのキーの絵そのものなので、その場で替える方がずれない。遊ぶと頂点の先で替わり、
 *     2 つのメッシュのずれが溶かしの間に二重の線として見えた
 *   - 延ばした重みの条件: キーの間が 2〜3° と狭い所では、0.6° 延ばすと重みが -0.2 を超え、形が崩れる
 * - 溶かす (fadeTime 秒): 単体が替わったら、前の単体で描いた絵を時間で薄くして重ねる
 * 返す単体は { simplex, weights (単体の中に寄せた重み。色・瞳・口・おさげ用), shape (メッシュの形の重み), d }
 */
/** 2 つの単体が共有するキーの数 */
function shared(a, b) {
  return a.keys.filter((k) => b.keys.includes(k)).length;
}

export class SimplexHold {
  constructor(opts = {}) {
    this.opts = { holdDeg: 0.6, fadeTime: 0.15, snapDeg: 5, maxExtrap: 0.15, ...opts };
    this.loc = null;
    this.prev = null; // 溶かしている前の単体
    this.a = 0; // 前の単体の絵の濃さ
    this.pose = null;
  }

  /** 単体の外へ延ばした重みが -maxExtrap 以上か */
  extrapOk(r) {
    return r.raw && Math.min(...r.raw) >= -this.opts.maxExtrap;
  }

  /**
   * 形の重み。延ばした重み raw が -maxExtrap 以上ならそのまま。それより遠い所 (溶かしている前の単体が遠くなったとき) は、
   * 境に寄せた重み weights から raw への差を、いちばん小さい重みが -maxExtrap になるところまで縮める (途中で跳ばない)
   */
  shaped(r) {
    if (!r.raw) return { ...r, shape: r.weights };
    const lo = Math.min(...r.raw);
    if (lo >= -this.opts.maxExtrap) return { ...r, shape: r.raw };
    const t = this.opts.maxExtrap / -lo;
    return { ...r, shape: r.weights.map((w, i) => w + t * (r.raw[i] - w)) };
  }

  /** @returns {{loc, prev: object | null, a: number}} */
  step(bundle, yaw, pitch, dt, locate, projectTo) {
    const o = this.opts;
    const jumped =
      !this.pose || Math.hypot(yaw - this.pose[0], pitch - this.pose[1]) > o.snapDeg || dt > 0.5;
    this.pose = [yaw, pitch];
    let loc = locate(bundle, yaw, pitch);
    if (this.loc && !jumped && loc.simplex !== this.loc.simplex && shared(loc.simplex, this.loc.simplex) >= 2) {
      const keep = projectTo(bundle, this.loc.simplex, yaw, pitch);
      if (keep.d <= o.holdDeg && this.extrapOk(keep)) loc = keep;
    }
    loc = this.shaped(loc);
    this.a = o.fadeTime > 0 ? Math.max(0, this.a - dt / o.fadeTime) : 0;
    if (jumped) this.a = 0;
    else if (this.loc && loc.simplex !== this.loc.simplex && shared(loc.simplex, this.loc.simplex) >= 2) {
      // 辺を共有する単体へ替わったときだけ溶かす。頂点だけを共有する単体へは、頂点の上でどちらもそのキーの絵そのもので
      // 合っているので溶かさない (前の単体を溶かすと、頂点の先へ延ばしたずれた絵が薄く残り、次に替わるときに一気に消える)。
      // そのときは、溶かしている途中の前の単体はそのまま溶かし続ける
      // 溶かしている途中で前の単体に戻ったら、見えている混ざり具合を保つ
      this.a = loc.simplex === this.prev ? 1 - this.a : 1;
      this.prev = this.loc.simplex;
    }
    if (this.a <= 0) this.prev = null;
    this.loc = loc;
    const prev = this.prev && this.shaped(projectTo(bundle, this.prev, yaw, pitch));
    return { loc, prev, a: this.a };
  }
}
