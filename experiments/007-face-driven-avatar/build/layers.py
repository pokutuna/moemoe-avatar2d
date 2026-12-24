# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["numpy", "opencv-python", "scikit-image"]
# ///
"""各キーのフレームを、土台・瞳・眼鏡の層と、口の基準点に分ける。

入力は sources.json の各フレームの 2 枚: 元の絵 (orig) と、動画編集で眼鏡を消した絵 (ng)。

1. ng を orig に平行移動で合わせる
2. 眼鏡: orig と ng の色が違い、orig で暗い所。瞳と重なっていた枠は差に出ないので、
   切れた枠の端どうしを曲線で結んで補う (眼鏡だけのマスクの上で端を探すので、004 のように髪の線と取り違えない)
3. 瞳: ng で「線より太い黒」(004 と同じ)。眼鏡が無いので枠を巻き込まない
4. 口: ng で暗い線のかたまり (003 と同じ)
5. 土台: 元の絵の眼鏡の所 (眼鏡の層の下) を ng で埋め、瞳と口を inpaint で消したもの。
   ng を全面に使わないのは、動画編集が眼鏡の外にまつげを描き足すなど、関係のない所も変えるから

眼鏡は瞳より手前の層になる。まばたきで瞳を消しても枠は眼鏡の層に残る。

例:
  uv run experiments/007-face-driven-avatar/build/layers.py
"""

from __future__ import annotations

import argparse
from collections import deque

import cv2
import numpy as np
from skimage.morphology import skeletonize

from common import (
    DARK,
    OUT,
    crop_rgba,
    dark_mask,
    disk,
    gray,
    load_json,
    read,
    save_json,
    align_to,
)

CORE = 9  # 線の半径 (約 7.5) より大きい
OPEN = 19  # 線の太さより大きい円
MAX_JUMP = 40
FLAT_L, FLAT_CHROMA, FLAT_MIN = 200, 16, 0.3  # flatten_iris で塗る色を取る画素と、その最小の割合
MOUTH_MIN = 60  # 緩めた条件 (line_components の loose) で口とみなす線のかたまりの最小の面積 (px)
MOUTH_NEAR = 80  # 口のヒントから、かたまりの外接矩形の中心までの最大の距離 (px)
MOUTH_DARK = 150  # 口の線とみなす暗さ (グレー。肌は 200 より明るい)
MOUTH_GAP = (25, 5)  # 口の線の切れ目をつなぐ長方形 (幅, 高さ px)
MOUTH_INSIDE = 3000  # 口の線で囲まれた中 (舌など) とみなす穴の最大の面積 (px)
OUTLINE = 17  # 輪郭の線とみなす、背景からの幅 (px)。線の太さ (約 12) とにじみ
MOUTH_CURVE = 0.15  # 鼻とつながる口の、閉じたときの反り (口の幅の半分に対する、中央が両端より下がる割合)
NOSE_MIN = 250  # 口とつながった鼻とみなす太いかたまりの最小の面積 (px)
GLASS_DE = 18  # 眼鏡とみなす色差 (Lab)
LENS_MAX_AREA = 30000  # レンズの内側の上限 (768px 四方で 1 つ約 8000)。超えたら背景までつながっている
FILL_BY_SIDE = True  # 消した所を、外の塗りの色の群れごとに埋める
SIDE_EDGE = 5  # 線 (DARK より暗い) のまわりのこの幅をにじみとして、群れの元から除く (明るさで分けると髪の塗りまで線になる)
SIDE_RING = 28  # 群れの色を取る、消す範囲のまわりの幅 (px)
SIDE_SIGMA = 8  # 群れを決める多数決のぼかし (px)
SIDE_DE = 25  # これより近い塗りの色は同じ群れ (OpenCV の 8bit Lab。肌と頬の赤みは 1 つ、髪と肌は別)
DEBRIS_DE = 14  # 消した所の画素が、周りの色のどれからもこれより離れていたら汚れ (OpenCV の 8bit Lab)
DEBRIS_MIN = 12  # これより小さい汚れのかたまりは数えない


# ---- 瞳 (004 と同じ考え方) ----


def cores(img: np.ndarray) -> list[dict]:
    d = cv2.distanceTransform(dark_mask(img), cv2.DIST_L2, 5)
    core = cv2.morphologyEx(
        (d > CORE).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8)
    )
    n, lab, st, cen = cv2.connectedComponentsWithStats(core, 8)
    return [{"center": cen[i], "mask": lab == i} for i in range(1, n) if st[i][4] >= 60]


def pupil_mask(img: np.ndarray, core: dict) -> np.ndarray:
    """core を含む暗いかたまりを、ハイライトの穴を埋めて凸包にする。

    眼鏡を消した絵では瞳は他の線から離れているので、かたまりがそのまま瞳になる。
    髪や輪郭の線とつながって大きすぎるときだけ、004 と同じく太い所だけ残す (OPEN)。
    """
    dm = fill_holes(dark_mask(img), 600)  # 瞳のハイライト
    n, lab, st, _ = cv2.connectedComponentsWithStats(dm, 8)
    ids = np.unique(lab[core["mask"]])
    ids = ids[ids != 0]
    cys, cxs = np.nonzero(core["mask"])
    core_size = max(np.ptp(cxs), np.ptp(cys)) + 2 * CORE
    m = None
    if len(ids) == 1:
        x, y, w, h, _ = st[ids[0]]
        if max(w, h) < 2.2 * core_size:
            m = lab == ids[0]
    if m is None:
        blobs = cv2.morphologyEx(dm, cv2.MORPH_OPEN, disk(OPEN))
        n, lab = cv2.connectedComponents(blobs, connectivity=8)
        hit = set(np.unique(lab[core["mask"]])) - {0}
        m = np.isin(lab, list(hit)) if hit else core["mask"]
    ys, xs = np.nonzero(m)
    hull = cv2.convexHull(np.stack([xs, ys], 1).astype(np.int32))
    filled = np.zeros(m.shape, np.uint8)
    cv2.fillConvexPoly(filled, hull, 1)
    return filled.astype(bool)


def fill_holes(m: np.ndarray, max_area: int) -> np.ndarray:
    """m の中の小さな穴 (max_area 未満) を埋める。"""
    inv = (1 - m).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(inv, 4)
    small = np.zeros(n, bool)
    small[1:] = st[1:, 4] < max_area
    out = m.copy()
    out[small[lab]] = 1
    return out


def thick_blobs(img: np.ndarray, near: np.ndarray) -> np.ndarray:
    """near と重なる「線より太い黒」。眼鏡つきの絵で瞳を取るのに使う (枠は細いので消える)。"""
    blobs = cv2.morphologyEx(
        fill_holes(dark_mask(img), 200), cv2.MORPH_OPEN, disk(OPEN)
    )  # 狭いレンズの内側を埋めない
    n, lab = cv2.connectedComponents(blobs, connectivity=8)
    ids = np.unique(lab[near & (blobs > 0)])
    return np.isin(lab, ids[ids != 0])


def describe_pupil(mask: np.ndarray) -> dict:
    ys, xs = np.nonzero(mask)
    return {
        "center": [round(float(xs.mean()), 1), round(float(ys.mean()), 1)],
        "rect": [
            int(xs.min()),
            int(ys.min()),
            int(xs.max() - xs.min() + 1),
            int(ys.max() - ys.min() + 1),
        ],
        "w": int(xs.max() - xs.min() + 1),
        "h": int(ys.max() - ys.min() + 1),
    }


# ---- 口 (003 と同じ考え方) ----


def line_components(img: np.ndarray, loose: bool = False):
    """口を探す元の、線のかたまり。

    loose: 細い線で描いた口は中ほどが薄く (赤みのグラデーション)、線の暗さ (DARK) ではいくつかに切れる。
    口のまわりは肌なので、しきい値を MOUTH_DARK まで緩め、横長の長方形 (MOUTH_GAP) で閉じてからかたまりに分ける。
    太い線の口では、緩めると近くの線とつながるので、緩めない方で見つからないときだけ使う
    """
    if not loose:
        n, lab, st, _ = cv2.connectedComponentsWithStats(dark_mask(img), 8)
        return lab, st
    dm = cv2.morphologyEx(
        dark_mask(img, MOUTH_DARK), cv2.MORPH_CLOSE, np.ones(MOUTH_GAP[::-1], np.uint8)
    )
    n, lab, st, _ = cv2.connectedComponentsWithStats(dm, 8)
    return lab, st


def mouth_initial(img: np.ndarray, hint) -> np.ndarray | None:
    for loose, min_area in ((False, 300), (True, MOUTH_MIN)):
        lab, st = line_components(img, loose)
        best, best_d = None, 1e9
        for i in range(1, len(st)):
            x, y, w, h, a = st[i]
            # 頭の輪郭やあごの線は外す (見上げた絵では口の近くを通り、外接矩形の中心が口の近くに来る)
            if a < min_area or w > 0.45 * img.shape[1]:
                continue
            # 遠くの線 (髪) を口と取り違えないよう、ヒントの近くだけ見る
            d = np.hypot(x + w / 2 - hint[0], y + h / 2 - hint[1])
            if d < best_d and d < MOUTH_NEAR:
                best, best_d = i, d
        if best is not None:
            return lab == best
    return None


def mouth_follow(img: np.ndarray, prev: np.ndarray) -> np.ndarray | None:
    near = cv2.dilate(prev.astype(np.uint8), np.ones((15, 15), np.uint8)).astype(bool)
    for loose in (False, True):
        lab, st = line_components(img, loose)
        ids, counts = np.unique(lab[near], return_counts=True)
        keep = ids != 0
        if not keep.any():
            continue
        i = ids[keep][np.argmax(counts[keep])]
        mask = lab == i
        if 0.5 < mask.sum() / max(prev.sum(), 1) < 1.6:
            return mask
    return None


def without_outline(img: np.ndarray) -> np.ndarray:
    """輪郭の線 (白い背景に接する、線の太さぶんの帯) を白く塗った絵。横を向いて口が輪郭に触れるときに使う。"""
    n, lab, _, _ = cv2.connectedComponentsWithStats((gray(img) > 235).astype(np.uint8), 4)
    edge = np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]])
    bg = np.isin(lab, np.unique(edge[edge != 0]))
    out = img.copy()
    out[cv2.dilate(bg.astype(np.uint8), disk(2 * OUTLINE + 1)).astype(bool)] = 255
    return out


def split_nose(mask: np.ndarray) -> tuple[np.ndarray, float]:
    """口のかたまりから、つながった鼻 (線より太いかたまりのうち一番上のもの) を除き、開いた口の中を足す。

    口の線で囲まれた中 (舌や口の中の色) は線ではないので、足さないと口を消したときに残る。
    鼻を除いて切れ端 (鼻の角) が残ったら、一番大きいかたまりだけを口とし、切れ端は鼻の側に残す。
    戻り値は口のマスクと、口の線の太さ (線の芯で測った中央値。口の中を足すと最大の太さでは測れない)。
    """
    m = mask.astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(
        cv2.morphologyEx(m, cv2.MORPH_OPEN, disk(OPEN)), 8
    )
    full = fill_holes(m, MOUTH_INSIDE).astype(bool)
    line = mask.astype(bool)
    big = [i for i in range(1, n) if st[i][4] >= NOSE_MIN]
    if big:
        nose = lab == min(big, key=lambda i: st[i][1])
        rest = ~cv2.dilate(nose.astype(np.uint8), disk(5)).astype(bool)
        full, line = full & rest, line & rest
        n, lab, st, _ = cv2.connectedComponentsWithStats(full.astype(np.uint8), 8)
        if n > 1:
            keep = lab == 1 + int(np.argmax(st[1:, 4]))
            full, line = full & keep, line & keep
    dist = cv2.distanceTransform(line.astype(np.uint8), cv2.DIST_L2, 3)
    return full, float(np.median(dist[skeletonize(line)]) * 2)


def mouth_shape(mask: np.ndarray, width: float | None = None, yaw: float = 0) -> dict:
    """口の両端・中央・線の太さ。

    width (split_nose の太さ) があれば、鼻の下で山形になる口。ビューアの表情は、素の口が少し笑っている前提で
    反りに倍率を掛けるので、山形のまま中央を取ると笑顔ほど口角が下がる。中央は両端の線から MOUTH_CURVE だけ下に置く。
    """
    ys, xs = np.nonzero(mask)
    left = [float(xs.min()), float(ys[xs == xs.min()].mean())]
    right = [float(xs.max()), float(ys[xs == xs.max()].mean())]
    mid_x = (left[0] + right[0]) / 2
    mid = [mid_x, float(ys[np.abs(xs - mid_x) < 2].mean())]
    if width is not None:
        # rig.js の drawMouth と同じく、横を向いて縮んだ幅を正面の幅に戻して縦の大きさを決める
        half = (right[0] - left[0]) / 2 / max(0.55, np.cos(np.radians(yaw)))
        mid[1] = (left[1] + right[1]) / 2 + MOUTH_CURVE * half
    else:
        width = float(
            cv2.distanceTransform(mask.astype(np.uint8), cv2.DIST_L2, 3).max() * 2
        )
    r = lambda p: [round(p[0], 1), round(p[1], 1)]  # noqa: E731
    return {
        "left": r(left),
        "right": r(right),
        "mid": r(mid),
        "thickness": round(width, 1),
    }


def muzzle_shape(img: np.ndarray, mask: np.ndarray, shape: dict) -> dict | None:
    """鼻の下で山形になる口の、線の芯が通る点。mask は split_nose の口、img は舌だけに色のある線画。

    n: 左右の線が鼻の下で出会う点、ml, mr: 左右の線の中ほど、tl, tr, tb: 開いた口の左右の端と底。
    """
    a = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)[..., 1]
    near = cv2.dilate(mask.astype(np.uint8), disk(9))
    n, lab, st, _ = cv2.connectedComponentsWithStats(((a > 140) & (near > 0)).astype(np.uint8), 8)
    if n < 2:
        return None
    ys, xs = np.nonzero(lab == 1 + int(np.argmax(st[1:, 4])))
    h = shape["thickness"] / 2
    top = np.array([xs[ys <= ys.min() + 1].mean(), ys.min() - h])
    tl = [xs.min() - h * 0.7, ys[xs == xs.min()].mean()]
    tr = [xs.max() + h * 0.7, ys[xs == xs.max()].mean()]
    cx = (xs.min() + xs.max()) // 2
    tb = [cx, ys[np.abs(xs - cx) < 2].max() + h]

    def arm(end):
        x = round((end[0] + top[0]) / 2)
        col = np.nonzero(mask[:, x])[0]
        return [x, col.min() + h] if len(col) else [x, (end[1] + top[1]) / 2]

    pts = {"n": top, "ml": arm(shape["left"]), "mr": arm(shape["right"]), "tl": tl, "tr": tr, "tb": tb}
    return {k: [round(float(v), 1) for v in p] for k, p in pts.items()}


# ---- 眼鏡 ----


def glasses_mask(orig: np.ndarray, ng: np.ndarray) -> np.ndarray:
    la = cv2.cvtColor(orig, cv2.COLOR_BGR2LAB).astype(np.float32)
    lb = cv2.cvtColor(ng, cv2.COLOR_BGR2LAB).astype(np.float32)
    # OpenCV の 8bit Lab は L を 255/100 倍しているので戻す
    scale = np.array([100 / 255, 1, 1], np.float32)
    de = np.linalg.norm((la - lb) * scale, axis=2)
    m = ((de > GLASS_DE) & (gray(orig) < 130)).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    return drop_small(m, 60)


def drop_small(m: np.ndarray, area: int) -> np.ndarray:
    n, lab, st, _ = cv2.connectedComponentsWithStats(m.astype(np.uint8), 8)
    ok = np.zeros(n, bool)
    ok[1:] = st[1:, 4] >= area
    return ok[lab].astype(np.uint8)


def crossings(sk: np.ndarray) -> np.ndarray:
    """各画素のまわり 8 近傍を一周したときの 0→1 の回数。1 なら線の端 (角で折れた端も含む)。"""
    p = np.pad(sk.astype(np.int8), 1)
    h, w = sk.shape
    ring = [(0, 1), (0, 2), (1, 2), (2, 2), (2, 1), (2, 0), (1, 0), (0, 0)]
    nbs = [p[dy : dy + h, dx : dx + w] for dy, dx in ring]
    return sum(
        ((nbs[i] == 0) & (nbs[(i + 1) % 8] == 1)).astype(np.int8) for i in range(8)
    )


def skeleton_ends(mask: np.ndarray, prune: int = 12):
    """骨格と端点。太い線の骨格は端が枝分かれするので、端から prune 画素ぶん削ってから端を探す。"""
    sk = skeletonize(
        fill_holes(mask.astype(np.uint8), 300).astype(bool)
    )  # 小さな穴は骨格に輪を作る
    for _ in range(prune):
        sk = sk & (crossings(sk) != 1)
    ends = np.argwhere(sk & (crossings(sk) == 1))
    return sk, [(int(y), int(x)) for y, x in ends]


def end_tangent(sk: np.ndarray, end: tuple[int, int], length: int = 18) -> np.ndarray:
    """骨格をたどって端から length 画素ぶんの点を集め、端の外向きの向きを返す。"""
    seen = {end}
    q = deque([(end, 0)])
    pts = []
    h, w = sk.shape
    while q:
        (y, x), d = q.popleft()
        pts.append((x, y))
        if d >= length:
            continue
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                ny, nx = y + dy, x + dx
                if 0 <= ny < h and 0 <= nx < w and sk[ny, nx] and (ny, nx) not in seen:
                    seen.add((ny, nx))
                    q.append(((ny, nx), d + 1))
    p = np.array(pts, np.float32)
    v = np.array([end[1], end[0]], np.float32) - p.mean(0)
    n = np.linalg.norm(v)
    return v / n if n > 0 else v


def bridge_gaps(
    gmask: np.ndarray, pupils: list[np.ndarray], thick: float
) -> tuple[np.ndarray, list]:
    """瞳と重なって差に出なかった枠を、瞳の近くにある枠の端どうしを曲線で結んで補う。"""
    sk, ends = skeleton_ends(gmask)
    fill = np.zeros(gmask.shape, np.uint8)
    log = []
    for P in pupils:
        near = cv2.dilate(P.astype(np.uint8), disk(41)).astype(bool)
        cand = [e for e in ends if near[e]]
        if len(cand) < 2:
            continue
        w = P.any(0).sum()
        tans = [end_tangent(sk, e) for e in cand]
        pairs = []
        for i in range(len(cand)):
            for j in range(i + 1, len(cand)):
                a = np.array([cand[i][1], cand[i][0]], np.float32)
                b = np.array([cand[j][1], cand[j][0]], np.float32)
                d = np.linalg.norm(b - a)
                if d < 4 or d > 2.2 * w:
                    continue
                u = (b - a) / d
                s1, s2 = float(tans[i] @ u), float(-(tans[j] @ u))
                # 同じ線の続きなら、両端の向きが結ぶ向きにほぼ沿い、互いに向き合う (S 字を避ける)
                if s1 < 0.75 or s2 < 0.75 or float(tans[i] @ -tans[j]) < 0.6:
                    continue
                pairs.append((s1 + s2 - d / (2 * w), i, j, a, b, d))
        used = set()
        over = cv2.dilate(P.astype(np.uint8), disk(21)).astype(bool)
        for score, i, j, a, b, d in sorted(pairs, reverse=True):
            if i in used or j in used:
                continue
            m0, m1 = tans[i] * d, -tans[j] * d
            ts = np.linspace(0, 1, 40)[:, None]
            h00, h10 = 2 * ts**3 - 3 * ts**2 + 1, ts**3 - 2 * ts**2 + ts
            h01, h11 = -2 * ts**3 + 3 * ts**2, ts**3 - ts**2
            curve = h00 * a + h10 * m0 + h01 * b + h11 * m1
            # 切れ目は瞳の上にあるはず。曲線の大半が瞳から離れるなら別の線の端どうし
            c = np.clip(np.round(curve).astype(int), 0, np.array(P.shape[::-1]) - 1)
            if over[c[:, 1], c[:, 0]].mean() < 0.8:
                continue
            # 眼鏡の枠は凸な曲線。曲がる向きが途中で変わる (S 字) なら別の線どうしを結んでいる
            seg = np.diff(curve, axis=0)
            ln = np.linalg.norm(seg, axis=1) + 1e-6
            turn = (seg[:-1, 0] * seg[1:, 1] - seg[:-1, 1] * seg[1:, 0]) / (
                ln[:-1] * ln[1:]
            )
            if turn.max() > 0.01 and turn.min() < -0.01:
                continue
            used |= {i, j}
            cv2.polylines(
                fill,
                [np.round(curve * 4).astype(np.int32)],
                False,
                255,
                max(1, int(round(thick))),
                cv2.LINE_AA,
                shift=2,
            )
            log.append({"from": a.round(1).tolist(), "to": b.round(1).tolist()})
    return fill, log


def glasses_layer(orig: np.ndarray, ng: np.ndarray, pupils: list[np.ndarray]):
    gm = glasses_mask(orig, ng)
    # 瞳の中の差は、編集で瞳が少し動いた跡 (縁の弧) が多い。瞳の上の枠は bridge_gaps で描き直す
    # 元の絵の瞳は位置が少しずれることがあるので、元の絵でも瞳を取って除く
    holes = []
    for P in pupils:
        near = cv2.dilate(P.astype(np.uint8), disk(25)).astype(bool)
        holes.append(P | thick_blobs(orig, near))
        gm[cv2.dilate(holes[-1].astype(np.uint8), disk(5)).astype(bool)] = 0
    # 眼鏡は目の高さの帯にしかない。編集で輪郭が描き変わった差 (あごの線など) を除く
    if len(pupils) == 2:
        (ax, ay), (bx, by) = (np.argwhere(P).mean(0)[::-1] for P in pupils)
        half = max(90.0, 0.6 * float(np.hypot(bx - ax, by - ay)))
        ys = np.arange(gm.shape[0])[:, None]
        gm[((ys < min(ay, by) - half) | (ys > max(ay, by) + half))[:, 0]] = 0
    gm = drop_small(gm, 60)
    if gm.sum() < 200:
        return None, None, {"area": int(gm.sum()), "bridges": []}
    dist = cv2.distanceTransform(gm, cv2.DIST_L2, 5)
    thick = float(np.median(dist[skeletonize(gm.astype(bool))]) * 2)
    fill, bridges = bridge_gaps(gm, holes, thick)
    core = cv2.erode(gm, np.ones((3, 3), np.uint8)).astype(bool)
    color = np.median(orig[core], axis=0) if core.any() else np.array([30, 30, 30])
    alpha = cv2.dilate(gm, disk(5)) * 255
    rgb = orig.copy()
    # 補った枠は線の色で塗る。元の画素は瞳の黒なので使えない
    fa = fill.astype(np.float32) / 255
    rgb = (rgb * (1 - fa[..., None]) + color * fa[..., None]).astype(np.uint8)
    alpha = np.maximum(alpha, fill)
    alpha = cv2.GaussianBlur(alpha, (3, 3), 0.7)
    # 土台で ng を使う所: 眼鏡の層の下と、元の絵の瞳 (ng の瞳と位置がずれていることがある)
    under = cv2.dilate((alpha > 0).astype(np.uint8), disk(4)).astype(bool)
    for h in holes:
        under |= cv2.dilate(h.astype(np.uint8), disk(9)).astype(bool)
    return (
        (rgb, alpha),
        under,
        {
            "area": int(gm.sum()),
            "thick": round(thick, 1),
            "bridges": bridges,
        },
    )


# ---- 土台 ----


def match_colors(o: np.ndarray, n: np.ndarray, under: np.ndarray) -> np.ndarray:
    """ng の色を、under のまわりで元の絵に合わせる。

    動画編集は肌の明るさも少し変える。補正しないと、ng で埋めた帯が眼鏡の形に明るく浮く。
    under のまわりの、両方で同じ物が描かれている画素 (差が小さく、線でない) で色の差を測り、
    距離で重みを付けてぼかし、under の中へ広げる。
    """
    ring = cv2.dilate(under.astype(np.uint8), disk(25)).astype(bool) & ~under
    diff = o.astype(np.float32) - n.astype(np.float32)
    valid = ring & (np.abs(diff).max(2) < 30) & (gray(o) > DARK)
    w = cv2.GaussianBlur(valid.astype(np.float32), (0, 0), 15)
    d = (
        cv2.GaussianBlur(diff * valid[..., None], (0, 0), 15)
        / np.maximum(w, 1e-4)[..., None]
    )
    d[w < 1e-3] = 0
    return n.astype(np.float32) + d


def lens_of(alpha: np.ndarray, orig: np.ndarray, mask: np.ndarray) -> np.ndarray | None:
    """瞳を囲むレンズの内側。眼鏡の層の枠と元の絵の線 (瞳の近くを除く) で囲まれた、瞳と重なるかたまり。

    枠が髪の線と重なる所は眼鏡の層に入らず切れているので、元の絵の線も壁にする。
    閉じていない (横向きの奥の目で背景までつながる) ときは None。
    """
    near = cv2.dilate(mask.astype(np.uint8), disk(31)).astype(bool)
    wall = (alpha > 64) | ((dark_mask(orig) > 0) & ~near)
    _, lab, stats, _ = cv2.connectedComponentsWithStats(
        (~wall).astype(np.uint8), connectivity=4
    )
    ys, xs = np.nonzero(mask)
    ids = lab[ys, xs]
    ids = ids[ids > 0]
    if not len(ids):
        return None
    c = np.bincount(ids).argmax()
    if stats[c, cv2.CC_STAT_AREA] > LENS_MAX_AREA:
        return None
    return lab == c


def fill_by_side(
    img: np.ndarray,
    region: np.ndarray,
    out: np.ndarray,
    allowed: np.ndarray | None = None,
) -> np.ndarray:
    """消す範囲の各画素を、まわりの外の塗り (線でない画素) の多数決で決めた色の群れからだけ埋め直す。

    眼鏡なしの絵 (ng) では前髪が瞳の上に重なっていることがあり、瞳を消す範囲が髪の塗りと肌の両方にかかる。
    ふつうの inpaint は髪・線・肌の色を混ぜ、灰色のくさびになる。外の塗りの色を群れに分け
    (肌と頬の赤みのように近い色は 1 つにまとめる)、群れごとにその色だけで埋めると、境目が髪の縁の続きになる。
    群れが 1 つなら out (ふつうの inpaint) をそのまま返す。allowed があれば、その中の塗りだけを元にする (レンズの内側)。
    """
    from scipy.ndimage import distance_transform_edt

    ys, xs = np.nonzero(region)
    pad = SIDE_RING + 12
    y0, y1 = max(0, ys.min() - pad), min(img.shape[0], ys.max() + pad + 1)
    x0, x1 = max(0, xs.min() - pad), min(img.shape[1], xs.max() + pad + 1)
    im, r = img[y0:y1, x0:x1], region[y0:y1, x0:x1]
    # 外の塗り。線とそのまわりのにじみは除く。にじみが 1 つの群れになると灰色で埋まる
    # 塗りと塗りの境目 (髪と肌の間の混ざった色) も除く。境目の色が群れになると、髪と肌が 1 つにまとまる
    lab = cv2.cvtColor(im, cv2.COLOR_BGR2LAB).astype(np.float32)
    k5 = np.ones((5, 5), np.uint8)
    spread = np.linalg.norm(cv2.dilate(lab, k5) - cv2.erode(lab, k5), axis=2)
    clean = (
        ~r
        & ~cv2.dilate(dark_mask(im), np.ones((SIDE_EDGE, SIDE_EDGE), np.uint8)).astype(
            bool
        )
        & (spread < SIDE_DE)
    )
    if allowed is not None:
        clean &= allowed[y0:y1, x0:x1]
    if not clean.any():
        return out  # 群れを作れない
    # 瞳の上の端は線 (前髪の先) に囲まれていることが多いので、線の向こうの塗りまで届く幅を取る
    ring = clean & (distance_transform_edt(~r) < SIDE_RING)
    samples = lab[ring]
    if len(samples) < 8:
        return out  # 群れを作れない
    k = min(
        6, len(samples)
    )  # 少ない髪の画素も 1 つの群れになるよう多めに分け、近い色はあとでまとめる
    _, labels, centers = cv2.kmeans(
        samples,
        k,
        None,
        (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 20, 0.5),
        2,
        cv2.KMEANS_PP_CENTERS,
    )
    # 近い色の群れをまとめる。群れのどの色とも ΔE < SIDE_DE のときだけ入れる (数珠つなぎで髪と肌がまとまらない)
    members: list[list[int]] = []
    group = [0] * k
    for i in range(k):
        for gi, ms in enumerate(members):
            if all(np.linalg.norm(centers[i] - centers[j]) < SIDE_DE for j in ms):
                ms.append(i)
                group[i] = gi
                break
        else:
            group[i] = len(members)
            members.append([i])
    gmap = np.full(im.shape[:2], -1, np.int32)
    gmap[ring] = np.array(group)[labels[:, 0]]
    # 外の塗りすべてに、いちばん近い ring の画素の群れを付ける
    _, (ry, rx) = distance_transform_edt(~ring, return_indices=True)
    side = gmap[ry, rx]
    # 範囲の中の画素は、まわりの塗りの多数決 (ぼかした重み) で群れを決める。いちばん近い画素で決めると、
    # 線の向こうの数画素で決まり、髪の縁に肌のこぶができる
    present = np.unique(gmap[ring])
    if len(present) < 2:
        return out
    votes = np.stack(
        [
            cv2.GaussianBlur(
                (ring & (gmap == g)).astype(np.float32), (0, 0), SIDE_SIGMA
            )
            for g in present
        ]
    )
    side_in = present[votes.argmax(0)]
    groups = np.unique(side_in[r])
    if len(groups) < 2:
        return out
    res = out[y0:y1, x0:x1].copy()
    for g in groups:
        src = (r | ~(clean & (side == g))).astype(
            np.uint8
        ) * 255  # この群れの塗りだけを元にする
        fill = cv2.inpaint(im, src, 7, cv2.INPAINT_TELEA)
        use = r & (side_in == g)
        res[use] = fill[use]
    out = out.copy()
    out[y0:y1, x0:x1] = res
    return out


def debris(img: np.ndarray, area: np.ndarray) -> np.ndarray:
    """消して埋めた所 (area) のうち、周りに描かれている色のどれにも近くない画素 (汚れ)。

    平坦な塗りの絵では、消した跡は肌・髪・線・レンズのどの色でもない中間の色になる
    (線の消し残りがぼけた灰色、髪と肌が混ざった色)。周りの輪から k-means で色を取り、
    どの色からも DEBRIS_DE より離れた画素を、DEBRIS_MIN 以上のかたまりだけ数える。
    """
    a8 = area.astype(np.uint8)
    if not a8.any():
        return np.zeros(area.shape, bool)
    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB).astype(np.float32)
    ring = cv2.dilate(a8, disk(31)).astype(bool) & ~cv2.dilate(a8, disk(7)).astype(bool)
    samples = lab[ring]
    k = min(6, len(samples))
    _, _, centers = cv2.kmeans(
        samples,
        k,
        None,
        (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 20, 0.5),
        2,
        cv2.KMEANS_PP_CENTERS,
    )
    px = lab[area]
    d = np.sqrt(((px[:, None, :] - centers[None]) ** 2).sum(2)).min(1)
    off = np.zeros(area.shape, np.uint8)
    off[area] = d > DEBRIS_DE
    n, labs, st, _ = cv2.connectedComponentsWithStats(off, 8)
    big = np.zeros(n, bool)
    big[1:] = st[1:, 4] >= DEBRIS_MIN
    return big[labs]


LINEART = False  # 線画 (flatten.py)。sources.json の hints.lineart で決まる


def erase(
    img: np.ndarray,
    mask: np.ndarray,
    grow: int,
    lens: np.ndarray | None = None,
    filled: list | None = None,
) -> np.ndarray:
    """mask を肌の色で埋める。消す範囲を横切る線 (髪の輪郭など) だけ元に戻す。

    範囲の中で閉じている暗い画素 (瞳の縁のにじみ) は戻さない。
    lens (瞳を囲むレンズの内側) があれば、範囲のうちレンズの内側と枠の内側の半分は、
    レンズの内側の色だけで埋め直す。眼鏡なしの絵では髪の先が瞳に接していることがあり、
    範囲が枠の外の髪にかかると、髪の色と線の黒がレンズの中へにじんで汚れになる。
    """
    m8 = mask.astype(np.uint8)
    region = cv2.dilate(m8, np.ones((grow, grow), np.uint8))
    if FILL_BY_SIDE:
        # 広げた縁のうち、線のにじみでないきれいな塗り (髪や肌) は消さずに残す。
        # 消すと、瞳に重なった前髪の縁まで消え、埋め直しで髪と肌の境目が崩れる
        clean = ~cv2.dilate(
            dark_mask(img), np.ones((SIDE_EDGE, SIDE_EDGE), np.uint8)
        ).astype(bool)
        margin = region.astype(bool) & ~cv2.dilate(
            m8, np.ones((3, 3), np.uint8)
        ).astype(bool)
        region = (region.astype(bool) & ~(margin & clean)).astype(np.uint8)
    lines = dark_mask(img) * (1 - cv2.dilate(m8, np.ones((5, 5), np.uint8)))
    n, lab = cv2.connectedComponents(lines, connectivity=8)
    outside = np.unique(lab[(region == 0) & (lines > 0)])
    crossing = np.isin(lab, outside[outside != 0])
    keep = (
        cv2.dilate(crossing.astype(np.uint8), np.ones((3, 3), np.uint8)) & region
    ).astype(bool)
    if LINEART:  # 地は白だけ。inpaint は残す線の黒を引き込む
        out = img.copy()
        out[region.astype(bool)] = 255
    else:
        out = cv2.inpaint(img, region * 255, 7, cv2.INPAINT_TELEA)
    if FILL_BY_SIDE and not LINEART:
        out = fill_by_side(img, region.astype(bool), out)
    if lens is not None:
        ys, xs = np.nonzero(region)
        y0, y1 = max(0, ys.min() - 20), ys.max() + 21
        x0, x1 = max(0, xs.min() - 20), xs.max() + 21
        r = region[y0:y1, x0:x1].astype(bool)
        ln = lens[y0:y1, x0:x1]
        src = ((r | ~ln) * 255).astype(np.uint8)  # レンズの外は埋める元にしない
        fill = cv2.inpaint(img[y0:y1, x0:x1], src, 7, cv2.INPAINT_TELEA)
        if (
            FILL_BY_SIDE
        ):  # レンズに前髪がかかる (上を向くキー) と、レンズの内側にも髪と肌がある
            full = out.copy()
            full[y0:y1, x0:x1] = fill
            fill = fill_by_side(img, region.astype(bool), full, allowed=lens)[
                y0:y1, x0:x1
            ]
        use = r & cv2.dilate(ln.astype(np.uint8), disk(9)).astype(bool)
        out[y0:y1, x0:x1][use] = fill[use]
    out[keep] = img[keep]
    if filled is not None:  # 埋めた所 (戻した線とその縁を除く)。汚れを測るのに使う
        filled.append(
            region.astype(bool)
            & ~cv2.dilate(keep.astype(np.uint8), disk(5)).astype(bool)
        )
    return out


def flatten_iris(img: np.ndarray, out: np.ndarray, mask: np.ndarray, grow: int) -> np.ndarray:
    """erase した瞳の跡を、まわりの明るい色 (肌か白目) 1 色で塗り直す。眼鏡のない絵のときに使う。

    色のついた大きな虹彩 (クジラ) は、目の開いた所をほぼ埋め、上はまつげに接する。inpaint はまわりの
    まつげの黒や虹彩の残りを引き込み、閉じた目の下に灰色のまだらが出る。消した範囲の外側の輪で、
    明るく色の薄い画素 (L > FLAT_L, 彩度 < FLAT_CHROMA) が FLAT_MIN 以上あれば、その中央値で塗る。
    塗るのは瞳のマスクの 1〜2 px 外まで (瞳の層がかぶる範囲) で、暗い画素 (残した線) は塗らない
    """
    region = cv2.dilate(mask.astype(np.uint8), np.ones((grow, grow), np.uint8))
    ring = cv2.dilate(region, disk(12)).astype(bool) & ~region.astype(bool)
    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB).astype(np.int32)
    chroma = np.hypot(lab[..., 1] - 128, lab[..., 2] - 128)
    light = ring & (lab[..., 0] > FLAT_L) & (chroma < FLAT_CHROMA)
    if light.sum() < FLAT_MIN * ring.sum():
        return out
    tgt = cv2.dilate(mask.astype(np.uint8), disk(3)).astype(bool) & ~(dark_mask(out) > 0)
    out = out.copy()
    out[tgt] = np.median(img[light], 0)
    return out


# ---- main ----


def faceless_glasses(
    fl: np.ndarray, flg: np.ndarray, near_of: np.ndarray | None = None
):
    """のっぺらぼう (fl) と、眼鏡だけ残したのっぺらぼう (flg) の差から眼鏡の層を作る (010)。

    flg = fl * (1 - α) + 線の色 * α として、暗くなった量から α を解く。瞳が無いので、
    元の絵との差で作るときのように瞳と接する枠が欠けない。小さな差 (動画編集の揺らぎ) は捨てる。

    near_of (元の絵と ng の差で見つけた眼鏡の α) を渡すと、その近くだけを残す。2 本の動画は別々に
    編集したものなので、上下を向く動画では髪の線の描き方まで違うことがあり、差に髪が混じる。
    """
    a = gray(fl).astype(np.float32)
    b = gray(flg).astype(np.float32)
    ink = 20.0
    alpha = np.clip((a - b) / np.maximum(a - ink, 1), 0, 1)
    if near_of is not None:
        alpha[~cv2.dilate((near_of > 64).astype(np.uint8), disk(15)).astype(bool)] = 0
    # 2 本の動画で同じ線が 1px ずれた所 (髪や輪郭の線) は細い筋になる。眼鏡の線は 8px ほどの太さなので、細いものを捨てる
    # 眼鏡の線はほぼ黒 (灰色で 10 未満)。片方の動画だけが髪を塗りつぶした所 (茶色、灰色で 60 前後) を芯にしない
    core = (alpha > 0.5) & (b < 40)
    core = cv2.morphologyEx(core.astype(np.uint8), cv2.MORPH_OPEN, disk(5)).astype(bool)
    core = drop_small(core, 60)
    near = cv2.dilate(core.astype(np.uint8), disk(5)).astype(bool)
    alpha[~near | (alpha < 0.15)] = 0
    solid = alpha > 0.9
    color = np.median(flg[solid], axis=0) if solid.any() else np.array([30, 30, 30])
    rgb = np.empty_like(flg)
    rgb[:] = color.astype(np.uint8)
    return (rgb, (alpha * 255).round().astype(np.uint8)), {
        "area": int(core.sum()),
        "faceless": True,
    }


def flow_at(ga: np.ndarray, gb: np.ndarray, pts) -> np.ndarray:
    """ga の点が gb でどこへ動いたか (LK)。追えなかった点は動かさない。

    続きのフレームの間隔が広い (008 の格子のマスを直接つなぐなど) と、瞳や口が MAX_JUMP より大きく動く。
    前の位置ではなく、動いた先の予想位置の近くを探す
    """
    pa = np.array(pts, np.float32).reshape(-1, 1, 2)
    pb, st, _ = cv2.calcOpticalFlowPyrLK(ga, gb, pa, None, winSize=(61, 61), maxLevel=5)
    return np.where(st.astype(bool)[..., None], pb, pa).reshape(-1, 2)


def track_clip(clip: dict, ngs: dict, hints: dict, found: dict | None = None) -> dict:
    """クリップの順に瞳と口をたどる。戻り値は frame id → {"pupils": [mask|None, ...], "mouth": mask|None}。

    クリップに seed (先にたどった別のクリップのフレーム) があれば、そこで見つけた瞳と口の位置から始める。
    見失ったフレーム (まばたきなど) では、最後に見つけた位置を覚えたまま次のフレームを探す。
    前の位置の近くに見つからないときは、前のフレームから LK で動いた先を予想し、その近くを探す (flow_at)。
    """
    out = {}
    eye_hints = [np.array(h, float) for h in hints["eyes"]]
    mouth_hint = hints["mouth"]
    if clip.get("seed") and found and clip["seed"] in found:
        s = found[clip["seed"]]
        eye_hints = [
            np.array(describe_pupil(p)["center"]) if p is not None else h
            for p, h in zip(s["pupils"], eye_hints)
        ]
        if s["mouth"] is not None:
            ys, xs = np.nonzero(s["mouth"])
            mouth_hint = [float(xs.mean()), float(ys.mean())]
    prev_eyes = [None for _ in eye_hints]
    misses = [
        0 for _ in eye_hints
    ]  # 続けて見失ったフレーム数。その分だけ探す範囲を広げる
    prev_mouth = None
    prev_g = (
        cv2.cvtColor(ngs[clip["seed"]], cv2.COLOR_BGR2GRAY)
        if clip.get("seed") in ngs
        else None
    )
    for k, f in enumerate(clip["frames"]):
        img = ngs[f["id"]]
        g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        found_cores = cores(img)

        def pick(ref, near, taken):
            if not found_cores:
                return None
            c = min(found_cores, key=lambda c: np.linalg.norm(c["center"] - ref))
            if np.linalg.norm(c["center"] - ref) > near or any(c is x for x in taken):
                return None
            return c

        eyes = []
        for e, hint in enumerate(eye_hints):
            ref = prev_eyes[e]["center"] if prev_eyes[e] is not None else hint
            near = MAX_JUMP * min(3, 1 + misses[e]) if prev_eyes[e] is not None else 80
            c = pick(ref, near, eyes)
            if c is None and prev_eyes[e] is not None and prev_g is not None:
                # 前の位置の近くに無い: 動いた先の予想位置の近くを探す
                c = pick(flow_at(prev_g, g, [ref])[0], MAX_JUMP, eyes)
            eyes.append(c)
            if c is not None:
                prev_eyes[e] = c
                misses[e] = 0
            else:
                misses[e] += 1
        mouth = None
        if prev_mouth is not None:
            mouth = mouth_follow(img, prev_mouth)
            if mouth is None and prev_g is not None:
                ys, xs = np.nonzero(prev_mouth)
                c0 = [float(xs.mean()), float(ys.mean())]
                ((dx, dy),) = flow_at(prev_g, g, [c0]) - c0
                M = np.float32([[1, 0, dx], [0, 1, dy]])
                moved = (
                    cv2.warpAffine(
                        prev_mouth.astype(np.uint8), M, prev_mouth.shape[::-1]
                    )
                    > 0
                )
                mouth = mouth_follow(img, moved)
                if mouth is None and hints.get("nose"):
                    mouth = mouth_follow(without_outline(img), moved)
        else:
            mouth = mouth_initial(img, mouth_hint)
        if mouth is not None:
            prev_mouth = mouth
        prev_g = g
        out[f["id"]] = {
            "pupils": [pupil_mask(img, c) if c is not None else None for c in eyes],
            "mouth": mouth,
        }
    return out


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--only", help="この id を含むフレームだけ書き出す (確認用)")
    ap.add_argument(
        "--no-fill-by-side",
        action="store_true",
        help="消した所をふつうの inpaint だけで埋める (以前の動き。比べる用)",
    )
    args = ap.parse_args()
    global FILL_BY_SIDE, LINEART
    FILL_BY_SIDE = not args.no_fill_by_side

    src = load_json(OUT / "sources.json")
    frames = {f["id"]: f for c in src["clips"] for f in c["frames"]}
    LINEART = bool(src["hints"].get("lineart"))
    origs, ngs, shifts = {}, {}, {}
    finds = {}  # 瞳と口を探す絵
    for fid, f in frames.items():
        o = read(f["orig"])
        n, shift = align_to(o, read(f["ng"])) if f.get("ng") else (o, [0, 0])
        origs[fid], ngs[fid], shifts[fid] = o, n, shift
        finds[fid] = read(f["find"]) if f.get("find") else n

    found = {}
    for clip in src[
        "clips"
    ]:  # seed のあるクリップは、seed を含むクリップより後に並べる
        for fid, v in track_clip(clip, finds, src["hints"], found).items():
            found.setdefault(fid, v)  # 正面は両方のクリップに入る。先にたどった方を使う

    if src["hints"].get("nose"):  # たどり終えてから分ける (たどるのは鼻とつながったかたまりの方が安定する)
        for v in found.values():
            if v["mouth"] is not None:
                v["mouth"], v["mouth_width"] = split_nose(v["mouth"])

    # eyes_sam.py の瞳のマスクがあれば、瞳はそれを使う (色のついた虹彩も丸ごと取れる)。口はここでたどったもの
    sam = OUT / "eye-masks.npz"
    if sam.exists():
        masks = np.load(sam)
        print(f"瞳: {sam.name} を使う")
        for fid, v in found.items():
            if fid in masks:
                v["pupils"] = [m if m.any() else None for m in masks[fid]]

    dest = OUT / "layers"
    records = {}
    for fid, f in frames.items():
        if not f.get("key", True):  # たどるだけのフレーム
            continue
        if args.only and args.only not in fid:
            continue
        o, n, v = origs[fid], ngs[fid], found[fid]
        d = dest / fid.replace("/", "_")
        d.mkdir(parents=True, exist_ok=True)
        pupils = [p for p in v["pupils"] if p is not None]
        rec = {"id": fid, "pose": f["pose"], "ng_shift": shifts[fid]}

        # 瞳の層。縁のなじみのため 2px 広げる
        eyes = []
        palpha = np.zeros(o.shape[:2], np.uint8)
        for p in v["pupils"]:
            if p is None:
                eyes.append(None)
                continue
            eyes.append(describe_pupil(p))
            palpha |= cv2.dilate(p.astype(np.uint8), disk(5)) * 255
        rec["eyes"] = eyes
        cr = crop_rgba(n, cv2.GaussianBlur(palpha, (3, 3), 0.7))
        if cr:
            cv2.imwrite(str(d / "pupils.png"), cr[0])
            rec["pupils"] = {"src": "pupils.png", "rect": cr[1]}

        if f.get("fl"):
            # 010: 土台は部品と眼鏡を消した動画のフレームをそのまま使い、何も消さない
            fl, _ = align_to(o, read(f["fl"]))
            flg, _ = align_to(o, read(f["flg"]))
            g0 = glasses_layer(o, n, pupils)[0] if f.get("ng") else None
            g, ginfo = faceless_glasses(fl, flg, g0[1] if g0 else None)
            under = None
            cv2.imwrite(
                str(d / "face.jpg"), o, [cv2.IMWRITE_JPEG_QUALITY, 92]
            )  # 眉を測る元
        else:
            g, under, ginfo = (
                glasses_layer(o, n, pupils) if f.get("ng") else (None, None, {})
            )
        rec["glasses_info"] = ginfo
        if g:
            cr = crop_rgba(*g)
            cv2.imwrite(str(d / "glasses.png"), cr[0])
            rec["glasses"] = {"src": "glasses.png", "rect": cr[1]}

        # 土台は元の絵を使い、眼鏡があった所だけ ng で埋める。
        # 動画編集は眼鏡の外も描き変えることがある (まつげを足すなど) ので、ng を全面には使わない
        base = fl if f.get("fl") else o.copy()
        if under is not None:
            nc = match_colors(o, n, under)
            m = cv2.GaussianBlur(under.astype(np.float32), (0, 0), 2)[..., None]
            base = (o * (1 - m) + nc * m).round().clip(0, 255).astype(np.uint8)
        filled = []
        for p in pupils if not f.get("fl") else []:
            lens = lens_of(g[1], o, p) if g else None
            base = erase(base, p, 9, lens, filled)
            if lens is None:
                base = flatten_iris(o, base, p, 9)
        rec["mouth"] = None
        if v["mouth"] is not None:
            rec["mouth"] = mouth_shape(
                v["mouth"], v.get("mouth_width"), f["pose"][0]
            )
            if not f.get("fl"):
                base = erase(base, v["mouth"], 7, filled=filled)
            if LINEART and v.get("mouth_width"):
                rec["mouth"]["muzzle"] = muzzle_shape(o, v["mouth"], rec["mouth"])
                near = cv2.dilate(v["mouth"].astype(np.uint8), disk(21)) > 0
                lab_a = cv2.cvtColor(base, cv2.COLOR_BGR2LAB)[..., 1]
                base[near & (lab_a > 131)] = 255  # 鼻との境に残る舌の色
        area = np.logical_or.reduce(filled) if filled else np.zeros(o.shape[:2], bool)
        dm = debris(base, area)
        rec["debris"] = int(dm.sum())
        if dm.any():
            cv2.imwrite(str(d / "debris.png"), dm.astype(np.uint8) * 255)
        else:
            (d / "debris.png").unlink(missing_ok=True)  # 前に作ったものが残らないように
        cv2.imwrite(str(d / "base.jpg"), base, [cv2.IMWRITE_JPEG_QUALITY, 92])
        records[fid] = rec

    save_json(OUT / "layers.json", {"size": src["size"], "frames": records})
    for fid, r in records.items():
        e = ["o" if x else "-" for x in r["eyes"]]
        gi = r["glasses_info"]
        print(
            f"{fid} pose={r['pose']} eyes={''.join(e)} mouth={'o' if r['mouth'] else '-'} "
            f"glasses={gi.get('area', 0)} bridges={len(gi.get('bridges', []))} shift={r['ng_shift']} "
            f"debris={r.get('debris', 0)}"
        )
    deb = [r.get("debris", 0) for r in records.values()]
    miss = sum(1 for r in records.values() for x in r["eyes"] if x is None)
    print(
        f"keys {len(records)}, debris px total {sum(deb)}, keys with debris {sum(1 for x in deb if x)}, "
        f"eyes not found {miss}"
    )


if __name__ == "__main__":
    main()
