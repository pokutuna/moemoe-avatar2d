// 入力源。どれも read(now) で FaceFrame を返す。
// 新しいトラッカーをつなぐときは、同じ形のクラスを足し、値を FaceFrame (params.js) に直すだけでよい。

import { emptyFrame } from "./params.js";

/** UI のスライダーをそのまま FaceFrame にする。値は FaceFrame の単位 (度, blendshape 0〜1) */
export class SliderSource {
  constructor(get) {
    this.get = get;
    this.name = "slider";
  }
  read(now) {
    const g = this.get,
      f = emptyFrame(now);
    f.head = { yaw: g("yaw"), pitch: g("pitch"), roll: g("roll") };
    // スライダーの「左目」は画面左。FaceFrame は本人の左右 (ARKit) なので入れ替える
    f.blendshapes = {
      eyeBlinkRight: g("blinkL"),
      eyeBlinkLeft: g("blinkR"),
      jawOpen: g("jaw"),
      mouthPucker: g("pucker"),
      ...gazeToBlendshapes(g("gazeX"), g("gazeY")),
    };
    return f;
  }
}

/** 画面上の視線 (-1〜1) を eyeLook* に直す (SliderSource / EmulatorSource / VtsSource 用) */
export function gazeToBlendshapes(x, y) {
  const r = Math.max(0, x) / 1.5,
    l = Math.max(0, -x) / 1.5;
  return {
    eyeLookOutLeft: r,
    eyeLookInRight: r, // 画面右 = 本人の左
    eyeLookInLeft: l,
    eyeLookOutRight: l,
    eyeLookDownLeft: Math.max(0, y) / 1.5,
    eyeLookDownRight: Math.max(0, y) / 1.5,
    eyeLookUpLeft: Math.max(0, -y) / 1.5,
    eyeLookUpRight: Math.max(0, -y) / 1.5,
  };
}

// なめらかな乱数 (値ノイズ)。seed ごとに別の揺れ
function noise1(t, seed) {
  const h = (i) => {
    const x = Math.sin((i + seed * 97.13) * 127.1) * 43758.5453;
    return x - Math.floor(x);
  };
  const i = Math.floor(t),
    f = t - i,
    u = f * f * (3 - 2 * f);
  return (h(i) * (1 - u) + h(i + 1) * u) * 2 - 1;
}

/** 母音ごとの口の開き・すぼめ (AvatarParams の値)。い・え は開きの小さい あ で代わりにする */
export const VOWELS = {
  a: { open: 0.75, round: 0 },
  i: { open: 0.2, round: 0 },
  u: { open: 0.15, round: 1 },
  e: { open: 0.4, round: 0 },
  o: { open: 0.6, round: 0.9 },
};
const pickVowel = () => {
  const r = Math.random();
  return r < 0.3 ? "a" : r < 0.5 ? "i" : r < 0.65 ? "u" : r < 0.8 ? "e" : "o";
};

/** 人が座って話している様子のまね。ゆるい首振り、ときどき視線を外す、まばたき、しゃべる */
export class EmulatorSource {
  constructor() {
    this.name = "emulator";
    this.blinkAt = 0;
    this.blinkDouble = false;
    this.talkNext = 0;
    this.jaw = 0;
    this.jawTarget = 0;
    this.round = 0;
    this.roundTarget = 0;
    this.sentenceEnd = 0;
    this.pauseEnd = 0;
    this.lookAt = { x: 0, y: 0, until: 0 };
    this.talk = true;
    this.amount = 1;
  }
  read(now) {
    const s = now / 1000,
      a = this.amount,
      f = emptyFrame(now);
    f.head = {
      yaw: (noise1(s * 0.25, 1) * 22 + noise1(s * 0.9, 2) * 4) * a,
      pitch: (noise1(s * 0.3, 3) * 8 + noise1(s * 1.1, 4) * 2) * a,
      roll: noise1(s * 0.2, 5) * 7 * a,
    };
    // まばたき: 2〜6 秒おき、ときどき 2 回続ける。1 回 ~150ms
    if (now > this.blinkAt + 160) {
      if (this.blinkDouble) {
        this.blinkAt = now + 120;
        this.blinkDouble = false;
      } else if (this.blinkAt === 0 || Math.random() < 0.02) {
        this.blinkAt = now + 2000 + Math.random() * 4000;
        this.blinkDouble = Math.random() < 0.2;
      }
    }
    const bt = (now - this.blinkAt) / 160;
    const blink = bt >= 0 && bt <= 1 ? Math.sin(Math.PI * bt) ** 0.6 : 0;
    // 視線: たまに数百 ms どこかを見る
    if (now > this.lookAt.until) {
      const away = Math.random() < 0.3;
      this.lookAt = {
        x: away ? (Math.random() * 2 - 1) * 0.8 : 0,
        y: away ? (Math.random() * 2 - 1) * 0.5 : 0,
        until: now + 600 + Math.random() * 2500,
      };
    }
    // しゃべる: 文 (2〜5 秒) と間 (0.5〜2 秒) をくり返し、文の中は音節ごとに口を開け閉め
    if (this.talk) {
      if (now > this.pauseEnd && now > this.sentenceEnd) {
        this.sentenceEnd = now + 2000 + Math.random() * 3000;
        this.pauseEnd = this.sentenceEnd + 500 + Math.random() * 1500;
      }
      const speaking = now < this.sentenceEnd;
      if (now > this.talkNext) {
        // 音節ごとに母音を選ぶ。2 割は子音で口を閉じる
        const v = speaking && Math.random() >= 0.2 ? pickVowel() : null;
        const k = 0.7 + Math.random() * 0.6;
        this.jawTarget = v ? VOWELS[v].open * k : speaking ? 0.05 : 0;
        this.roundTarget = v ? VOWELS[v].round : 0;
        this.talkNext = now + 90 + Math.random() * 110;
      }
    } else {
      this.jawTarget = this.roundTarget = 0;
    }
    this.jaw += (this.jawTarget - this.jaw) * 0.35;
    this.round += (this.roundTarget - this.round) * 0.3;
    f.blendshapes = {
      eyeBlinkLeft: blink,
      eyeBlinkRight: blink,
      // Mapper の既定 (mouthGain 2.4, shapeGain 1.3) で、ここで決めた開き・形に戻る値にする
      jawOpen: this.jaw / 2.4 + 0.02,
      mouthPucker: this.round / 1.3,
      ...gazeToBlendshapes(this.lookAt.x, this.lookAt.y),
    };
    return f;
  }
}

/** ほかの入力源の口 (jawOpen) をマイクの音量で置き換える */
export class MicMouth {
  async start() {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    const ac = new AudioContext();
    const an = ac.createAnalyser();
    an.fftSize = 1024;
    ac.createMediaStreamSource(stream).connect(an);
    const buf = new Float32Array(an.fftSize);
    this.level = () => {
      an.getFloatTimeDomainData(buf);
      let s = 0;
      for (const v of buf) s += v * v;
      return Math.sqrt(s / buf.length);
    };
    this.stop = () => {
      stream.getTracks().forEach((t) => t.stop());
      ac.close();
    };
    this.v = 0;
  }
  apply(f) {
    if (!this.level) return f;
    const target = Math.max(0, Math.min(1, (this.level() - 0.015) * 10));
    this.v += (target - this.v) * 0.4;
    f.blendshapes = { ...f.blendshapes, jawOpen: this.v / 2.4 + 0.02 };
    return f;
  }
}

/**
 * カメラ (MediaPipe FaceLandmarker)。blendshape 52 個と顔の変換行列を返す。
 * ライブラリとモデルは CDN から読む (初回だけ数 MB)
 */
export class CameraSource {
  constructor(video) {
    this.video = video;
    this.name = "camera";
    this.last = emptyFrame();
    this.last.confidence = 0;
  }
  // 顔のモデルは 1 回だけ読み、カメラは選ぶたびに開き直す。開いている途中の呼び直しは同じものを待つ
  start() {
    this.on = true;
    return (this.starting ??= this.open().finally(() => (this.starting = null)));
  }
  stop() {
    this.on = false;
    this.stream?.getTracks().forEach((t) => t.stop());
    this.stream = null;
    this.video.srcObject = null;
  }
  async open() {
    if (!this.lm) await this.load();
    if (!this.on || this.stream) return;
    const stream = await navigator.mediaDevices.getUserMedia({
      video: { width: 640, height: 480 },
    });
    if (!this.on) return stream.getTracks().forEach((t) => t.stop());
    this.stream = this.video.srcObject = stream;
    await this.video.play();
  }
  async load() {
    const base = "https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@0.10.21";
    const { FaceLandmarker, FilesetResolver } = await import(
      `${base}/vision_bundle.mjs`
    );
    const fs = await FilesetResolver.forVisionTasks(`${base}/wasm`);
    this.lm = await FaceLandmarker.createFromOptions(fs, {
      baseOptions: {
        modelAssetPath:
          "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task",
        delegate: "GPU",
      },
      runningMode: "VIDEO",
      numFaces: 1,
      outputFaceBlendshapes: true,
      outputFacialTransformationMatrixes: true,
    });
  }
  read(now) {
    if (!this.lm || this.video.readyState < 2) return this.last;
    const r = this.lm.detectForVideo(this.video, now);
    const f = emptyFrame(now);
    if (!r.faceBlendshapes?.length) {
      f.confidence = 0;
      this.last = f;
      return f;
    }
    f.blendshapes = Object.fromEntries(
      r.faceBlendshapes[0].categories.map((c) => [c.categoryName, c.score]),
    );
    f.head = headFromMatrix(r.facialTransformationMatrixes[0].data);
    this.last = f;
    return f;
  }
}

/**
 * 4x4 (列優先) の回転部分から yaw / pitch / roll (度) を取る。
 * MediaPipe の顔座標は x が本人の左、y が上、z がカメラ向き (右手系) とされる。
 * 符号は FaceFrame の約束 (yaw + = 画面右を向く、pitch + = 上、roll + = 画面上で時計回り) に合わせる。
 * 実機での符号の確認はまだ (README)
 */
export function headFromMatrix(m) {
  const r00 = m[0],
    r10 = m[1],
    r20 = m[2],
    r21 = m[6],
    r22 = m[10];
  const deg = 180 / Math.PI;
  const yaw = Math.atan2(-r20, Math.hypot(r21, r22)) * deg;
  const pitch = Math.atan2(r21, r22) * deg;
  const roll = Math.atan2(r10, r00) * deg;
  return { yaw: -yaw, pitch: -pitch, roll: -roll };
}
