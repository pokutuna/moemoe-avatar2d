// 白背景の下地から、キャラの内側の切り抜き (黒 = キャラ、白 = 背景) を作る。束のファイルは変えず、読み込んだ絵から作る。
// これは内側を不透明にするためだけのもので、輪郭の半透明は renderer.js が「白の上の暗さ」から戻すので、
// 少し内側に削っておく。眼鏡のはみ出しや線も同じく暗さから拾う

const WHITE = 240; // RGB がどれもこれ以上なら白
const HOLE = 20; // 端につながらない白でも、これより大きければ背景 (おさげと首のすき間など)。下地は目と口を消した絵なので白い部分が無い
const ERODE = 2;
// 輪郭線が無い所 (おさげの下側など) では塗りが直接白に接する。塗りと白の混ざった淡い画素は背景に含め、
// 色の濃い塗りは削らない。灰色 (線と白の混ざり) は削ったままにする
const PALE = 215; // RGB がどれもこれ以上で
const PALE_CHROMA = 27; // 色味がこれ以下なら、背景から PALE_STEPS 画素まで背景を広げる
const PALE_STEPS = 3;
const FILL_CHROMA = 45; // 色味がこれ以上で FILL_MAX_MIN より暗い画素は塗りとみなす
const FILL_MAX_MIN = 190;

export function makeMatte(img) {
  const w = img.width,
    h = img.height;
  const cv = document.createElement("canvas");
  cv.width = w;
  cv.height = h;
  const cx = cv.getContext("2d", { willReadFrequently: true });
  cx.drawImage(img, 0, 0);
  const data = cx.getImageData(0, 0, w, h),
    d = data.data;
  const white = new Uint8Array(w * h);
  for (let i = 0; i < w * h; i++)
    white[i] = Math.min(d[i * 4], d[i * 4 + 1], d[i * 4 + 2]) >= WHITE ? 1 : 0;

  // 白のつながりを塗り分け、背景にするものを選ぶ
  const inside = new Uint8Array(w * h).fill(1);
  const seen = new Uint8Array(w * h);
  const stack = new Int32Array(w * h);
  for (let start = 0; start < w * h; start++) {
    if (!white[start] || seen[start]) continue;
    const region = [];
    let n = 0,
      edge = false;
    stack[n++] = start;
    seen[start] = 1;
    while (n) {
      const i = stack[--n],
        x = i % w,
        y = (i / w) | 0;
      region.push(i);
      if (x === 0 || y === 0 || x === w - 1 || y === h - 1) edge = true;
      for (const j of [x > 0 ? i - 1 : -1, x < w - 1 ? i + 1 : -1, i - w, i + w]) {
        if (j < 0 || j >= w * h || seen[j] || !white[j]) continue;
        seen[j] = 1;
        stack[n++] = j;
      }
    }
    if (edge || region.length >= HOLE) for (const i of region) inside[i] = 0;
  }

  const min = (i) => Math.min(d[i * 4], d[i * 4 + 1], d[i * 4 + 2]);
  const chroma = (i) => Math.max(d[i * 4], d[i * 4 + 1], d[i * 4 + 2]) - min(i);

  // 背景を淡い画素へ広げる
  for (let k = 0; k < PALE_STEPS; k++) {
    const grow = [];
    for (let i = 0; i < w * h; i++) {
      if (!inside[i] || min(i) < PALE || chroma(i) > PALE_CHROMA) continue;
      const x = i % w;
      if ((x > 0 && !inside[i - 1]) || (x < w - 1 && !inside[i + 1]) || inside[i - w] === 0 || inside[i + w] === 0)
        grow.push(i);
    }
    for (const i of grow) inside[i] = 0;
  }

  // 内側に削る (絵の端は削らない)
  let cur = inside;
  for (let k = 0; k < ERODE; k++) {
    const next = cur.slice();
    for (let y = 0; y < h; y++)
      for (let x = 0; x < w; x++) {
        const i = y * w + x;
        if (
          cur[i] &&
          ((x > 0 && !cur[i - 1]) || (x < w - 1 && !cur[i + 1]) || (y > 0 && !cur[i - w]) || (y < h - 1 && !cur[i + w]))
        )
          next[i] = 0;
      }
    cur = next;
  }
  for (let i = 0; i < w * h; i++) if (inside[i] && chroma(i) >= FILL_CHROMA && min(i) < FILL_MAX_MIN) cur[i] = 1;

  for (let i = 0; i < w * h; i++) {
    const v = cur[i] ? 0 : 255;
    d[i * 4] = d[i * 4 + 1] = d[i * 4 + 2] = v;
    d[i * 4 + 3] = 255;
  }
  cx.putImageData(data, 0, 0);
  return cv;
}
