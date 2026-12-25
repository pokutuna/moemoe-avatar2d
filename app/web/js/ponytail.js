// おさげのばね (005 と同じ 2 段)。付け根 (th1) と毛先 (th2)。
// 付け根の左右の加速度を慣性として受ける。頭を傾けると、毛先は重力で下へ戻ろうとする (rest)

export const MAX_SWING = 0.3; // rad。おさげの下の絵は無いので、大きく回すと周りが引きずられる

export class Ponytail {
  constructor() {
    this.opts = { gain: 1, freq: 2.2, damp: 0.12, gravity: 0.3 };
    this.reset();
  }
  reset() {
    Object.assign(this, { th1: 0, v1: 0, th2: 0, v2: 0, x: null, vx: 0 });
  }
  /**
   * @param {number} rootX 画面上の付け根の x (頭の回転を掛けた後)
   * @param {number} len   付け根〜毛先の長さ
   * @param {number} roll  頭の傾き (rad)。おさげは頭と一緒に回るので、重力でその分を戻す
   * @param {number} dt    秒
   */
  step(rootX, len, roll, dt) {
    if (dt <= 0) return;
    dt = Math.min(dt, 1 / 30);
    const { gain, freq, damp: z, gravity } = this.opts;
    const w1 = 2 * Math.PI * freq,
      w2 = 2 * Math.PI * freq * (1.4 / 2.2);
    if (this.x === null) this.x = rootX;
    const nx = this.x + (rootX - this.x) * Math.min(1, dt * 20);
    const vx = (nx - this.x) / dt,
      ax = (vx - this.vx) / dt;
    this.x = nx;
    this.vx = vx;
    // 角度 + は画面上で反時計回り (renderer の逆写像で q = root + R(th)(p - root) のため)。
    // 付け根が右へ加速すると毛先は左に残る = 時計回り = 角度 -。
    // 頭を時計回りに傾けると (roll +) おさげの付け根側も回るので、重力で少し反時計回り (+) へ戻す
    const drive = Math.max(-60, Math.min(60, (-ax / len) * gain));
    const rest = roll * gravity;
    const a1 = -w1 * w1 * (this.th1 - rest) - 2 * z * w1 * this.v1 + drive;
    this.v1 += a1 * dt;
    this.th1 += this.v1 * dt;
    const a2 = -w2 * w2 * this.th2 - 2 * z * w2 * this.v2 - a1 * 0.5;
    this.v2 += a2 * dt;
    this.th2 += this.v2 * dt;
    const lim = MAX_SWING + Math.abs(rest);
    this.th1 = Math.max(-lim, Math.min(lim, this.th1));
    this.th2 = Math.max(-MAX_SWING, Math.min(MAX_SWING, this.th2));
  }
}
