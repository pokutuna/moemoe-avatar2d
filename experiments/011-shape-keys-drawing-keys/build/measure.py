# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["numpy", "opencv-python"]
# ///
"""キーを抜き、残した両隣のキーから抜いた角度を描き直して、実物のキーの絵と比べる。

全部の (段, 残すキー a < b, その間の抜いたキー j) について、誤差を 2 つに分けて測る。
- 形: a と b の頂点の位置を yaw で線形に混ぜた形と、j の形の差 (j の線の上での px)
- 絵: j の形はそのまま使い、a と b の絵だけを寄せて混ぜた絵と、j の絵の差
      (片方にしか無い線の画素の数。FAR px より離れた線を数える)。眼鏡の層の周りとそれ以外に分ける

  uv run experiments/011-shape-keys-drawing-keys/build/measure.py
出力: out/measure.json
"""

from __future__ import annotations

import argparse
import json
import time
from concurrent.futures import ProcessPoolExecutor

import cv2
import numpy as np

from common import EXP, FAR, SRC, Bundle, Target, dist, lines, mix, over
from pathlib import Path


def far_counts(pred, truth, near):
    """足りない線 (truth だけ) と余分な線 (pred だけ) の画素数を [眼鏡の周り, それ以外] で。"""
    lp, lt = lines(pred), lines(truth)
    miss, extra = lt & (dist(lp) > FAR), lp & (dist(lt) > FAR)
    return [[int((m & near).sum()), int((m & ~near).sum())] for m in (miss, extra)]


def one(args):
    path, row, j, base_only = args
    cv2.setNumThreads(1)
    B = Bundle(Path(path))
    near = cv2.dilate((B.glasses(j)[..., 3] > 128).astype(np.uint8), np.ones((13, 13), np.uint8)) > 0
    if base_only:
        B.glasses = lambda k: np.zeros((B.S, B.S, 4), np.float32)
    yaw = lambda k: B.keys[k]["pose"][0]
    i = row.index(j)
    tj = Target(B.X[j], B.T, B.S)
    truth = over(B.base(j), B.glasses(j))
    lt = lines(truth)
    left, right = row[:i], row[i + 1 :]
    pull = {k: (tj.pull(B.base(k), B.X[k], (255, 255, 255)),
                tj.pull(B.glasses(k), B.X[k], (0, 0, 0, 0)), tj.field(B.occ[k])) for k in left + right}
    # 1 つのキーだけから寄せた絵 (端の外、差し替えの見積もり)
    single = {k: far_counts(over(p[0], p[1]), truth, near) for k, p in pull.items()}
    out = []
    ink_total = [int((lt & near).sum()), int((lt & ~near).sum())]
    for a in left:
        for b in right:
            t = (yaw(j) - yaw(a)) / (yaw(b) - yaw(a))
            d = np.linalg.norm((1 - t) * B.X[a] + t * B.X[b] - B.X[j], axis=1)
            dl = tj.field(d)[lt & ~tj.hole]
            w, occ = [1 - t, t], (1 - t) * pull[a][2] + t * pull[b][2]
            pred = over(mix([pull[a][0], pull[b][0]], w, occ), mix([pull[a][1], pull[b][1]], w, occ))
            out.append(dict(a=a, b=b, t=round(t, 4), shape_mean=float(dl.mean()),
                            shape_p95=float(np.percentile(dl, 95)), far=far_counts(pred, truth, near)))
    return dict(j=j, ink=ink_total, single=single, pairs=out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bundle", default=str(SRC))
    ap.add_argument("--out", default=str(EXP / "out/measure.json"))
    ap.add_argument("--base-only", action="store_true", help="眼鏡を値で描くとして、土台の絵だけを測る")
    a = ap.parse_args()
    t0 = time.time()
    B = Bundle(Path(a.bundle))
    rows = B.rows()
    jobs = [(a.bundle, row, j, a.base_only) for row in rows.values() for j in row]
    res = {}
    with ProcessPoolExecutor(6) as ex:
        for r in ex.map(one, jobs):
            res[r["j"]] = r
            print(f"{len(res)}/{len(jobs)} {time.time() - t0:.0f}s", flush=True)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(dict(
        bundle=a.bundle, rows={str(p): r for p, r in rows.items()},
        pose=[k["pose"] for k in B.keys], label=[k["label"] for k in B.keys], keys=res)))
    print("->", out)


if __name__ == "__main__":
    main()
