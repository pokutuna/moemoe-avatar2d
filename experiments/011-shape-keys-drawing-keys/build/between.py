# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["numpy", "opencv-python", "scipy"]
# ///
"""キーとキーの間で、眼鏡の描き方を 3 通り比べる (007 のビューアと同じ混ぜ方を numpy で)。

左: 元の眼鏡の層をメッシュで寄せて混ぜる / 中: 描き直した眼鏡の層を同じように混ぜる
右: 枠とブリッジを、間の値から直接描く (つるだけ中と同じ)

先に glasses.py と、bake.py --out out/glasses --glasses を通しておく。
  uv run experiments/011-shape-keys-drawing-keys/build/between.py --out out/between.jpg
"""

from __future__ import annotations

import argparse
import json

import cv2
import numpy as np
from common import EXP, Bundle, Target, mix, over
from glasses import draw


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--angles", default="53.5:0,46:0,-41.5:0,35.3:10,32.3:20,40.7:-10")
    ap.add_argument("--out", default=str(EXP / "out/between.jpg"))
    a = ap.parse_args()
    A, G = Bundle(), Bundle(EXP / "out/glasses/bundle")
    R = json.loads((EXP / "out/glasses.json").read_text())["rows"]
    S, out = G.S, []
    for s in a.angles.split(","):
        y, p = s.split(":")
        y, r = float(y), R[p]
        j = int(np.clip(np.searchsorted(r["yaw"], y), 1, len(r["yaw"]) - 1))
        ka, kb = r["keys"][j - 1], r["keys"][j]
        t = (y - r["yaw"][j - 1]) / (r["yaw"][j] - r["yaw"][j - 1])
        T = Target((1 - t) * G.X[ka] + t * G.X[kb], G.T, S)
        occ = (1 - t) * T.field(G.occ[ka]) + t * T.field(G.occ[kb])
        blend = lambda get, border: mix([T.pull(get(k), G.X[k], border) for k in (ka, kb)], [1 - t, t], occ)
        base = blend(G.base, (255,) * 3)
        old, new = blend(A.glasses, (0,) * 4), blend(G.glasses, (0,) * 4)
        v = [(1 - t) * np.array(rim[j - 1]) + t * np.array(rim[j]) for rim in r["rims"]]
        dy = (1 - t) * r["bridge"][j - 1] + t * r["bridge"][j]
        # つるを描かせないため、元の層は空で渡す
        rims = draw(np.zeros((S, S), np.uint8), v[0], v[1], dy, 0, S, 0).astype(np.float32)
        xs = np.arange(S)[None, :, None]
        temple = new * ((xs < v[0][0] - v[0][2] + 2) | (xs > v[1][0] + v[1][2] - 2))
        cy = int(v[0][1])
        q = np.hstack([np.clip(im[cy - 90 : cy + 90, 80:720], 0, 255).astype(np.uint8)
                       for im in (over(base, old), over(base, new), over(over(base, temple), rims))]).copy()
        cv2.putText(q, f"yaw {y:g} pitch {p}", (5, 24), 0, 0.8, (0, 0, 255), 2)
        out.append(q)
    cv2.imwrite(a.out, cv2.resize(np.vstack(out), None, fx=0.75, fy=0.75, interpolation=cv2.INTER_AREA))


if __name__ == "__main__":
    main()
