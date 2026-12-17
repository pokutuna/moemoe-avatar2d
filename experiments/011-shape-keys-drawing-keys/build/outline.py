# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["numpy", "opencv-python"]
# ///
"""奥の瞳が顔の輪郭線に触れているキーで、瞳を消した跡を直す。007 の layers.py と bundle.py の間に挟む。

瞳と輪郭がつながっていると、layers.py は瞳の縁を「消す範囲を横切る線」とみなして元に戻し、輪郭の横に黒い跡が残る。
瞳の上と下の行で輪郭の内側の縁を測り、間を 2 次曲線でつないで、縁より内側を肌の色で塗る。
瞳と輪郭のすき間が --gap px より狭く、瞳のあった所に黒が残っているキーだけを直す。

  AVATAR_OUT=<束を作るディレクトリ> uv run experiments/011-shape-keys-drawing-keys/build/outline.py
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import cv2
import numpy as np

DARK = 120


def edge_at(dark, y, x0, d):
    """瞳の側 (x0) から外 (d) へ進んで最初に当たる線の縁の x。"""
    for x in range(x0, x0 + d * 60, d):
        if not 0 <= x < dark.shape[1]:
            return None
        if dark[y, x] and dark[y, x + 2 * d] and dark[y, x + 5 * d]:
            return x
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gap", type=float, default=3)
    a = ap.parse_args()
    out = Path(os.environ["AVATAR_OUT"])
    masks = np.load(out / "eye-masks.npz")
    frames = json.loads((out / "layers.json").read_text())["frames"]
    for fid, r in frames.items():
        path = out / "layers" / fid.replace("/", "_") / "base.jpg"
        im = cv2.imread(str(path))
        dark = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY) < DARK
        for s, d in ((0, -1), (1, 1)):  # 画面の左の瞳は左の輪郭、右の瞳は右の輪郭
            m = masks[fid][s]
            if not m.any():
                continue
            ys, xs = np.nonzero(m)
            y0, y1 = ys.min(), ys.max()
            mid = int(round(xs.mean()))
            rows = [y for y in (*range(y0 - 24, y0 - 7), *range(y1 + 8, y1 + 25))]
            pts = [(y, e) for y in rows if (e := edge_at(dark, y, mid, d)) is not None]
            if len(pts) < 24:
                continue
            py, px = np.array(pts, float).T
            c = np.polyfit(py, px, 2)
            if np.abs(np.polyval(c, py) - px).max() > 3:  # 髪など、輪郭でない線に当たっている
                continue
            side = {y: xs[ys == y].min() if d < 0 else xs[ys == y].max() for y in range(y0, y1 + 1) if (ys == y).any()}
            gap = min(d * (np.polyval(c, y) - x) for y, x in side.items())
            if gap > a.gap:
                continue
            Y, X = np.mgrid[0 : im.shape[0], 0 : im.shape[1]].astype(np.float32)
            inside = np.clip(0.5 - d * (X - np.polyval(c, Y)), 0, 1)  # 縁より内側 (瞳の側) で 1
            left = dark & cv2.dilate(m.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)
            if (left & (d * (X - np.polyval(c, Y)) < -2)).sum() < 60:  # 黒い跡が残っていない
                continue
            zone = np.zeros(m.shape, np.uint8)
            zone[y0 - 6 : y1 + 7] = 1
            x_in = xs.max() if d < 0 else xs.min()
            zone[d * (X - x_in) < -8] = 0
            zone[d * (X - np.polyval(c, Y)) > 5] = 0
            ring = (zone == 0) & (cv2.dilate(zone, np.ones((25, 25), np.uint8)) > 0) & (inside == 1) & ~cv2.dilate(
                dark.astype(np.uint8), np.ones((9, 9), np.uint8)).astype(bool)
            skin, line = np.median(im[ring], 0), np.median(im[rows][dark[rows]], 0)
            want = skin * inside[..., None] + line * (1 - inside[..., None])
            # 横は瞳のあった側へなじませる
            w = cv2.GaussianBlur(zone.astype(np.float32), (0, 0), 1.2)[..., None]
            im = np.clip(im * (1 - w) + want * w, 0, 255).astype(np.uint8)
            print(f"{fid} pose={r['pose']} {'左' if d < 0 else '右'}の瞳と輪郭のすき間 {gap:.1f}px")
            cv2.imwrite(str(path), im, [cv2.IMWRITE_JPEG_QUALITY, 92])


if __name__ == "__main__":
    main()
