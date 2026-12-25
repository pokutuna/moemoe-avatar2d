// VTube Studio (PC 版) の公開 API から顔の値を受ける入力源。描くのはこのビューアで、VTS はトラッカーとして使う。
// 仕様: https://github.com/DenchiSoft/VTubeStudio
//
// 受け取るのは VTS が加工した入力パラメータ (FaceAngleX など)。向きや左右の対応は Live2D の慣習
// (FaceAngleX + は画面の右、左目はキャラの左目 = 画面右) と見て直している。実機での確認はまだ (README)

import { emptyFrame, clamp } from "./params.js";
import { gazeToBlendshapes } from "./sources.js";

const PLUGIN = { pluginName: "moemoe-avatar2d", pluginDeveloper: "moemoe-avatar2d" };
const TOKEN = "avatar-vts-token"; // 一度許可すれば、次からは確認が出ない
const INTERVAL = 33; // 値を聞く間隔 (ms)。60 回/秒以上は勧められていない
const STALE = 1000; // これより古い値は、顔を見失ったのと同じ扱いにする
const RETRY = 3000;
const TIMEOUT = 5000; // 返事が無ければつなぎ直す (許可の確認を出している間は除く)

export class VtsSource {
  constructor({ port = 8001, onStatus = () => {} } = {}) {
    this.name = "vts";
    this.url = `ws://localhost:${port}`;
    this.onStatus = onStatus;
    this.gain = 1.5; // 左右の向きの倍率。FaceAngleX は ±30、束の向きは ±50 前後
    this.flip = false;
    this.values = null;
    this.found = false;
    this.at = 0;
    this.pending = new Map();
    this.seq = 0;
  }

  start() {
    this.active = true;
    this.denied = false;
    this.connect();
  }

  stop() {
    this.active = false;
    clearTimeout(this.timer);
    this.ws?.close();
    this.ws = null;
    this.values = null;
  }

  connect() {
    if (!this.active) return;
    this.onStatus(`VTube Studio (${this.url}) につないでいる…`);
    const ws = new WebSocket(this.url);
    this.ws = ws;
    ws.onopen = () => this.session(ws).catch((e) => this.fail(ws, e));
    ws.onmessage = (e) => {
      const m = JSON.parse(e.data);
      const p = this.pending.get(m.requestID);
      if (!p) return;
      this.pending.delete(m.requestID);
      clearTimeout(p.timer);
      if (m.messageType === "APIError")
        p.reject(Object.assign(new Error(m.data.message), { errorID: m.data.errorID }));
      else p.resolve(m.data);
    };
    ws.onclose = () => {
      for (const p of this.pending.values()) {
        clearTimeout(p.timer);
        p.reject(new Error("closed"));
      }
      this.pending.clear();
      if (ws !== this.ws || !this.active || this.denied) return;
      this.values = null;
      this.onStatus("VTube Studio につながらない。起動して「Allow Plugin API access」を入れる。つなぎ直している…");
      this.timer = setTimeout(() => this.connect(), RETRY);
    };
  }

  fail(ws, e) {
    if (ws !== this.ws || e.message === "closed") return;
    // 50: 利用者が許可しなかった。つなぎ直すと確認が何度も出るので、ここで止める
    if (e.errorID === 50) {
      this.denied = true;
      this.onStatus("VTube Studio で許可されなかった。入力を選び直すともう一度確認する");
    } else this.onStatus(`VTube Studio: ${e.message}`);
    ws.close();
  }

  request(ws, messageType, data, timeout = TIMEOUT) {
    const requestID = `m${++this.seq}`;
    return new Promise((resolve, reject) => {
      if (ws.readyState !== WebSocket.OPEN) return reject(new Error("closed"));
      const timer = timeout && setTimeout(() => ws.close(), timeout);
      this.pending.set(requestID, { resolve, reject, timer });
      ws.send(
        JSON.stringify({ apiName: "VTubeStudioPublicAPI", apiVersion: "1.0", requestID, messageType, data }),
      );
    });
  }

  async authenticate(ws) {
    const login = async (authenticationToken) =>
      (await this.request(ws, "AuthenticationRequest", { ...PLUGIN, authenticationToken })).authenticated;
    const saved = localStorage.getItem(TOKEN);
    if (saved && (await login(saved))) return;
    this.onStatus("VTube Studio の画面で、moemoe-avatar2d を許可する");
    const { authenticationToken } = await this.request(ws, "AuthenticationTokenRequest", PLUGIN, 0);
    localStorage.setItem(TOKEN, authenticationToken);
    if (!(await login(authenticationToken))) throw new Error("認証できない");
  }

  async session(ws) {
    await this.authenticate(ws);
    let status;
    while (ws === this.ws && this.active) {
      const t = performance.now();
      const [face, list] = await Promise.all([
        this.request(ws, "FaceFoundRequest"),
        this.request(ws, "InputParameterListRequest"),
      ]);
      this.values = Object.fromEntries(list.defaultParameters.map((p) => [p.name, p.value]));
      this.found = face.found;
      this.at = performance.now();
      const next = face.found ? "VTube Studio から受信中" : "VTube Studio が顔を見つけていない";
      if (next !== status) this.onStatus((status = next));
      await new Promise((r) => setTimeout(r, Math.max(0, INTERVAL - (performance.now() - t))));
    }
  }

  read(now) {
    const f = emptyFrame(now),
      v = this.values;
    if (!v || !this.found || now - this.at > STALE) {
      f.confidence = 0;
      return f;
    }
    const m = this.flip ? -1 : 1;
    f.head = {
      yaw: (v.FaceAngleX ?? 0) * this.gain * m,
      pitch: v.FaceAngleY ?? 0,
      roll: (v.FaceAngleZ ?? 0) * m,
    };
    let eyeL = 1 - (v.EyeOpenLeft ?? 1), // キャラの左目 (画面右)
      eyeR = 1 - (v.EyeOpenRight ?? 1);
    if (this.flip) [eyeL, eyeR] = [eyeR, eyeL];
    const gx = clamp(((v.EyeLeftX ?? 0) + (v.EyeRightX ?? 0)) / 2, -1, 1) * m;
    const gy = -clamp(((v.EyeLeftY ?? 0) + (v.EyeRightY ?? 0)) / 2, -1, 1); // こちらは + が下
    f.blendshapes = {
      eyeBlinkLeft: clamp(eyeL, 0, 1),
      eyeBlinkRight: clamp(eyeR, 0, 1),
      // Mapper の既定 (mouthGain 2.4) で MouthOpen の値がそのまま口の開きになる
      jawOpen: clamp(v.MouthOpen ?? 0, 0, 1) / 2.4 + 0.02,
      ...gazeToBlendshapes(gx, gy),
    };
    return f;
  }
}
