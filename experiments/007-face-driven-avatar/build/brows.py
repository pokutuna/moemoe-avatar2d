# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["numpy", "opencv-python", "scikit-image"]
# ///
"""束 (bundle.py の出力) の各キーから眉を測り、土台から消す。表情で眉を動かすため。

眉は短い黒い弧。目の上の窓の中で、ほかの線とつながっていない暗いかたまりを眉とする。
このキャラの画面右の眉は前髪の上に描いてある (髪の下に隠れない)。眉は絵ではなく値で持ち、
ビューアが太い線で描き直す (口と同じ)。

manifest.json の各キーに `brows: [{a, b, mid, thick} | null, ...]` (目と同じ並び。画面左が 0) と
`base_brow` (元の土台) を足し、`base` を眉を消した土台 (kNN/base-nobrow.jpg) に替える。
a, b は眉の芯の両端 (a が顔の内側 = 眉頭)、mid は芯の中ほどの点、thick は線の太さ。
bundle.py で束を作り直したら、これもやり直す。

例:
  uv run experiments/007-face-driven-avatar/build/brows.py
  uv run experiments/007-face-driven-avatar/build/brows.py --sheet   # 確認用の一覧 out/sheet-brows.jpg
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import cv2
import numpy as np
from skimage.morphology import skeletonize

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import OUT, dark_mask, load_json, read, save_json  # noqa: E402

# 目のうち、眉が見つかった割合がこれより低ければ、眉が見えない絵とみなす。
# 眉が描いてある絵 (yokko) では 98% の目で見つかり、前髪に隠れる絵 (クジラ) では 19%
MIN_RATE = 0.5


def find_brow(img: np.ndarray, eye: dict) -> np.ndarray | None:
    """目の上の窓で、窓の外へ出ない暗いかたまりのうち一番大きいもの。

    眉の端が前髪の線に触れていると 1 つのかたまりになるので、見つからなければ暗い所を少しずつ削って
    (細い接点を切って) 探し直し、見つかったかたまりを削った分だけ元の暗い所の中で太らせて戻す。
    """
    dark = dark_mask(img)
    for it in range(5):
        m = (
            dark
            if it == 0
            else cv2.erode(dark, np.ones((3, 3), np.uint8), iterations=it)
        )
        found = _find_in(m, eye, slack=2 * it)
        if found is not None:
            if it:
                grown = cv2.dilate(
                    found.astype(np.uint8), np.ones((3, 3), np.uint8), iterations=it + 1
                )
                found = (grown > 0) & (dark > 0)
            return found
    return _find_branch(dark, eye)


def _window(eye: dict) -> tuple[int, int, int, int]:
    x, y, w, h = eye["rect"]
    return int(x - 0.6 * w), int(x + w + 0.6 * w), int(y - 1.1 * h), int(y + 0.05 * h)


def _find_branch(dark: np.ndarray, eye: dict) -> np.ndarray | None:
    """眉の端が前髪の線に太く重なり (Y の字)、削っても離れないとき。

    暗い所を細線化し、窓の中にある端点から分かれ目 (枝が 3 本以上の点) までたどった枝を眉の芯とする。
    眉の画素は、その芯の方が他の芯 (前髪の線) より近い暗い画素。窓の外へ抜ける長い線は端点を持たないので選ばれない
    """
    x, y, w, h = eye["rect"]
    wx0, wx1, wy0, wy1 = _window(eye)
    H, W = dark.shape
    pad = int(0.5 * w)
    cx0, cx1, cy0, cy1 = (
        max(wx0 - pad, 0),
        min(wx1 + pad, W),
        max(wy0 - pad, 0),
        min(wy1 + pad, H),
    )
    crop = dark[cy0:cy1, cx0:cx1] > 0
    sk = skeletonize(crop)
    nb = (
        cv2.filter2D(
            sk.astype(np.uint8),
            -1,
            np.ones((3, 3), np.float32),
            borderType=cv2.BORDER_CONSTANT,
        )
        - 1
    )
    nb = np.where(sk, nb, 0)
    best, best_len = None, 0
    for ey, ex in zip(*np.nonzero(sk & (nb == 1))):
        gx, gy = ex + cx0, ey + cy0
        if not (wx0 <= gx <= wx1 and wy0 <= gy <= wy1):
            continue
        path, seen, cur = [(ey, ex)], {(ey, ex)}, (ey, ex)
        while len(path) < 4 * w:
            nxt = [
                (cur[0] + dy, cur[1] + dx)
                for dy in (-1, 0, 1)
                for dx in (-1, 0, 1)
                if (dy or dx)
                and 0 <= cur[0] + dy < sk.shape[0]
                and 0 <= cur[1] + dx < sk.shape[1]
                and sk[cur[0] + dy, cur[1] + dx]
                and (cur[0] + dy, cur[1] + dx) not in seen
            ]
            if len(nxt) != 1 or nb[nxt[0]] >= 3:
                break
            cur = nxt[0]
            seen.add(cur)
            path.append(cur)
        ys, xs = np.array(path).T
        bw, bh = np.ptp(xs) + 1, np.ptp(ys) + 1
        # 眉らしい枝: 窓に収まり、横に長く、目の幅の 4 割以上
        if (
            xs.min() + cx0 < wx0 - 6
            or xs.max() + cx0 > wx1 + 6
            or ys.max() + cy0 > wy1 + 4
        ):
            continue
        if bw < 0.4 * w or bw < 1.2 * bh:
            continue
        if len(path) > best_len:
            best, best_len = path, len(path)
    if best is None:
        return None
    branch = np.zeros_like(sk)
    branch[tuple(np.array(best).T)] = True
    other = sk & ~branch
    d_b = cv2.distanceTransform((~branch).astype(np.uint8), cv2.DIST_L2, 5)
    d_o = cv2.distanceTransform((~other).astype(np.uint8), cv2.DIST_L2, 5)
    half = float(
        cv2.distanceTransform(crop.astype(np.uint8), cv2.DIST_L2, 5)[branch].max()
    )
    # 前髪の線の芯から線の半分の太さ + 1 px 以内は線のものとして残す (分かれ目で線が欠けないように)
    m = crop & (d_b < d_o) & (d_b <= 2 * half + 1) & (d_o > half + 1)
    out = np.zeros(dark.shape, bool)
    out[cy0:cy1, cx0:cx1] = m
    return out


def _find_in(dark: np.ndarray, eye: dict, slack: int) -> np.ndarray | None:
    x, y, w, h = eye["rect"]
    wx0, wx1 = int(x - 0.6 * w), int(x + w + 0.6 * w)
    wy0, wy1 = int(y - 1.1 * h), int(y + 0.05 * h)
    n, lab, st, _ = cv2.connectedComponentsWithStats(dark, connectivity=8)
    best, best_a = None, 0
    for i in range(1, n):
        bx, by, bw, bh, a = st[i]
        if a < 80 / (1 + slack / 4):
            continue
        # 窓の中に収まる (少しのはみ出しは許す)。前髪の線は窓の上へ抜けるので外れる
        if bx < wx0 - 6 or bx + bw > wx1 + 6 or by < wy0 or by + bh > wy1 + 4:
            continue
        if bw + slack < 0.45 * w or bh > 0.9 * h or bw + slack < 1.2 * (bh + slack):
            continue
        if a > best_a:
            best, best_a = i, a
    return None if best is None else lab == best


def measure(mask: np.ndarray, inner_dir: float) -> dict:
    """眉の芯 (細線化) の両端と中ほどの点、線の太さ。inner_dir は眉頭の向き (+1 で画面右)"""
    sk = skeletonize(mask)
    ys, xs = np.nonzero(sk)
    pts = np.stack([xs, ys], 1).astype(np.float64)
    c = pts.mean(0)
    _, _, vt = np.linalg.svd(pts - c, full_matrices=False)
    d = vt[0] if vt[0][0] >= 0 else -vt[0]
    t = (pts - c) @ d
    lo, hi = pts[t.argmin()], pts[t.argmax()]
    mid_t = (t.min() + t.max()) / 2
    mid = pts[np.abs(t - mid_t) < 2].mean(0)
    a, b = (hi, lo) if inner_dir > 0 else (lo, hi)
    return {
        "a": [round(float(v), 1) for v in a],
        "b": [round(float(v), 1) for v in b],
        "mid": [round(float(v), 1) for v in mid],
        "thick": round(float(mask.sum() / max(1, sk.sum())), 1),
    }


def erase_brow(img: np.ndarray, brow: np.ndarray) -> np.ndarray:
    """眉を周りの色 (肌か髪) で埋める。眉に接する線 (前髪の線) は残す。

    接する線の暗い画素も一緒に埋めてから戻す。線を残したまま inpaint すると、線の黒が埋めた所へにじむ。
    """
    dark = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) < 150
    # 眉の縁のにじみまで含めて埋める。ただし眉から 2 px より離れた暗い画素 (眉が重なる前髪の線) は含めない
    rim = cv2.dilate(brow.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)
    b = cv2.dilate(brow.astype(np.uint8), np.ones((7, 7), np.uint8)).astype(bool) & ~(dark & ~rim)
    near = cv2.dilate(b.astype(np.uint8), np.ones((31, 31), np.uint8)).astype(bool)
    lines = dark & near & ~b
    mask = (
        b | cv2.dilate(lines.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)
    ).astype(np.uint8)
    out = cv2.inpaint(img, mask * 255, 5, cv2.INPAINT_TELEA)
    rest = (
        cv2.dilate(lines.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool) & ~b
    )
    out[rest] = img[rest]
    return out


def brow_rate(bdir: Path, man: dict) -> tuple[float, int]:
    """目が見つかったうち、その上に眉が見つかった割合と、目の数"""
    n = hit = 0
    for k in man["keys"]:
        src = k.get("face") or k["base"]
        img = read(bdir / src)
        for e in k["eyes"]:
            if e:
                n += 1
                hit += find_brow(img, e) is not None
    return hit / max(n, 1), n


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sheet", action="store_true", help="確認用の一覧を出す")
    args = ap.parse_args()
    bdir = OUT / "bundle"
    man = load_json(bdir / "manifest.json")
    for k in man["keys"]:  # やり直すときは眉を消す前の土台から
        if k.get("base_brow"):
            k["base"] = k.pop("base_brow")
    rate, slots = brow_rate(bdir, man)
    if rate < MIN_RATE:
        # 眉が前髪に隠れる絵。ときどき見つかるのは髪の線なので、眉の層は作らず土台も変えない
        for k in man["keys"]:
            k["brows"] = [None] * len(k["eyes"])
        save_json(bdir / "manifest.json", man, indent=None)
        print(
            f"眉が見つかったのは目 {slots} 個のうち {rate:.0%} (< {MIN_RATE:.0%})。"
            "眉が見えない絵として、眉の層は作らない"
        )
        return
    tiles = []
    for k in man["keys"]:
        face = k.get("face")  # 010: 土台に眉が無いので、元の絵で測るだけにする
        src = face or k.get("base_brow") or k["base"]
        img = read(bdir / src)
        kdir = (bdir / src).parent
        centers = [e["center"] if e else None for e in k["eyes"]]
        mouth_x = (
            (k["mouth"]["left"][0] + k["mouth"]["right"][0]) / 2
            if k.get("mouth")
            else img.shape[1] / 2
        )
        brows, union = [], np.zeros(img.shape[:2], bool)
        for i, e in enumerate(k["eyes"]):
            m = find_brow(img, e) if e else None
            if m is None:
                brows.append(None)
                continue
            union |= m
            other = centers[1 - i]
            inner = np.sign((other[0] if other else mouth_x) - e["center"][0]) or (
                1 if i == 0 else -1
            )
            brows.append(measure(m, inner))
        k["brows"] = brows
        if not union.any():
            continue
        if face:
            nob = read(bdir / k["base"])
        else:
            nob = img.copy()
            for i, e in enumerate(k["eyes"]):
                if brows[i]:
                    nob = erase_brow(nob, find_brow(img, e))
            cv2.imwrite(
                str(kdir / "base-nobrow.jpg"), nob, [cv2.IMWRITE_JPEG_QUALITY, 92]
            )
            k["base_brow"] = src
            k["base"] = f"{kdir.name}/base-nobrow.jpg"
        if args.sheet:
            vis = img.copy()
            vis[union] = (0, 0, 255)
            for br in brows:
                if br:
                    for key, col in (
                        ("a", (0, 200, 0)),
                        ("b", (255, 0, 0)),
                        ("mid", (0, 200, 255)),
                    ):
                        cv2.circle(vis, tuple(int(v) for v in br[key]), 5, col, -1)
            pair = np.hstack([vis[180:480, 100:668], nob[180:480, 100:668]])
            cv2.putText(
                pair,
                f"{k['id']} {k['pose']}",
                (6, 22),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6,
                (0, 0, 0),
                2,
            )
            tiles.append(cv2.resize(pair, None, fx=0.5, fy=0.5))
    save_json(bdir / "manifest.json", man, indent=None)
    found = sum(1 for k in man["keys"] for b in k["brows"] if b)
    print(f"眉 {found} 本 / キー {len(man['keys'])}")
    for k in man["keys"]:
        miss = [i for i, (e, b) in enumerate(zip(k["eyes"], k["brows"])) if e and not b]
        if miss:
            print(f"  見つからない: {k['id']} {k['pose']} 目 {miss}")
    if args.sheet and tiles:
        cols = 3
        while len(tiles) % cols:
            tiles.append(np.full_like(tiles[0], 255))
        rows = [np.hstack(tiles[i : i + cols]) for i in range(0, len(tiles), cols)]
        cv2.imwrite(
            str(OUT / "sheet-brows.jpg"),
            np.vstack(rows),
            [cv2.IMWRITE_JPEG_QUALITY, 80],
        )


if __name__ == "__main__":
    main()
