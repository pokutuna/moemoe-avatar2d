# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["numpy", "opencv-python"]
# ///
"""陰影を付けて回した動画のフレームを、元の線画の見た目 (白地・黒い線・舌の色) に戻す。

回転動画を立体に回すには陰影の付いた絵が要る (shade_ref.py)。その陰影と塗りは最後の絵には要らないので、
部品に分ける前に線だけを取り出す。元の線画で頭の上が開いているなら、塗るときに足した頭の上の線も消す
(--open-top)。耳の色と頭の色の違いを使うので、耳に別の色を塗った絵で回しておくこと。

  uv run build/flatten.py --src out/dog --dst out/dog-flat --open-top
"""

import argparse
import json
import shutil
from pathlib import Path

import cv2
import numpy as np

EXP = Path(__file__).resolve().parent.parent
REPO = EXP.parent.parent
TONGUE = (150, 165, 240)  # BGR
TOP = 0.14  # 頭の上の線を消す高さ (頭と体の高さに対する割合)
K = lambda n: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (n, n))


def coverage(img: np.ndarray) -> np.ndarray:
    """周りの塗りの明るさに対して、どれだけ線の黒か (0〜1)。陰影の段は 0 になる。"""
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).astype(np.float32)
    fill = cv2.GaussianBlur(cv2.dilate(g, K(25)), (0, 0), 4)
    return np.clip((1 - g / np.maximum(fill, 1) - 0.42) / 0.36, 0, 1)


def tongue(img: np.ndarray) -> np.ndarray:
    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB).astype(np.float32)
    m = ((lab[..., 1] > 143) & (lab[..., 0] > 90)).astype(np.uint8)
    n, label, stat, _ = cv2.connectedComponentsWithStats(m)
    if n < 2 or stat[1:, 4].max() < 40:
        return np.zeros(m.shape, np.float32)
    m = (label == 1 + stat[1:, 4].argmax()).astype(np.uint8)
    return cv2.dilate(m, K(7)).astype(np.float32)  # 線の下まで広げる


def open_top(img: np.ndarray, cov: np.ndarray) -> np.ndarray:
    """頭の上の線 (外の白と頭の塗りに挟まれた線) を消し、横切る毛はつなぎ直す。"""
    ink = (cov > 0.3).astype(np.uint8)
    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB).astype(np.float32)
    # 輪郭には切れ目があるので、線だけでは囲えない。背景の白 (毛は少し黄色い) も条件にする
    white = ((img.min(2) >= 250) & (ink == 0)).astype(np.uint8)
    n, label, stat, _ = cv2.connectedComponentsWithStats(white, connectivity=4)
    outside = (label == label[2, 2]).astype(np.uint8)
    ear = ((lab[..., 2] > 137) & (ink == 0) & (outside == 0)).astype(np.uint8)
    ear = cv2.morphologyEx(ear, cv2.MORPH_OPEN, K(9))
    head = ((ink == 0) & (outside == 0) & (ear == 0)).astype(np.uint8)
    head = cv2.morphologyEx(head, cv2.MORPH_OPEN, K(9))
    # 外の白と頭の両方に線の太さより近い所が、頭の輪郭。上から見えるものだけ
    d_out = cv2.distanceTransform(1 - outside, cv2.DIST_L2, 5)
    d_head = cv2.distanceTransform(1 - head, cv2.DIST_L2, 5)
    d_ear = cv2.distanceTransform(1 - ear, cv2.DIST_L2, 5)
    near = (d_out < 13) & (d_head < 13) & (d_ear > 5) & (ink > 0)
    ys = np.nonzero(head.any(1))[0]
    if not len(ys):
        return cov
    near[int(ys[0] + TOP * (ys[-1] - ys[0])) :] = False
    band = cv2.dilate(near.astype(np.uint8), K(3)) & ink
    out = cov.copy()
    out[cv2.dilate(band, K(5)) > 0] = 0
    # 切り口の細いささくれを落として丸くする
    zone = cv2.dilate(band, K(31)) > 0
    out[zone] = cv2.morphologyEx(out, cv2.MORPH_OPEN, K(8))[zone]
    # 横切っていた毛: 線の上に残った側と、頭の中に残った先をつなぐ
    rest = (out > 0.3).astype(np.uint8)
    n, label, stat, _ = cv2.connectedComponentsWithStats(rest)
    touch = cv2.dilate(band, K(11)) > 0
    above, below = [], []
    for c in range(1, n):
        m = label == c
        t = m & touch
        if stat[c, 4] < 12:
            out[cv2.dilate(m.astype(np.uint8), K(5)) > 0] = 0  # 切りくず
            continue
        if not t.any() or stat[c, 4] > 3000:
            continue
        up = d_out[m].mean() < d_head[m].mean()
        (above if up else below).append(np.argwhere(t).mean(0))
    for p in above:
        q = min(below, key=lambda b: np.hypot(*(b - p)), default=None)
        canvas = np.zeros(cov.shape, np.uint8)
        if q is None or np.hypot(*(q - p)) > 34:
            q = p
        a, b = (tuple(round(float(v) * 8) for v in x[::-1]) for x in (p, q))
        cv2.line(canvas, a, b, 255, 11, cv2.LINE_AA, 3)
        out = np.maximum(out, canvas / 255.0)
    return out


def flatten(img: np.ndarray, top: bool) -> np.ndarray:
    cov = coverage(img)
    if top:
        cov = open_top(img, cov)
    t = tongue(img)[..., None]
    base = 255.0 * (1 - t) + np.array(TONGUE, np.float32) * t
    return np.clip(base * (1 - cov[..., None]), 0, 255).astype(np.uint8)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--src", required=True)
    ap.add_argument("--dst", required=True)
    ap.add_argument("--open-top", action="store_true")
    a = ap.parse_args()
    src, dst = EXP / a.src, EXP / a.dst
    data = json.loads((src / "sources.json").read_text())
    done = {}
    for clip in data["clips"]:
        for f in clip["frames"]:
            for k in ("orig", "ng"):
                if not f.get(k):
                    continue
                p = REPO / f[k]
                q = dst / p.relative_to(src)
                if p not in done:
                    q.parent.mkdir(parents=True, exist_ok=True)
                    cv2.imwrite(str(q), flatten(cv2.imread(str(p)), a.open_top))
                    done[p] = q
                f[k] = str(q.relative_to(REPO))
                if k == "orig":  # 部品を探すのは、体の色と背景が違う元の絵の方が確か
                    f["find"] = str(p.relative_to(REPO))
    data["hints"]["lineart"] = True  # layers.py は消した所を白で埋める
    (dst / "sources.json").write_text(json.dumps(data, ensure_ascii=False, indent=1))
    # 瞳のマスクは同じ位置なのでそのまま使う
    if (src / "eye-masks.npz").exists():
        shutil.copy(src / "eye-masks.npz", dst)
    print(f"{len(done)} frames -> {dst}")


if __name__ == "__main__":
    main()
