# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["numpy", "opencv-python"]
# ///
"""連番画像からおさげ (サイドのポニーテール) を見つけ、揺れの地図の元になる値を書き出す。

この絵の塗りは平坦なので色で分ける。髪の茶色のかたまりのうち、頭より下 (上端が TOP_Y より下) にあるものをおさげ、
小さいピンクのかたまりをヘアゴムとする。シャツもピンクだが大きいので面積で分かれる。

- 付け根: おさげの上端の中央 (ヘアゴムのすぐ下)
- 毛先: おさげの画素のうち付け根から一番遠い点
- マスク: おさげ + ヘアゴムを線の太さぶん太らせて、ぼかしたもの。ビューアで揺れの重みに使う

例:
  uv run experiments/005-orbit-ponytail-sway/extract_ponytail.py experiments/004-orbit-eye-part/out/base
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
TOP_Y = 560  # おさげの上端はこれより下 (768 の絵で)
MIN_AREA = 800
TIE_AREA = (300, 2000)
LINE = 9  # 輪郭線を含めるために太らせる量 (px)
BLUR = 12  # マスクをぼかす量 (σ, px)。周りも少し一緒に動かして、境目の段差を出さない


def components(mask: np.ndarray) -> list[tuple[np.ndarray, np.ndarray, np.ndarray]]:
    n, lab, st, cen = cv2.connectedComponentsWithStats(
        mask.astype(np.uint8), connectivity=4
    )
    return [(lab == i, st[i], cen[i]) for i in range(1, n)]


def find(frame: np.ndarray) -> tuple[dict | None, np.ndarray]:
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV).astype(int)
    h, s, v = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    brown = (h >= 5) & (h <= 25) & (s > 60) & (v > 120) & (v < 230)
    pink = ((h >= 160) | (h <= 3)) & (s > 60) & (v > 150)

    tail = np.zeros(frame.shape[:2], bool)
    for m, st, _ in components(brown):
        if st[4] >= MIN_AREA and st[1] > TOP_Y:
            tail |= m
    if not tail.any():
        return None, np.zeros(frame.shape[:2], np.uint8)

    ys, xs = np.nonzero(tail)
    top = ys.min()
    ties = [
        (m, c)
        for m, st, c in components(pink)
        if TIE_AREA[0] <= st[4] <= TIE_AREA[1] and abs(st[1] + st[3] - top) < 40
    ]
    tie = (
        min(ties, key=lambda t: abs(t[1][0] - xs[ys < top + 10].mean()))[0]
        if ties
        else np.zeros_like(tail)
    )
    # 付け根はヘアゴムがあってもおさげの上端の中央に揃える (ヘアゴムが隠れるフレームとの間で跳ばないように)
    root = np.array([xs[ys < top + 10].mean(), top])
    d = np.hypot(xs - root[0], ys - root[1])
    tip = np.array([xs[d.argmax()], ys[d.argmax()]])

    m = (tail | tie).astype(np.uint8)
    m = cv2.dilate(
        m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * LINE + 1, 2 * LINE + 1))
    )
    m = cv2.GaussianBlur(m.astype(np.float32), (0, 0), BLUR)
    m = np.clip(m * 1.6, 0, 1)  # ぼかしで中まで薄くならないように
    # シャツ (大きいピンク) の側は動かさない。ぼかした重みが肩の線まで届くと、肩ごと回ってしまう。
    # 間の輪郭線は、おさげとシャツの塗りのうち近い方に属するとする
    shirt = np.zeros_like(tail)
    for c, st, _ in components(pink):
        if st[4] > TIE_AREA[1]:
            shirt |= c
    if shirt.any():
        d_tail = cv2.distanceTransform((~(tail | tie)).astype(np.uint8), cv2.DIST_L2, 5)
        d_shirt = cv2.distanceTransform((~shirt).astype(np.uint8), cv2.DIST_L2, 5)
        m[d_shirt < d_tail] = 0
    rec = {
        "root": [round(float(root[0]), 1), round(float(root[1]), 1)],
        "tip": [int(tip[0]), int(tip[1])],
        "area": int(tail.sum()),
        "tie": bool(ties),
    }
    return rec, (m * 255).astype(np.uint8)


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("frames", help="連番 PNG のディレクトリ")
    ap.add_argument("-o", "--out", default=str(HERE / "out"))
    args = ap.parse_args()

    out = Path(args.out)
    (out / "mask").mkdir(parents=True, exist_ok=True)
    paths = sorted(Path(args.frames).glob("*.png"))
    records = []
    for i, p in enumerate(paths):
        rec, mask = find(cv2.imread(str(p)))
        cv2.imwrite(str(out / "mask" / f"{i:04d}.png"), mask)
        records.append({"frame": i, "ponytail": rec})
    (out / "ponytail.json").write_text(
        json.dumps({"loop": len(paths), "frames": records}, indent=1)
    )
    seen = [r["frame"] for r in records if r["ponytail"]]
    no_tie = [r["frame"] for r in records if r["ponytail"] and not r["ponytail"]["tie"]]
    print(f"おさげ: {len(seen)} フレーム", seen)
    print("ヘアゴムが見えない:", no_tie)


if __name__ == "__main__":
    main()
