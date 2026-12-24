# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["numpy", "opencv-python", "scipy"]
# ///
"""段の左右の絵 (rows/<段>/cells) の鼻・口・舌を、見本の絵の物に置き換える。

上を向かせた絵で、鼻の形だけが何度描き直しても変わってしまうときに使う。描いた絵から
口の線につながった部品を消し、見本の同じ部品を、口の両端の中点が合う位置へ置く。形は変えない。
鼻と口が線でつながっていて、顔の輪郭とは離れている絵だけが対象。

  AVATAR_OUT=out/dog uv run build/mouth_from_model.py p+10 --at="-45=330,430" --at="30=460,430"

--at は「角度=見本の絵での口のだいたいの位置」。書いた角度だけを置き換える。
やり直すときは `rows.py cells` で切り出し直してから実行する。
"""

import argparse

import cv2
import numpy as np
import rows as W

INK = 110  # 線とみなす明るさ
MIN_AREA = 1500  # 鼻と口の部品の最小の画素数 (瞳と眉より大きい)
REACH = 90  # 描いた絵の口を、見本の口から探す距離 (px)


def part(img: np.ndarray, at) -> tuple[np.ndarray, np.ndarray]:
    """at に一番近い線のかたまりを、中を埋めたマスクと両端の点で返す。"""
    ink = (cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) < INK).astype(np.uint8)
    n, label, stat, center = cv2.connectedComponentsWithStats(ink, 8)
    found = [
        (np.hypot(*(center[i] - at)), i)
        for i in range(1, n)
        if stat[i][4] >= MIN_AREA and np.hypot(*(center[i] - at)) < REACH
    ]
    if not found:
        raise SystemExit(f"{at} の近くに口が無い")
    m = (label == min(found)[1]).astype(np.uint8)
    edge, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    full = cv2.drawContours(np.zeros_like(m), edge, -1, 1, -1)
    ys, xs = np.nonzero(m)
    lo, hi = xs.min(), xs.max()
    return full, np.array([[lo, ys[xs <= lo + 6].mean()], [hi, ys[xs >= hi - 6].mean()]])


def replace(drawn: np.ndarray, src: np.ndarray, at) -> tuple[np.ndarray, np.ndarray]:
    ms, es = part(src, np.array(at))
    md, ed = part(drawn, es.mean(0))
    move = (ed - es).mean(0)
    base = cv2.inpaint(drawn, cv2.dilate(md, np.ones((9, 9), np.uint8)), 5, cv2.INPAINT_TELEA)  # fmt: skip
    m = np.float32([[1, 0, move[0]], [0, 1, move[1]]])
    size = src.shape[1::-1]
    a = cv2.GaussianBlur(cv2.dilate(ms, np.ones((3, 3), np.uint8)).astype(np.float32), (0, 0), 0.8)  # fmt: skip
    a = cv2.warpAffine(a, m, size)[..., None]
    moved = cv2.warpAffine(src, m, size, flags=cv2.INTER_CUBIC, borderValue=(255,) * 3)
    return (base * (1 - a) + moved * a).clip(0, 255).astype(np.uint8), move


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("row")
    ap.add_argument("--at", action="append", required=True, metavar="YAW=X,Y")
    a = ap.parse_args()
    cells = W.R / a.row / "cells"
    for s in a.at:
        yaw, at = s.split("=")
        yaw, at = int(yaw), [float(v) for v in at.split(",")]
        p = cells / f"y{yaw:+03d}.png"
        out, move = replace(W.read(p), W.whiten(W.read(W.model(a.row, yaw))), at)
        cv2.imwrite(str(p), out)
        print(f"{a.row} y{yaw:+03d}: 口を {move.round(1).tolist()} px 動かして置いた")
    W.review(
        [(f"{a.row} y{y:+03d}", W.whiten(W.read(W.model(a.row, y))), W.read(cells / f"y{y:+03d}.png")) for y in W.DRAWN],
        W.R / a.row / "review-cells.jpg",
        4,
    )  # fmt: skip


if __name__ == "__main__":
    main()
