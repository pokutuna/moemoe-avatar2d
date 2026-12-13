// FaceFrame → AvatarParams。
// 較正 (正面の基準)、増幅、なめらかさ (One Euro filter)、範囲の制限、鏡像をここで扱う。
// 入力源はこれらを気にせず、見たままの値を FaceFrame に入れればよい。

import { PARAMS, clamp, defaultParams } from "./params.js";

// One Euro filter (Casiez et al. 2012)。速く動くときは遅れを減らし、止まっているときは震えを抑える
class OneEuro {
  constructor(minCutoff = 1.0, beta = 0.0, dCutoff = 1.0) {
    Object.assign(this, { minCutoff, beta, dCutoff, x: null, dx: 0, t: null });
  }
  static alpha(cutoff, dt) {
    const tau = 1 / (2 * Math.PI * cutoff);
    return 1 / (1 + tau / dt);
  }
  filter(x, t) {
    if (this.x === null || this.t === null || t <= this.t) {
      this.x = x;
      this.t = t;
      return x;
    }
    const dt = (t - this.t) / 1000;
    this.t = t;
    const dx = (x - this.x) / dt;
    this.dx += OneEuro.alpha(this.dCutoff, dt) * (dx - this.dx);
    const cutoff = this.minCutoff + this.beta * Math.abs(this.dx);
    this.x += OneEuro.alpha(cutoff, dt) * (x - this.x);
    return this.x;
  }
}

const smooth01 = (x, lo, hi) => clamp((x - lo) / (hi - lo), 0, 1);

export class Mapper {
  constructor(opts = {}) {
    this.opts = {
      mirror: false, // カメラの映像は鏡像。鏡のように動かすなら true
      headGain: 1.0,
      blinkLo: 0.25,
      blinkHi: 0.6, // eyeBlink の係数をこの範囲で 0〜1 に引き伸ばす
      // 口: 開き = (jawOpen - mouthFloor) × mouthGain。カメラの jawOpen は話しているときでも 0.05〜0.3 ほどと小さいので強めに増やす
      mouthGain: 2.4,
      mouthFloor: 0.02, // これより小さい jawOpen は閉じとみなす (カメラの揺れで口が半開きになるのを防ぐ)
      mouthSpeed: 10, // 口のなめらかさのフィルタの下限の周波数 (Hz)。大きいほど速く追う (遅れが減り、震えが増える)
      shapeGain: 1.3, // すぼめ (mouthPucker / Funnel) の増やし方
      smoothing: true,
      ...opts,
    };
    this.neutral = { yaw: 0, pitch: 0, roll: 0 };
    this.range = {
      yaw: [PARAMS.yaw.min, PARAMS.yaw.max],
      pitch: [PARAMS.pitch.min, PARAMS.pitch.max],
    };
    this.filters = {
      yaw: new OneEuro(1.2, 0.02),
      pitch: new OneEuro(1.2, 0.02),
      roll: new OneEuro(1.2, 0.02),
      blinkL: new OneEuro(8, 0.1),
      blinkR: new OneEuro(8, 0.1),
      gazeX: new OneEuro(3, 0.05),
      gazeY: new OneEuro(3, 0.05),
      mouthOpen: new OneEuro(10, 0.3),
      mouthRound: new OneEuro(6, 0.1),
    };
    this.last = defaultParams();
  }

  /** バンドルが表せる yaw / pitch の範囲に合わせる */
  setRange({ yaw, pitch }) {
    if (yaw) this.range.yaw = yaw;
    if (pitch) this.range.pitch = pitch;
  }

  /** 口の追う速さ (Hz) を変える。すぼめは開きより少しゆっくり */
  setMouthSpeed(hz) {
    this.opts.mouthSpeed = hz;
    this.filters.mouthOpen.minCutoff = hz;
    this.filters.mouthRound.minCutoff = hz * 0.6;
  }

  /** いまの頭の向きを正面とみなす */
  calibrate(frame) {
    if (frame?.head) this.neutral = { ...frame.head };
  }

  /** @param {import("./params.js").FaceFrame} f @returns {import("./params.js").AvatarParams} */
  map(f) {
    const o = this.opts,
      bs = f.blendshapes || {},
      p = { ...this.last };
    if (f.confidence < 0.3) return this.relax(f.t);
    const m = o.mirror ? -1 : 1;
    if (f.head) {
      p.yaw = clamp(
        (f.head.yaw - this.neutral.yaw) * o.headGain * m,
        ...this.range.yaw,
      );
      p.pitch = clamp(
        (f.head.pitch - this.neutral.pitch) * o.headGain,
        PARAMS.pitch.min,
        PARAMS.pitch.max,
      );
      p.roll = clamp(
        (f.head.roll - this.neutral.roll) * o.headGain * m,
        PARAMS.roll.min,
        PARAMS.roll.max,
      );
    }
    // ARKit の Left / Right は本人から見た左右。本人の左目は、こちらを向いたアバターでは画面右に映る
    let bL = bs.eyeBlinkRight ?? 0,
      bR = bs.eyeBlinkLeft ?? 0;
    if (o.mirror) [bL, bR] = [bR, bL];
    p.blinkL = smooth01(bL, o.blinkLo, o.blinkHi);
    p.blinkR = smooth01(bR, o.blinkLo, o.blinkHi);
    // 視線: 本人の左を見る = 左目は外 (Out)、右目は内 (In)。画面上では右へ動く (鏡像でなければ)
    const lookLeft = ((bs.eyeLookOutLeft ?? 0) + (bs.eyeLookInRight ?? 0)) / 2;
    const lookRight = ((bs.eyeLookInLeft ?? 0) + (bs.eyeLookOutRight ?? 0)) / 2;
    const up = ((bs.eyeLookUpLeft ?? 0) + (bs.eyeLookUpRight ?? 0)) / 2;
    const down = ((bs.eyeLookDownLeft ?? 0) + (bs.eyeLookDownRight ?? 0)) / 2;
    p.gazeX = clamp((lookLeft - lookRight) * 1.5 * m, -1, 1);
    p.gazeY = clamp((down - up) * 1.5, -1, 1);
    p.mouthOpen = clamp(
      Math.max(0, (bs.jawOpen ?? 0) - o.mouthFloor) * o.mouthGain,
      0,
      1,
    );
    p.mouthRound = clamp(
      Math.max(bs.mouthPucker ?? 0, bs.mouthFunnel ?? 0) * o.shapeGain,
      0,
      1,
    );
    return this.finish(p, f.t);
  }

  /** 顔を見失ったら、ゆっくり正面・目を開いた状態へ戻す */
  relax(t) {
    const p = { ...this.last };
    for (const k of [
      "yaw",
      "pitch",
      "roll",
      "gazeX",
      "gazeY",
      "mouthOpen",
      "mouthRound",
      "blinkL",
      "blinkR",
    ])
      p[k] *= 0.95;
    return this.finish(p, t);
  }

  finish(p, t) {
    if (this.opts.smoothing)
      for (const k in this.filters) p[k] = this.filters[k].filter(p[k], t);
    this.last = p;
    return p;
  }
}
