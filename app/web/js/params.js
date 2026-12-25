// アバターを動かす値 (AvatarParams) と、入力の顔の状態 (FaceFrame) の形。
//
// 入力の流れ:  入力源 (Source) → FaceFrame → Mapper → AvatarParams → Rig / Renderer
//
// - FaceFrame は顔トラッカーに依らない形。頭の向き (度) と ARKit の blendshape 名の係数 (0〜1) を持つ。
//   MediaPipe FaceLandmarker も ARKit と同じ 52 個の名前で返すので、そのまま入る。
//   VMC / OSC など別のトラッカーも、この形に直せばつながる
// - AvatarParams はこのアバターが表せる値だけを持つ。範囲はバンドル (向きのキー) で決まる

/**
 * @typedef {Object} FaceFrame
 * @property {number} t                     時刻 (ms, performance.now)
 * @property {{yaw:number,pitch:number,roll:number}|null} head
 *   頭の向き (度)。yaw + は画面の右を向く (キャラから見て左)、pitch + は上を向く、roll + は画面上で時計回り
 * @property {Object<string, number>} blendshapes  ARKit 名 → 0〜1 (eyeBlinkLeft, jawOpen, mouthPucker, eyeLookOutLeft …)
 * @property {number} confidence            0〜1。顔を見失ったら 0
 */

/**
 * @typedef {Object} AvatarParams
 * @property {number} yaw    度
 * @property {number} pitch  度
 * @property {number} roll   度
 * @property {number} blinkL 画面左の目 (0 開き〜1 閉じ)
 * @property {number} blinkR 画面右の目
 * @property {number} gazeX  -1 (画面左) 〜 1 (画面右)
 * @property {number} gazeY  -1 (上) 〜 1 (下)
 * @property {number} mouthOpen  0〜1
 * @property {number} mouthRound 0〜1 (すぼめる。う・お の口)
 */

export const PARAMS = {
  yaw: { min: -60, max: 60, def: 0 },
  pitch: { min: -20, max: 20, def: 0 },
  roll: { min: -20, max: 20, def: 0 },
  blinkL: { min: 0, max: 1, def: 0 },
  blinkR: { min: 0, max: 1, def: 0 },
  gazeX: { min: -1, max: 1, def: 0 },
  gazeY: { min: -1, max: 1, def: 0 },
  mouthOpen: { min: 0, max: 1, def: 0 },
  mouthRound: { min: 0, max: 1, def: 0 },
};

/** @returns {AvatarParams} */
export function defaultParams() {
  return Object.fromEntries(Object.entries(PARAMS).map(([k, v]) => [k, v.def]));
}

/** @returns {FaceFrame} */
export function emptyFrame(t = performance.now()) {
  return {
    t,
    head: { yaw: 0, pitch: 0, roll: 0 },
    blendshapes: {},
    confidence: 1,
  };
}

export const clamp = (x, lo, hi) => Math.max(lo, Math.min(hi, x));
export const lerp = (a, b, t) => a + (b - a) * t;
export const lerp2 = (p, q, t) => [lerp(p[0], q[0], t), lerp(p[1], q[1], t)];
