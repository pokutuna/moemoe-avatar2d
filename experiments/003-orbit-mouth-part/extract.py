# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["numpy", "opencv-python"]
# ///
"""orbit 動画の各フレームから口を見つけて消し、口の形 (両端と中央) を記録する。

口は黒い線のかたまり (連結成分) として拾う。0 フレーム目で口を選び、
そこから左右それぞれの向きに、前のフレームの口と一番重なるかたまりを順にたどる。
かたまりの大きさが急に変わったら (輪郭とつながった等)、そこから先は「口が見えない」とする。

例:
  uv run experiments/003-orbit-mouth-part/extract.py imgs/yokko-orbit.mp4
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
DARK = 90  # これより暗い画素を線とみなす


def components(frame: np.ndarray):
    g = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    n, lab, st, cen = cv2.connectedComponentsWithStats((g < DARK).astype(np.uint8), 8)
    return lab, st


def pick_initial(frame: np.ndarray, hint: tuple[int, int]) -> np.ndarray:
    """ヒントの位置に一番近い、ある程度の大きさの線のかたまりを口とする。"""
    lab, st = components(frame)
    best, best_d = None, 1e9
    for i in range(1, len(st)):
        x, y, w, h, a = st[i]
        if a < 300:
            continue
        d = np.hypot(x + w / 2 - hint[0], y + h / 2 - hint[1])
        if d < best_d:
            best, best_d = i, d
    return lab == best


def follow(frame: np.ndarray, prev: np.ndarray) -> np.ndarray | None:
    """前のフレームの口を少し太らせた範囲と一番重なるかたまりを選ぶ。"""
    lab, st = components(frame)
    near = cv2.dilate(prev.astype(np.uint8), np.ones((15, 15), np.uint8)).astype(bool)
    ids, counts = np.unique(lab[near], return_counts=True)
    keep = ids != 0
    if not keep.any():
        return None
    i = ids[keep][np.argmax(counts[keep])]
    mask = lab == i
    ratio = mask.sum() / max(prev.sum(), 1)
    if not 0.5 < ratio < 1.6:
        return None
    return mask


def shape(mask: np.ndarray) -> dict:
    """口の線の両端と中央 (一番下に垂れた所) を取る。線の太さも見積もる。"""
    ys, xs = np.nonzero(mask)
    left = np.array([xs.min(), ys[xs == xs.min()].mean()])
    right = np.array([xs.max(), ys[xs == xs.max()].mean()])
    mid_x = (left[0] + right[0]) / 2
    col = ys[np.abs(xs - mid_x) < 2]
    mid = np.array([mid_x, col.mean()])
    dist = cv2.distanceTransform(mask.astype(np.uint8), cv2.DIST_L2, 3)
    return {
        "left": left.round(1).tolist(),
        "right": right.round(1).tolist(),
        "mid": mid.round(1).tolist(),
        "thickness": round(float(dist.max() * 2), 1),
    }


def remove(frame: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """口の線を消す。周りの肌の色で埋める。"""
    m = cv2.dilate(mask.astype(np.uint8) * 255, np.ones((7, 7), np.uint8))
    return cv2.inpaint(frame, m, 9, cv2.INPAINT_TELEA)


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("video")
    ap.add_argument(
        "--hint", default="370,515", help="0 フレーム目の口のおおよその位置 x,y"
    )
    ap.add_argument("--loop", type=int, default=72)
    ap.add_argument("-o", "--out", default=str(HERE / "out"))
    args = ap.parse_args()

    cap = cv2.VideoCapture(args.video)
    frames = []
    while True:
        ok, f = cap.read()
        if not ok:
            break
        frames.append(f)
    frames = frames[: args.loop]
    n = len(frames)

    masks: list[np.ndarray | None] = [None] * n
    masks[0] = pick_initial(frames[0], tuple(map(int, args.hint.split(","))))
    for step in (1, -1):  # 0 から両方向へたどる
        prev = masks[0]
        for k in range(1, n // 2 + 1):
            i = (k * step) % n
            m = follow(frames[i], prev)
            if m is None:
                break
            masks[i] = m
            prev = m

    out = Path(args.out)
    (out / "base").mkdir(parents=True, exist_ok=True)
    (out / "orig").mkdir(parents=True, exist_ok=True)
    records = []
    for i, (f, m) in enumerate(zip(frames, masks)):
        cv2.imwrite(str(out / "orig" / f"{i:04d}.png"), f)
        base = remove(f, m) if m is not None else f
        cv2.imwrite(str(out / "base" / f"{i:04d}.png"), base)
        records.append({"frame": i, "mouth": shape(m) if m is not None else None})
    (out / "mouth.json").write_text(
        json.dumps({"loop": n, "frames": records}, indent=1)
    )
    seen = [r["frame"] for r in records if r["mouth"]]
    print(f"口が見つかったフレーム: {len(seen)}/{n}")
    print("見つからない:", [r["frame"] for r in records if not r["mouth"]])


if __name__ == "__main__":
    main()
