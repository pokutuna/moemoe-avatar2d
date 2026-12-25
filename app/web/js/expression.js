// 手で切り替える表情。トラッキングでは取りにくい表情を、ボタンで選んだ値の組 (プリセット) として持つ。
//
// 表情は部品ごとの値だけで表し、角度 (キーの絵) とは掛け算にしない。
// 眉・まぶた・口の反り・記号を、向きに合わせて混ぜた部品の位置の上で描き替える。
// まばたき・口の開き・視線はトラッキングのまま重ねる。

/**
 * @typedef {Object} Expression
 * @property {number} browLift   眉を上げる量 (目の高さに対する割合。− で下げる)
 * @property {number} browTilt   眉の傾き (度)。+ で眉頭を下げる (怒り)、− で眉頭を上げる (悲しみ)
 * @property {number} browFlat   眉の反りを平らにする (0〜1)
 * @property {number} lid        上まぶたで瞳の上を隠す割合 (0〜1)
 * @property {number} lidTilt    まぶたの線の傾き (度)。+ で目頭の側を下げる (怒り)、− で目尻の側を下げる (悲しみ)
 * @property {number} happy      笑った閉じ目 (上にふくらむ弧) にする (0〜1)
 * @property {number} mouthCurve 閉じた口の反りに掛ける数 (1 で元の絵の笑った口、− で への字)
 * @property {number} anger      怒りマーク (0〜1)
 * @property {number} tear       涙 (0〜1)
 * @property {number} sparkle    瞳の中のきらめき (0〜1)。上寄りに白い 4 つ角の星、下に小さい丸 2 つ
 */

/** @type {Expression} */
export const NEUTRAL = {
  browLift: 0,
  browTilt: 0,
  browFlat: 0,
  lid: 0,
  lidTilt: 0,
  happy: 0,
  mouthCurve: 1,
  anger: 0,
  tear: 0,
  sparkle: 0,
};

export const EXPRESSIONS = {
  neutral: { label: "ふつう", ...NEUTRAL },
  smile: { label: "笑顔", ...NEUTRAL, browLift: 0.12, browTilt: -6, happy: 1, mouthCurve: 1.3 },
  angry: {
    label: "怒り",
    ...NEUTRAL,
    browLift: -0.1,
    browTilt: 24,
    lid: 0.28,
    lidTilt: 18,
    mouthCurve: -0.5,
    anger: 1,
  },
  jito: { label: "ジト目", ...NEUTRAL, browLift: -0.12, browFlat: 0.7, lid: 0.5, mouthCurve: 0 },
  sad: {
    label: "悲しみ",
    ...NEUTRAL,
    browLift: 0.06,
    browTilt: -22,
    lid: 0.18,
    lidTilt: -16,
    mouthCurve: -0.8,
    tear: 1,
  },
  kira: { label: "キラキラ", ...NEUTRAL, browLift: 0.08, mouthCurve: 1.2, sparkle: 1 },
};

/** 表情の切り替えを時間でなめらかにする。値は数なので線形に寄せればよい */
export class ExpressionState {
  constructor() {
    /** @type {Expression} */
    this.value = { ...NEUTRAL };
    this.target = { ...NEUTRAL };
    this.name = "neutral";
    this.speed = 8; // 1 秒あたり、残りの差のどれだけを詰めるか (約 0.3 秒で切り替わる)
    this.time = 0; // きらめきの瞬きに使う経過秒
  }

  set(name) {
    const e = EXPRESSIONS[name];
    if (!e) return;
    this.name = name;
    this.target = Object.fromEntries(Object.keys(NEUTRAL).map((k) => [k, e[k]]));
  }

  step(dt) {
    const a = 1 - Math.exp(-this.speed * Math.max(0, dt));
    for (const k of Object.keys(NEUTRAL))
      this.value[k] += (this.target[k] - this.value[k]) * a;
    this.time += Math.max(0, dt);
    this.value.time = this.time;
    return this.value;
  }
}
