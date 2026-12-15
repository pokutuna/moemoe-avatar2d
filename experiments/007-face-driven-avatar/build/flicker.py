# /// script
# requires-python = ">=3.11"
# dependencies = ["playwright==1.65.3", "pillow", "numpy"]
# ///
"""ビューアの線のちらつきと跳びを数で測る。

    AVATAR_OUT=../009-dense-flow/out/orbit-keys-yaw-dist uv run build/flicker.py \\
        [--url http://localhost:8124/007-face-driven-avatar/] [--ctl fade=0 --ctl simplexHold=0] [--tag NAME]

ページの時計を 1 コマ 1/60 秒の仮想の時計に替え、1 コマごとに向きを入れて描いた絵を取る (headless でも実時間に依らない)。
入力はスライダーにして向きだけ直接入れる (スライダーは 1 度刻みに丸まる)。おさげの揺れは止める。

- 止めて揺らす (hold): カメラで顔を止めているときのちらつき。pitch 0 (カメラの正面。向きの三角形の境) で、
  隣り合うキーの中間 (色の勝つキーが替わる所) それぞれに HOLD コマ止め、向きに揺れ (σ = NOISE 度) を足す。
  揺れはカメラと同じく値のなめらかさのフィルタ (1€) を通す。1 コマで BLIP 以上変わった画素の数を、
  向きが動いた分で変わる数と比べる。同じ揺れを pitch +REF_PITCH (三角形の境をまたがない所) で入れ、
  フィルタの後の向きの 1 度あたりに変わる画素の数 k を測る。pitch 0 で、POP (絵の面積の割合) と RATIO × k × (動いた度) の
  どちらも超えたコマを「ちらつき」と数え、1 秒あたりの回数にする (揺れで顔が動くだけのコマは数えない)。
  向きの三角形が替わった回数も数える
- 掃く (sweep): yaw −40〜40 を SPEED 度/秒で動かす (フィルタは止める)。1 コマで JUMP 以上変わった画素の数を、
  前後 SPIKE_WIN コマ (そのコマを除く) の中央値で割り、その最大を「跳び」とする。キーの中間で色が一気に替わると、
  そのコマだけ大きく変わる。線が速く動く所 (キーの間が狭い所のあごなど) は前後のコマも大きいので跳びにならない
  (全体の中央値で割ると、こちらを拾った)
- 動かす (move): カメラで顔を動かしたときの滑らかさ。yaw 12 ± 14 度を MOVE_YAW_S 秒、pitch ±3 度を MOVE_PITCH_S 秒の周期で
  MOVE コマ動かし、30Hz のカメラのように 2 コマごとに σ NOISE 度の揺れを足して、フィルタを通す。1 コマで BLIP 以上
  変わった画素の数と、前後 SPIKE_WIN コマの中央値の差の平均を、変わった画素の数の平均で割った値を「粗さ」、
  中央値 (50 未満は 50) で割った値の最大を「跳び」とする。単体の遊びのように形を遅らせてから一気に追いつかせると、
  どちらも大きくなる
出力: out/flicker[-TAG].json (数) と out/flicker[-TAG].jpg (一番ちらついたコマ、一番跳んだコマ、動かして一番跳んだコマの前後)
最後の行: hold pops/s P (simplex switches S), sweep spike max R, move rough M spike max V
"""

import argparse
import base64
import io
import json
import os
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

FONT = "/System/Library/Fonts/ヒラギノ角ゴシック W3.ttc"
EXP = Path(__file__).resolve().parent.parent
OUT = EXP / os.environ.get("AVATAR_OUT", "out")
SPEED = 15.0  # 度/秒。1 コマ 0.25 度
NOISE = 0.3  # 度。フィルタを通す前の揺れ。顔を止めたときのカメラの値の揺れの目安
HOLD = 120  # コマ (2 秒)
BLIP = 32  # 8bit の灰色の差
POP = 0.0007  # 絵の面積に対する割合 (768 四方で 413 画素)
RATIO = 3.0  # 向きが動いた分で変わる画素の数の何倍を超えたらちらつきとするか
REF_PITCH = 2.0  # 度。向きが動いた分の画素の数を測る所 (pitch 0 の境をまたがない)
JUMP = 64
SPIKE_WIN = 4  # コマ
MOVE = 300  # コマ (5 秒)
MOVE_YAW_S = 5.0  # 秒
MOVE_PITCH_S = 2.7  # 秒

# requestAnimationFrame を仮想の時計で回す。読み込みの間は実の 1 コマごとに 1/60 秒進めて呼ぶ。
# SETUP の後 (window.__manual) は、GRAB が頼んだ 1 コマ分だけ進めて呼ぶ。実の時計で進めると、Python との往復の
# 遅さで 1 回の GRAB の間に何コマ回るかが変わり、時間で溶かす重みやフィルタの値が測るたびに変わる
CLOCK = """(() => {
  const raf = window.requestAnimationFrame.bind(window);
  let v = 0, q = [];
  window.__manual = false; window.__advance = 0;
  window.requestAnimationFrame = cb => { q.push(cb); return q.length; };
  const tick = () => {
    if (!window.__manual || window.__advance > 0) {
      if (window.__manual) window.__advance--;
      v += 1000 / 60;
      const cur = q; q = [];
      for (const cb of cur) cb(v);
    }
    raf(tick);
  };
  raf(tick);
})();"""

GRAB = """async ([yaw, pitch]) => {
  window.__pose = [yaw, pitch];
  window.__advance++;
  await new Promise(r => requestAnimationFrame(r));
  return [document.getElementById('view').toDataURL('image/png'), app.loc ? app.bundle.simplices.indexOf(app.loc.simplex) : null,
          [app.params.yaw, app.params.pitch]];
}"""

SETUP = """ctl => {
  const s = document.getElementById('source');
  s.value = 'slider'; s.dispatchEvent(new Event('change'));
  const sl = app.source;
  window.__pose = [0, 0];
  app.source = { name: 'flicker', read: now => {
    const f = sl.read(now);
    f.head.yaw = window.__pose[0]; f.head.pitch = window.__pose[1];
    return f;
  } };
  document.getElementById('ponytail').checked = false;
  window.__manual = true;
  for (const [k, v] of Object.entries(ctl)) {
    const e = document.getElementById(k);
    if (e.type === 'checkbox') e.checked = v !== '0'; else e.value = v;
    e.dispatchEvent(new Event('input'));
  }
}"""


def gray(url: str) -> np.ndarray:
    im = Image.open(io.BytesIO(base64.b64decode(url.split(",")[1]))).convert("L")
    return np.asarray(im, np.float32)


def crop_pair(fr, i, mask, label, font):
    """コマ i と i+1 を、mask の画素のまわりで切り出して並べる"""
    ys, xs = np.nonzero(mask)
    if not len(xs):
        return []
    cx, cy, h = int(np.median(xs)), int(np.median(ys)), 96
    box = (max(cx - h, 0), max(cy - h, 0), cx + h, cy + h)
    out = []
    for k, lab in ((i, "前"), (i + 1, "後")):
        c = Image.fromarray(fr[k].astype(np.uint8)).convert("RGB").crop(box)
        c = c.resize((384, 384), Image.LANCZOS)
        ImageDraw.Draw(c).text((6, 6), f"{label} {lab}", fill=(0, 0, 200), font=font)
        out.append(c)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:8124/007-face-driven-avatar/")
    ap.add_argument(
        "--ctl",
        action="append",
        default=[],
        metavar="ID=VALUE",
        help="ビューアの入力をこの値に固定する (例: --ctl fade=0、--ctl occSharp=0)",
    )
    ap.add_argument("--tag", default="")
    ap.add_argument(
        "--only",
        choices=["hold", "sweep", "move"],
        help="1 つだけ測る (掃く・動かすだけなら数分で終わる)",
    )
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    rel = OUT.relative_to(EXP).as_posix()
    ctl = dict(c.split("=", 1) for c in a.ctl)
    font = ImageFont.truetype(FONT, 16)
    rng = np.random.default_rng(a.seed)
    tiles = []
    with sync_playwright() as pw:
        b = pw.chromium.launch(
            args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader"]
        )
        pg = b.new_page(viewport={"width": 1200, "height": 900})
        pg.on("console", lambda m: m.type == "error" and print("console:", m.text))
        pg.add_init_script(CLOCK)
        pg.goto(f"{a.url}?bundle={rel}/bundle/manifest.json")
        pg.wait_for_function("window.app && window.app.bundle && window.app.params")
        pg.evaluate(SETUP, ctl)
        poses = pg.evaluate("app.bundle.keys.map(k => k.pose)")
        keys = sorted(p[0] for p in poses if abs(p[1]) < 3)

        def grab(y, p):
            url, sid, used = pg.evaluate(GRAB, [float(y), float(p)])
            return gray(url), sid, used

        def frames(poses):
            out = [grab(y, p) for y, p in poses]
            return (
                np.stack([o[0] for o in out]),
                [o[1] for o in out],
                np.array([o[2] for o in out]),
            )

        def noisy(m, pitch, noise):
            """フィルタと溶かしを落ち着かせてから揺らす。変わった画素の数とフィルタの後の向きの動き (度) を返す"""
            for _ in range(30):
                grab(m, pitch)
            fr, sids, used = frames([(m + ny, pitch + np_) for ny, np_ in noise])
            d = np.abs(np.diff(fr, axis=0))
            per = (d >= BLIP).reshape(len(d), -1).sum(1)
            moved = np.hypot(*np.diff(used, axis=0).T)
            return fr, sids, d, per, moved

        # 止めて揺らす (フィルタあり)
        pg.evaluate("app.mapper.opts.smoothing = true")
        mids = [(p + q) / 2 for p, q in zip(keys, keys[1:]) if -40 <= (p + q) / 2 <= 40]
        if a.only in ("sweep", "move"):
            mids = []
        holds, worst, hold, sweep, move = [], None, None, None, None
        for m in mids:
            noise = rng.normal(0, NOISE, (HOLD, 2))
            _, _, _, rper, rmoved = noisy(m, REF_PITCH, noise)
            k = float(rper.sum() / max(rmoved.sum(), 1e-6))  # 動いた 1 度あたりの画素
            fr, sids, d, per, moved = noisy(m, 0, noise)
            limit = np.maximum(POP * fr[0].size, RATIO * k * moved)
            switches = sum(a != b for a, b in zip(sids, sids[1:]) if a is not None)
            holds.append(
                {
                    "yaw": round(m, 2),
                    "pops": int((per > limit).sum()),
                    "simplex_switches": switches,
                    "px_per_frame": round(float(per.mean()), 1),
                    "ref_px_per_frame": round(float(rper.mean()), 1),
                    "px_per_deg": round(k),
                }
            )
            over = per / limit
            if worst is None or over.max() > worst[0]:
                j = int(np.argmax(over))
                worst = (over.max(), m, fr, j, d[j] >= BLIP)
        if mids:
            secs = len(mids) * (HOLD - 1) / 60
            pops = sum(h["pops"] for h in holds) / secs
            sw = sum(h["simplex_switches"] for h in holds)
            hold = {
                "noise_deg": NOISE,
                "frames": HOLD,
                "pop_px": round(POP * fr[0].size),
                "ratio": RATIO,
                "ref_pitch": REF_PITCH,
                "pops_per_s": round(pops, 2),
                "simplex_switches": sw,
                "worst": sorted(holds, key=lambda h: (-h["pops"], -h["px_per_frame"]))[
                    :5
                ],
                "all": holds,
            }
            _, m, fr, j, mask = worst
            tiles += crop_pair(fr, j, mask, f"揺らす yaw {m:.1f}", font)

        # 掃く (フィルタなし)
        if a.only in (None, "sweep"):
            pg.evaluate("app.mapper.opts.smoothing = false")
            ys = np.arange(-40, 40 + 1e-6, SPEED / 60)
            for _ in range(10):  # 溶かしの途中から始めない
                grab(ys[0], 0)
            fr, _, _ = frames([(y, 0) for y in ys])
            d = np.abs(np.diff(fr, axis=0))
            jump = (d >= JUMP).reshape(len(d), -1).sum(1)
            med = float(np.median(jump)) or 1.0
            near = np.array(
                [
                    np.median(
                        np.r_[
                            jump[max(i - SPIKE_WIN, 0) : i],
                            jump[i + 1 : i + 1 + SPIKE_WIN],
                        ]
                    )
                    for i in range(len(jump))
                ]
            )
            spike = jump / np.maximum(near, med * 0.25)
            top = np.argsort(spike)[::-1][:5]
            sweep = {
                "speed_deg_s": SPEED,
                "jump_median": med,
                "jump_max_over_median": round(float(jump.max() / med), 2),
                "spike_max": round(float(spike.max()), 2),
                "top_spike": [
                    {
                        "yaw": float(ys[i]),
                        "px": int(jump[i]),
                        "spike": round(float(spike[i]), 2),
                    }
                    for i in top
                ],
            }
            i = int(top[0])
            tiles += crop_pair(
                fr, i, d[i] >= JUMP, f"掃く 跳び yaw {ys[i]:g}→{ys[i + 1]:g}", font
            )

        # 動かす (フィルタあり)
        if a.only in (None, "move"):
            pg.evaluate("app.mapper.opts.smoothing = true")
            mrng = np.random.default_rng(a.seed + 1)
            noise = mrng.normal(0, NOISE, (MOVE // 2 + 1, 2))
            t = np.arange(MOVE) / 60
            path = [
                (
                    12 + 14 * np.sin(2 * np.pi * ti / MOVE_YAW_S) + noise[i // 2][0],
                    3 * np.sin(2 * np.pi * ti / MOVE_PITCH_S) + noise[i // 2][1],
                )
                for i, ti in enumerate(t)
            ]
            for _ in range(20):
                grab(*path[0])
            fr, _, used = frames(path)
            d = np.abs(np.diff(fr, axis=0))
            per = (d >= BLIP).reshape(len(d), -1).sum(1).astype(float)
            near = np.array(
                [
                    np.median(
                        np.r_[per[max(i - SPIKE_WIN, 0) : i], per[i + 1 : i + 1 + SPIKE_WIN]]
                    )
                    for i in range(len(per))
                ]
            )
            spike = per / np.maximum(near, 50)
            top = np.argsort(spike)[::-1][:5]
            move = {
                "frames": MOVE,
                "noise_deg": NOISE,
                "rough": round(float(np.abs(per - near).mean() / per.mean()), 3),
                "spike_max": round(float(spike.max()), 2),
                "spikes_over2": int((spike > 2).sum()),
                "top_spike": [
                    {
                        "frame": int(i),
                        "yaw": round(float(used[i][0]), 2),
                        "pitch": round(float(used[i][1]), 2),
                        "px": int(per[i]),
                        "spike": round(float(spike[i]), 2),
                    }
                    for i in top
                ],
            }
            i = int(top[0])
            tiles += crop_pair(fr, i, d[i] >= BLIP, f"動かす 跳び コマ {i}", font)
        b.close()

    sfx = f"-{a.tag}" if a.tag else ""
    sheet = Image.new("RGB", (384 * len(tiles), 384), "white")
    for k, t in enumerate(tiles):
        sheet.paste(t, (384 * k, 0))
    sheet.save(OUT / f"flicker{sfx}.jpg", quality=90)
    res = {"ctl": ctl, "hold": hold, "sweep": sweep, "move": move}
    (OUT / f"flicker{sfx}.json").write_text(
        json.dumps(res, ensure_ascii=False, indent=1)
    )
    msg = []
    if hold:
        msg.append(
            f"hold pops/s {hold['pops_per_s']} (simplex switches {hold['simplex_switches']})"
        )
    if sweep:
        msg.append(f"sweep spike max {sweep['spike_max']}")
    if move:
        msg.append(f"move rough {move['rough']} spike max {move['spike_max']}")
    print(", ".join(msg), "->", OUT / f"flicker{sfx}.json")


if __name__ == "__main__":
    main()
