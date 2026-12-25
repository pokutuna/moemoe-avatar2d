// WebGL2 の描画。フレームバッファに次の順で重ねてから、仕上げで画面に出す。
//
// 1. 下地: 単体のキーの下地 (瞳・口・眼鏡を消した絵) を、対応点メッシュで今の向きの形に寄せて重みで混ぜる。
//    頂点 = Σ w_k P_k、各キーの絵は P_k の位置から引く。メッシュから捨てた三角形の穴は、先に敷いた単純な重ね合わせで埋まる
// 2. 瞳と口: rig.drawParts が画面の座標で描いた透明なキャンバスを重ねる
// 3. 眼鏡: 各キーの眼鏡の層を 1 と同じメッシュで寄せて重ねる。瞳より手前なので、まばたきで枠が欠けない
//    枠を値で持つ束 (011) では、枠とブリッジは 2 のキャンバスに描いてあり、ここで重ねるのはつるだけ。枠の内側には描かない
// 4. 仕上げ: 出力の画素から元の画素を引く逆写像を 3 つ重ねる
//    - roll: 頭 (首の付け根から見て上の方) を首の付け根を軸に回す
//    - pitch (近似): 上下のキーが無いとき、顔の中ほどを上下にずらす (球の表面が回るように中心ほど大きく)
//    - おさげ: 005 と同じ 2 段のばね
//
// キーの下地と眼鏡はキーごとに一度だけ GPU に送る。毎フレーム送るのは 2 のキャンバスだけ

const VS_MESH = `#version 300 es
in vec2 a0; in vec2 a1; in vec2 a2; in vec3 aOcc;
uniform vec3 w; uniform float size;
out vec2 p0; out vec2 p1; out vec2 p2; out float occ;
void main() {
  vec2 p = w.x * a0 + w.y * a1 + w.z * a2;
  p0 = a0; p1 = a1; p2 = a2; occ = dot(w, aOcc); // キーごとの occ を形の重みで混ぜる (単体の境で連続)
  gl_Position = vec4(p.x / size * 2.0 - 1.0, 1.0 - p.y / size * 2.0, 0.0, 1.0);
}`;
// キーの絵は r_k (x, y, w, h) の範囲に置かれた画像。範囲の外は透明。色は透明度を掛けて混ぜる。
// 色の重み cw は形の重み w とは別 (w を尖らせたもの)。離れたキーの線が薄く透けて二重に見えるのを抑える
const SAMPLE = `
uniform sampler2D t0, t1, t2; uniform vec3 w; uniform vec3 cw; uniform vec4 r0, r1, r2;
vec4 at(sampler2D t, vec4 r, vec2 p) {
  vec2 uv = (p - r.xy) / r.zw;
  if (any(lessThan(uv, vec2(0.0))) || any(greaterThan(uv, vec2(1.0)))) return vec4(0.0);
  vec4 c = texture(t, uv);
  return vec4(c.rgb * c.a, c.a);
}
// 線が片方のキーにしか無い所 (耳・横の髪の描き方の違い) は、半々に混ぜると灰色の汚れになる。
// キーどうしの濃さ (インク) の差が大きい画素だけ、重みをさらに尖らせて近いキーの絵を勝たせる (inkSharp = 0 で無効)
uniform float inkSharp;
// 線がキーどうしで合わない所 (densify.py が点ごとに測った occ) も、同じように重みを尖らせる (occSharp = 0 で無効)
uniform float occSharp;
// 線が合わない所を、角度で尖らせる代わりに、遊びを持たせて時間で溶かして替える (useFade = 1)。fw はその重み
uniform float useFade; uniform vec3 fw;
float ink(vec4 c) { return c.a - dot(c.rgb, vec3(0.299, 0.587, 0.114)); } // 白の上に置いたときの暗さ (c は透明度を掛けた色)
vec4 mixKeys(vec2 q0, vec2 q1, vec2 q2, float occ) {
  vec4 a0 = at(t0, r0, q0), a1 = at(t1, r1, q1), a2 = at(t2, r2, q2);
  vec3 k = vec3(ink(a0), ink(a1), ink(a2));
  vec3 on = step(vec3(0.02), cw);
  float hi = max(max(mix(-1.0, k.x, on.x), mix(-1.0, k.y, on.y)), mix(-1.0, k.z, on.z));
  float lo = min(min(mix(2.0, k.x, on.x), mix(2.0, k.y, on.y)), mix(2.0, k.z, on.z));
  float g = 1.0 + inkSharp * clamp(hi - lo, 0.0, 1.0) + occSharp * occ;
  vec3 c;
  if (useFade > 0.5) {
    // 尖らせる強さ (g - 1) が 1 を超える所は、時間で溶かして替える重み fw だけで混ぜる (colorfade.js)。角度で跳ばない
    c = mix(max(cw, vec3(0.0)), fw, clamp(g - 1.0, 0.0, 1.0));
  } else {
    c = pow(max(cw, vec3(0.0)), vec3(g));
  }
  c /= max(c.x + c.y + c.z, 1e-6);
  vec4 s = c.x * a0 + c.y * a1 + c.z * a2;
  return s.a > 1e-4 ? vec4(s.rgb / s.a, s.a) : vec4(0.0);
}`;
// 眼鏡の枠を値から描く束で、つるの絵を枠の外側 (x が cut の範囲の外) だけに描く。cut.x >= cut.y なら全部描く
const CUT = `
uniform vec2 cut;
float outside() { return gl_FragCoord.x > cut.x && gl_FragCoord.x < cut.y ? 0.0 : 1.0; }`;
const FS_MESH = `#version 300 es
precision highp float;
in vec2 p0; in vec2 p1; in vec2 p2; in float occ;
${SAMPLE}
${CUT}
out vec4 color;
void main() { color = mixKeys(p0, p1, p2, occ); color.a *= outside(); }`;
const VS_QUAD = `#version 300 es
in vec2 pos; out vec2 uv;
void main() { uv = vec2(pos.x * 0.5 + 0.5, 0.5 - pos.y * 0.5); gl_Position = vec4(pos, 0.0, 1.0); }`;
// 全面に敷く単純な重ね合わせ (メッシュの穴埋め)
const FS_FILL = `#version 300 es
precision highp float;
in vec2 uv; uniform float size;
${SAMPLE}
${CUT}
out vec4 color;
uniform float tint;
void main() { vec2 p = uv * size; color = mixKeys(p, p, p, 0.0); color.a *= outside(); color.rgb = mix(color.rgb, vec3(1.0, 0.0, 1.0), tint * 0.5); }`;
const FS_COPY = `#version 300 es
precision highp float;
in vec2 uv; uniform sampler2D img; out vec4 color;
// flipY: フレームバッファの絵 (下の行が先) を写すとき 1。opacity: 濃さ
uniform float flipY; uniform float opacity;
void main() { color = texture(img, vec2(uv.x, flipY > 0.5 ? 1.0 - uv.y : uv.y)); color.a *= opacity; }`;
const FS_POST = `#version 300 es
precision highp float;
in vec2 uv; out vec4 color;
uniform sampler2D img, m0, m1, m2;
uniform vec3 w; uniform float size;
uniform float hasTail, th1, th2; uniform vec2 root, tip;
uniform float roll; uniform vec2 neck;
uniform float pitch; uniform vec2 headC; uniform vec2 headR;
uniform float showMap;
uniform float margin;
// 背景を透かすとき 1。matte はキャラの内側を黒で描いた絵 (matte.js を下地と同じ形に寄せて混ぜたもの)
uniform float transparent; uniform sampler2D matte;

float tailMask(vec2 q) {
  vec2 t = q / size;
  return (w.x * texture(m0, t).r + w.y * texture(m1, t).r + w.z * texture(m2, t).r) * hasTail;
}
// 頭の重み: 首の付け根から見た向き θ (真上が 0) で決める。|θ| < 60° (あごより上と首) は 1、105° より下 (胴) は 0。
// 高さだけで決めると、首から横に離れた所 (おさげ・肩) では重みの変わる幅に対して動く量が大きすぎ、
// 逆写像が解けずにおさげが裂けた。角度で決めると点は首を中心とする円の上を動くだけで、
// 帯の幅 45° なら roll 20° でも θ の写像は単調で裂けない。おさげのマスクを重みに混ぜても境目で裂ける。
// おさげは付け根が頭と回り、毛先は回らないので、重力で垂れるように曲がる
float headW(vec2 q) {
  vec2 d = q - neck;
  float th = abs(atan(d.x, -d.y));
  return smoothstep(radians(105.0), radians(60.0), th);
}
mat2 rot(float a) { float c = cos(a), s = sin(a); return mat2(c, s, -s, c); }

void main() {
  // 余白: 下の辺の中央を止めて縮めて出す (傾けた頭の端が画面で切れないように)。胴の下は画面の下の辺で切れたまま
  vec2 anchor = vec2(0.5 * size, size);
  vec2 p = anchor + (uv * size - anchor) * (1.0 + 2.0 * margin);
  // roll (逆写像): q = neck + R(-a h(q)) (p - neck) をくり返す。h が角度だけで決まるので θ の 1 次元の不動点で、
  // 帯の中で |a h'| < 1 だから収束する
  vec2 q = p;
  for (int i = 0; i < 8; i++) q = neck + rot(-roll * headW(q)) * (p - neck);
  // pitch (近似): 顔の楕円の中ほどほど大きく上下にずらす。上を向くと中身が上へ動く
  vec2 d = (q - headC) / headR;
  float r2 = dot(d, d);
  if (r2 < 1.0) q.y += pitch * headR.y * 0.2 * (1.0 - r2) * smoothstep(neck.y, neck.y - 60.0, q.y);
  // おさげ (005): 重みは引いてくる元の位置のマスクで決める
  vec2 td = tip - root;
  float r = clamp(dot(q - root, td) / dot(td, td), 0.0, 1.0);
  float a = th1 * smoothstep(0.0, 0.6, r) + th2 * smoothstep(0.35, 1.0, r);
  vec2 q0 = q;
  float m = tailMask(q);
  for (int i = 0; i < 5; i++) { q = root + rot(a * m) * (q0 - root); m = tailMask(q); }
  // 絵の外から引く所は白 (端の画素を引き伸ばさない)
  color = any(lessThan(q, vec2(0.0))) || any(greaterThan(q, vec2(size))) ? vec4(1.0)
        : texture(img, vec2(q.x / size, 1.0 - q.y / size));
  if (transparent > 0.5) {
    // 内側は不透明。外側と輪郭は、白の上の暗さを透明度にして、混ざった白を引く
    bool off = any(lessThan(q, vec2(0.0))) || any(greaterThan(q, vec2(size)));
    float inner = off ? 0.0 : 1.0 - texture(matte, vec2(q.x / size, 1.0 - q.y / size)).r;
    float dark = clamp((1.0 - min(color.r, min(color.g, color.b)) - 0.03) / 0.97, 0.0, 1.0);
    float al = max(inner, dark);
    color = vec4(clamp((color.rgb - (1.0 - al)) / max(al, 1e-4), 0.0, 1.0), al);
  }
  if (showMap > 0.5) color.rgb = mix(color.rgb, vec3(1.0, 0.0, 0.0), 0.5 * m * r);
}`;

export class Renderer {
  constructor(canvas, size) {
    const gl = canvas.getContext("webgl2", {
      premultipliedAlpha: false,
      preserveDrawingBuffer: true,
    });
    if (!gl) throw new Error("WebGL2 が使えない");
    this.gl = gl;
    this.size = size;
    this.mesh = this.program(VS_MESH, FS_MESH);
    this.fill = this.program(VS_QUAD, FS_FILL);
    this.copy = this.program(VS_QUAD, FS_COPY);
    this.post = this.program(VS_QUAD, FS_POST);
    this.quad = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, this.quad);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
    this.maskTex = [0, 1, 2].map(() => this.texture(1, 1));
    this.maskSrc = [];
    this.blank = this.texture(1, 1);
    this.partsTex = this.texture(size, size);
    this.target = this.texture(size, size);
    this.fbo = gl.createFramebuffer();
    gl.bindFramebuffer(gl.FRAMEBUFFER, this.fbo);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, this.target, 0);
    // 単体が替わったときに溶かす、前の単体の下地 (colorfade.js の SimplexHold)
    this.prevTarget = this.texture(size, size);
    this.prevFbo = gl.createFramebuffer();
    gl.bindFramebuffer(gl.FRAMEBUFFER, this.prevFbo);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, this.prevTarget, 0);
    this.matteTarget = this.texture(size, size);
    this.matteFbo = gl.createFramebuffer();
    gl.bindFramebuffer(gl.FRAMEBUFFER, this.matteFbo);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, this.matteTarget, 0);
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    this.vaos = new Map();
    this.keyTex = new Map();
  }

  program(vs, fs) {
    const gl = this.gl;
    const sh = (type, src) => {
      const s = gl.createShader(type);
      gl.shaderSource(s, src);
      gl.compileShader(s);
      if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
      return s;
    };
    const p = gl.createProgram();
    gl.attachShader(p, sh(gl.VERTEX_SHADER, vs));
    gl.attachShader(p, sh(gl.FRAGMENT_SHADER, fs));
    gl.linkProgram(p);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p));
    const U = new Proxy({}, { get: (c, n) => (n in c ? c[n] : (c[n] = gl.getUniformLocation(p, n))) });
    return { p, U };
  }

  texture(w, h, src) {
    const gl = this.gl,
      t = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, t);
    if (src) gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, src);
    else gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, w, h, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
    for (const [k, v] of [
      [gl.TEXTURE_MIN_FILTER, gl.LINEAR],
      [gl.TEXTURE_MAG_FILTER, gl.LINEAR],
      [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE],
      [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE],
    ])
      gl.texParameteri(gl.TEXTURE_2D, k, v);
    return t;
  }

  upload(tex, src) {
    const gl = this.gl;
    gl.bindTexture(gl.TEXTURE_2D, tex);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, src);
  }

  /** キーの下地と眼鏡のテクスチャ (初めて使うときに作る) */
  keyTextures(key) {
    let t = this.keyTex.get(key);
    if (t) return t;
    const S = this.size;
    t = {
      base: this.texture(0, 0, key.baseImg),
      baseRect: [0, 0, S, S],
      glasses: key.glasses ? this.texture(0, 0, key.glasses.img) : null,
      glassesRect: key.glasses
        ? [key.glasses.rect[0], key.glasses.rect[1], key.glasses.img.width, key.glasses.img.height]
        : [0, 0, 1, 1],
    };
    this.keyTex.set(key, t);
    return t;
  }

  /** キーの切り抜きのテクスチャ (透かすときだけ使う) */
  matteTexture(key, t) {
    t.matte ??= this.texture(0, 0, key.matteImg);
    t.matteRect = t.baseRect;
  }

  /** 単体ごとの頂点配列 (3 キー分の位置)。2 キーの単体は 3 つめに 1 つめを入れ、重み 0 で使う */
  vao(simplex) {
    if (this.vaos.has(simplex)) return this.vaos.get(simplex);
    const gl = this.gl,
      v = gl.createVertexArray();
    gl.bindVertexArray(v);
    const pts = [0, 1, 2].map((i) => simplex.points[Math.min(i, simplex.points.length - 1)]);
    pts.forEach((arr, i) => {
      const b = gl.createBuffer();
      gl.bindBuffer(gl.ARRAY_BUFFER, b);
      gl.bufferData(gl.ARRAY_BUFFER, arr, gl.STATIC_DRAW);
      const loc = gl.getAttribLocation(this.mesh.p, `a${i}`);
      gl.enableVertexAttribArray(loc);
      gl.vertexAttribPointer(loc, 2, gl.FLOAT, false, 0, 0);
    });
    // 点ごとの occ。無い束 (まばらなメッシュ・古い束) は定数 0
    const occLoc = gl.getAttribLocation(this.mesh.p, "aOcc");
    if (occLoc >= 0) {
      if (simplex.occ) {
        const b = gl.createBuffer();
        gl.bindBuffer(gl.ARRAY_BUFFER, b);
        gl.bufferData(gl.ARRAY_BUFFER, simplex.occ, gl.STATIC_DRAW);
        gl.enableVertexAttribArray(occLoc);
        gl.vertexAttribPointer(occLoc, 3, gl.FLOAT, false, 0, 0);
      } else {
        gl.disableVertexAttribArray(occLoc);
        gl.vertexAttrib3f(occLoc, 0, 0, 0);
      }
    }
    const ib = gl.createBuffer();
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, ib);
    gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, simplex.tris, gl.STATIC_DRAW);
    gl.bindVertexArray(null);
    const rec = { v, n: simplex.tris.length };
    this.vaos.set(simplex, rec);
    return rec;
  }

  /** layer: "base" | "glasses" | "matte" */
  bindKeys(prog, keys, w, cw, layer) {
    const gl = this.gl;
    for (let i = 0; i < 3; i++) {
      const t = w[i] > 0 && keys[i] ? this.keyTextures(keys[i]) : null;
      if (t && layer === "matte") this.matteTexture(keys[i], t);
      gl.activeTexture(gl.TEXTURE0 + i);
      gl.bindTexture(gl.TEXTURE_2D, (t && t[layer]) || this.blank);
      gl.uniform1i(prog.U[`t${i}`], i);
      gl.uniform4f(prog.U[`r${i}`], ...(t ? t[`${layer}Rect`] : [0, 0, 1, 1]));
    }
    gl.uniform3f(prog.U.w, w[0], w[1], w[2]);
    gl.uniform3f(prog.U.cw, cw[0], cw[1], cw[2]);
    gl.uniform1f(prog.U.inkSharp, this.inkSharp ?? 0);
    if (prog.U.occSharp) gl.uniform1f(prog.U.occSharp, this.occSharp ?? 0);
    gl.uniform1f(prog.U.useFade, this.fw ? 1 : 0);
    const fw = this.fw ?? [0, 0, 0];
    gl.uniform3f(prog.U.fw, fw[0], fw[1], fw[2]);
    gl.uniform1f(prog.U.size, this.size);
    gl.uniform2f(prog.U.cut, ...((layer === "glasses" && this.cut) || [0, 0]));
  }

  quadDraw(prog) {
    const gl = this.gl;
    gl.bindVertexArray(null);
    gl.bindBuffer(gl.ARRAY_BUFFER, this.quad);
    const loc = gl.getAttribLocation(prog.p, "pos");
    gl.enableVertexAttribArray(loc);
    gl.vertexAttribPointer(loc, 2, gl.FLOAT, false, 0, 0);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  }

  meshDraw(simplex) {
    const gl = this.gl;
    const { v, n } = this.vao(simplex);
    gl.bindVertexArray(v);
    gl.drawElements(gl.TRIANGLES, n, gl.UNSIGNED_SHORT, 0);
    gl.bindVertexArray(null);
  }

  /**
   * @param {object} f  { simplex, weights, keys[] (単体のキー), parts (瞳と口のキャンバス), glasses (bool),
   *   glassesCut (眼鏡の層を描かない x の範囲 [左, 右]。無ければ全部描く),
   *   masks[] (キーのおさげ画像 or null), tail: {root, tip, th1, th2} | null, roll (rad), neck,
   *   pitch (-1〜1), head: {c, r}, showMap, warp, colorWeights (色の重み。無ければ weights),
   *   shapeWeights (メッシュの形の重み。単体の外へ延ばした負の値もありうる。無ければ weights),
   *   fadeWeights (線が合わない所の色の重み。colorfade.js。無ければ角度で尖らせる),
   *   prev: { simplex, weights, shapeWeights, colorWeights, fadeWeights, keys, a } (溶かしている前の単体。a はその濃さ),
   *   margin (余白。画面の幅に対する左右それぞれの割合),
   *   matte (背景を透かす。キーに matteImg があること) }
   */
  draw(f) {
    const gl = this.gl,
      S = this.size;
    this.inkSharp = f.inkSharp ?? 0;
    this.occSharp = f.occSharp ?? 0;
    this.cut = f.glassesCut;
    const pad3 = (x) => [...x, 0, 0].slice(0, 3);
    // 描く単体 (今のもの、溶かしている途中なら前のもの)。形の重み w、色の重み cw、線の溶かしの重み fw、キー
    const layer = (g) => ({
      simplex: g.simplex,
      w: pad3(g.shapeWeights ?? g.weights),
      mw: pad3(g.weights),
      cw: pad3(g.colorWeights ?? g.weights),
      fw: g.fadeWeights ? pad3(g.fadeWeights) : null,
      keys: [...g.keys, null, null].slice(0, 3),
    });
    const cur = layer(f);
    const PV = f.prev && f.prev.a > 0 ? f.prev : null;
    const base = (L, name = "base") => {
      gl.disable(gl.BLEND);
      gl.clearColor(1, 1, 1, 1);
      gl.clear(gl.COLOR_BUFFER_BIT);
      gl.useProgram(this.fill.p);
      this.bindKeys(this.fill, L.keys, L.w, L.cw, name);
      gl.uniform1f(this.fill.U.tint, f.showMap && f.warp && name === "base" ? 1 : 0); // メッシュの穴を見えるように
      this.quadDraw(this.fill);
      if (f.warp) {
        gl.useProgram(this.mesh.p);
        this.bindKeys(this.mesh, L.keys, L.w, L.cw, name);
        this.meshDraw(L.simplex);
      }
    };
    const glasses = (L) => {
      if (f.warp) {
        gl.useProgram(this.mesh.p);
        this.bindKeys(this.mesh, L.keys, L.w, L.cw, "glasses");
        this.meshDraw(L.simplex);
      } else {
        gl.useProgram(this.fill.p);
        this.bindKeys(this.fill, L.keys, L.w, L.cw, "glasses");
        gl.uniform1f(this.fill.U.tint, 0);
        this.quadDraw(this.fill);
      }
    };
    // 1. 下地 2. 瞳と口 3. 眼鏡 を、単体ごとに 1 枚の絵に仕上げる
    this.upload(this.partsTex, f.parts);
    const scene = (L) => {
      this.fw = L.fw;
      base(L);
      gl.enable(gl.BLEND);
      gl.blendFuncSeparate(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA, gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
      gl.useProgram(this.copy.p);
      gl.activeTexture(gl.TEXTURE0);
      gl.bindTexture(gl.TEXTURE_2D, this.partsTex);
      gl.uniform1i(this.copy.U.img, 0);
      gl.uniform1f(this.copy.U.flipY, 0);
      gl.uniform1f(this.copy.U.opacity, 1);
      this.quadDraw(this.copy);
      if (f.glasses) glasses(L);
    };
    gl.viewport(0, 0, S, S);
    if (PV) {
      gl.bindFramebuffer(gl.FRAMEBUFFER, this.prevFbo);
      scene(layer(PV));
    }
    gl.bindFramebuffer(gl.FRAMEBUFFER, this.fbo);
    scene(cur);
    // 前の単体の絵を濃さ a で重ねる。線を別々に薄めて重ねると、重なった所しか元の濃さにならず線が薄れる
    if (PV) {
      gl.useProgram(this.copy.p);
      gl.activeTexture(gl.TEXTURE0);
      gl.bindTexture(gl.TEXTURE_2D, this.prevTarget);
      gl.uniform1i(this.copy.U.img, 0);
      gl.uniform1f(this.copy.U.flipY, 1);
      gl.uniform1f(this.copy.U.opacity, PV.a);
      this.quadDraw(this.copy);
    }
    gl.disable(gl.BLEND);

    // 透かすとき: 下地と同じ形と重みで、切り抜きをもう 1 枚に描く
    if (f.matte) {
      const matte = (L) => {
        this.fw = L.fw;
        base(L, "matte");
      };
      if (PV) {
        gl.bindFramebuffer(gl.FRAMEBUFFER, this.prevFbo);
        matte(layer(PV));
      }
      gl.bindFramebuffer(gl.FRAMEBUFFER, this.matteFbo);
      matte(cur);
      if (PV) {
        gl.enable(gl.BLEND);
        gl.useProgram(this.copy.p);
        gl.activeTexture(gl.TEXTURE0);
        gl.bindTexture(gl.TEXTURE_2D, this.prevTarget);
        gl.uniform1i(this.copy.U.img, 0);
        gl.uniform1f(this.copy.U.flipY, 1);
        gl.uniform1f(this.copy.U.opacity, PV.a);
        this.quadDraw(this.copy);
        gl.disable(gl.BLEND);
      }
    }

    // 4. 仕上げ
    // おさげのマスクは変わったときだけ送る。重みは見えているキーだけで配り直す
    f.masks.forEach((m, i) => {
      if (m && this.maskSrc[i] !== m) this.upload(this.maskTex[i], m);
      this.maskSrc[i] = m;
    });
    const mw = cur.mw.map((x, i) => (f.masks[i] ? x : 0));
    const ms = mw.reduce((a, b) => a + b, 0) || 1;
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    gl.viewport(0, 0, gl.canvas.width, gl.canvas.height);
    const P = this.post;
    gl.useProgram(P.p);
    gl.activeTexture(gl.TEXTURE0);
    gl.bindTexture(gl.TEXTURE_2D, this.target);
    gl.uniform1i(P.U.img, 0);
    for (let i = 0; i < 3; i++) {
      gl.activeTexture(gl.TEXTURE1 + i);
      gl.bindTexture(gl.TEXTURE_2D, f.masks[i] ? this.maskTex[i] : this.blank);
      gl.uniform1i(P.U[`m${i}`], 1 + i);
    }
    gl.activeTexture(gl.TEXTURE4);
    gl.bindTexture(gl.TEXTURE_2D, f.matte ? this.matteTarget : this.blank);
    gl.uniform1i(P.U.matte, 4);
    gl.uniform1f(P.U.transparent, f.matte ? 1 : 0);
    gl.uniform3f(P.U.w, mw[0] / ms, mw[1] / ms, mw[2] / ms);
    gl.uniform1f(P.U.size, S);
    const t = f.tail;
    gl.uniform1f(P.U.hasTail, t ? 1 : 0);
    gl.uniform2f(P.U.root, ...(t ? t.root : [0, 0]));
    gl.uniform2f(P.U.tip, ...(t ? t.tip : [0, 1]));
    gl.uniform1f(P.U.th1, t ? t.th1 : 0);
    gl.uniform1f(P.U.th2, t ? t.th2 : 0);
    gl.uniform1f(P.U.roll, f.roll);
    gl.uniform2f(P.U.neck, ...f.neck);
    gl.uniform1f(P.U.pitch, f.pitch);
    gl.uniform2f(P.U.headC, ...f.head.c);
    gl.uniform2f(P.U.headR, ...f.head.r);
    gl.uniform1f(P.U.showMap, f.showMap ? 1 : 0);
    gl.uniform1f(P.U.margin, f.margin ?? 0);
    this.quadDraw(P);
  }
}
