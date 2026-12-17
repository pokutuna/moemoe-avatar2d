# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["numpy", "opencv-python", "scipy"]
# ///
"""眼鏡の枠を、キーごとの絵ではなく値 (閉じた曲線) にする。

元の眼鏡の層は「元の絵 - 眼鏡なしの絵」なので、瞳・顔の輪郭・髪と重なる所で枠が欠ける。欠け方はキーごとに違う。
左右の枠をそれぞれ角の丸い楕円 (超楕円) とし、同じ段 (pitch) の全キーをつなげて一度に当てはめる。

- キーごとの値: 中心 x, y、半径 x, y、傾き (枠 1 つに 5 個)。角ばりは段で共通
- 誤差: 曲線の上の点から、眼鏡の層の線の芯までの距離。14px で頭打ちにして、欠けた所に引かれないようにする
- 元の絵: --sources を渡すと、曲線の全部の点が元の絵の線の上に載ることも求める。眼鏡の層で枠が欠けた所
  (顔の輪郭・瞳・髪と重なる所) も、元の絵には線があるので位置が決まる。左右 50° より外ではこれが無いと外れる
- つながり: キーの間の 2 階差分を小さくする。欠けの多い横向きは、隣のキーからの流れで決まる

出力: out/glasses.json (値、補間の誤差)、out/glasses.jpg (元の絵に重ねた一覧)

  uv run experiments/011-shape-keys-drawing-keys/build/glasses.py
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2
import numpy as np
from common import DARK, EXP, REPO, SRC, Bundle, over
from scipy.optimize import least_squares
from scipy.sparse import lil_matrix

TH = np.linspace(0, 2 * np.pi, 96, endpoint=False)
CAP = 14.0  # 距離の頭打ち (px)
BRIDGE = 12.5  # ブリッジの線の太さ (px)。元の絵で測ると 13 px
HALF = 6.6  # 枠の線の太さの半分 (px)。描いた線の見た目の太さが元の絵 (13〜14px) と揃う値
STEP2 = np.array([2.5, 2, 1.5, 0.6, 0.015])  # 2 階差分の目安 (中心 x, y, 半径 x, y, 傾き)


def curve(v, th=TH):
    cx, cy, rx, ry, rot, sq = v
    p = 2 / sq  # sq = 2 で楕円、大きいほど角ばる
    c, s = np.cos(th), np.sin(th)
    x, y = rx * np.sign(c) * np.abs(c) ** p, ry * np.sign(s) * np.abs(s) ** p
    co, si = np.cos(rot), np.sin(rot)
    return np.stack([cx + co * x - si * y, cy + si * x + co * y], -1)


def core(alpha):
    """線の芯: 線の外までの距離が極大の所。"""
    d = cv2.distanceTransform((alpha > 128).astype(np.uint8), cv2.DIST_L2, 5)
    return (d > 3.3) & (d >= cv2.dilate(d, np.ones((3, 3))) - 0.3)


def ink(path):
    """元の絵の線の内側 (縁から 4px) までの距離。瞳や髪も含むので、引き寄せるためでなく、線の無い所を避けるために使う。"""
    g = cv2.imread(path, cv2.IMREAD_GRAYSCALE)
    d = cv2.distanceTransform((g < DARK).astype(np.uint8), cv2.DIST_L2, 5)
    return np.minimum(cv2.distanceTransform((d < 4).astype(np.uint8), cv2.DIST_L2, 5), 60)


def look(D, q):
    q = np.clip(q, 0, D.shape[0] - 2)
    i = np.floor(q).astype(int)
    f = q - i
    x, y = i.T
    top = D[y, x] * (1 - f[:, 0]) + D[y, x + 1] * f[:, 0]
    bot = D[y + 1, x] * (1 - f[:, 0]) + D[y + 1, x + 1] * f[:, 0]
    return top * (1 - f[:, 1]) + bot * f[:, 1]


def fit_row(Ds, mid, c0, Is=None):
    """段の全キーの枠 1 つ。Ds: 線の芯までの距離の画像、mid: 正面のキー、c0: 正面の目の中心、Is: 元の絵の線までの距離。"""
    n = len(Ds)
    soft = lambda d: CAP * np.tanh(d / CAP)
    fit = lambda i, c: soft(look(Ds[i], c)) if Is is None else np.r_[soft(look(Ds[i], c)), 2 * soft(look(Is[i], c))]
    k = 1 if Is is None else 2
    lo, hi = [0, 0, 30, 25, -0.5, 1.8], [Ds[0].shape[1], Ds[0].shape[0], 110, 60, 0.5, 4]
    v = min((least_squares(lambda v: soft(look(Ds[mid], curve(v))), [c0[0] + dx, c0[1], rx, 41, 0, 2.3], bounds=(lo, hi))
             for dx in (-12, 0, 12) for rx in (70, 85)), key=lambda r: r.cost).x
    P, sq = np.zeros((n, 5)), v[5]
    P[mid] = v[:5]
    # 正面から外へ、隣までの動きを延ばした所から当てる
    for rng, back in ((range(mid + 1, n), -1), (range(mid - 1, -1, -1), 1)):
        vel = np.zeros(5)
        for i in rng:
            g = P[i + back] + vel
            P[i] = least_squares(lambda u: np.r_[fit(i, curve(np.r_[u, sq])),
                                                 3 * (u - g) / np.array([4, 3, 2, 1, 0.03])], g).x
            vel = 0.5 * vel + 0.5 * (P[i] - P[i + back])
    # 段全体で解き直す
    m = k * len(TH) // 2

    def res(u):
        Q = u.reshape(n, 5)
        d = np.concatenate([fit(i, curve(np.r_[Q[i], sq], TH[::2])) for i in range(n)])
        return np.r_[d, (3 * (Q[2:] - 2 * Q[1:-1] + Q[:-2]) / STEP2).ravel()]

    J = lil_matrix((n * m + (n - 2) * 5, n * 5), dtype=int)
    for i in range(n):
        J[i * m : (i + 1) * m, i * 5 : i * 5 + 5] = 1
    for i in range(n - 2):
        for c in range(5):
            for h in range(3):
                J[n * m + i * 5 + c, (i + h) * 5 + c] = 1
    P = least_squares(res, P.ravel(), jac_sparsity=J, max_nfev=60).x.reshape(n, 5)
    hit = [float((look(Ds[i], curve(np.r_[P[i], sq])) < 3).mean()) for i in range(n)]
    return P, float(sq), hit


def bridge(al, v0, v1):
    """2 つの枠の間の線の y。両側の縁の間の列で、濃い画素の中央。測れなければ None。"""
    a, b = curve(v0)[:, 0].max() + HALF + 2, curve(v1)[:, 0].min() - HALF - 2
    cy = (v0[1] + v1[1]) / 2
    ys = []
    for x in range(int(np.ceil(a)), int(b) + 1):
        y = np.nonzero(al[int(cy - 35) : int(cy + 25), x] > 128)[0]
        if 5 < len(y) < 22:
            ys.append(int(cy - 35) + y.mean())
    return float(np.median(ys) - cy) if len(ys) >= 4 else None


def dark(g):
    """眼鏡の層 (色は透明度を掛けたもの) のうち線の黒だけの透明度。層の縁は肌色を含むので、そのまま黒く塗ると太る。"""
    return np.clip(g[..., 3] - g[..., :3] @ np.array([0.114, 0.587, 0.299], np.float32) * 255 / 225, 0, 255)


def far_temple(al, v, c, side):
    """奥のレンズ越しに見えるつる。枠の外側の縁から顔の輪郭まで続く短い横線だけを、元の層から取る。

    枠の外に出たつるは顔の輪郭や髪と混ざって切り分けられないので描かない。
    """
    S = al.shape[0]
    out = np.zeros((S, S), np.uint8)
    inner = np.zeros((S, S), np.uint8)
    cv2.fillPoly(inner, [np.round(c).astype(np.int32)], 1)
    cv2.polylines(inner, [np.round(c).astype(np.int32)], True, 0, int(2 * HALF) - 1)
    edge = c[:, 0].min() if side < 0 else c[:, 0].max()
    y0, y1 = int(v[1] - 0.5 * v[3]), int(v[1] + 0.5 * v[3])
    last = None
    for n, x in enumerate(range(int(round(edge)), int(round(v[0])), -side)):
        on = (al[y0:y1, x] > 128) & (inner[y0:y1, x] > 0)
        if n < HALF + 2 or not inner[y0:y1, x].any():
            continue
        lab = np.split(np.nonzero(on)[0], np.nonzero(np.diff(np.nonzero(on)[0]) > 1)[0] + 1)
        runs = [q for q in lab if 6 <= len(q) <= 20 and (last is None or abs(q.mean() - last) < 4)]
        if len(runs) != 1:
            if last is None and n < 3 * HALF:  # 枠の曲線が線の芯より内側にあり、まだ枠の線の中
                continue
            break
        first, last = last is None, runs[0].mean()
        a, b = y0 + runs[0][0] - 2, y0 + runs[0][-1] + 3
        out[a:b, x] = al[a:b, x]
        if first:  # 枠の下まで延ばして、すき間を空けない
            for q in range(1, n + 1):
                out[a:b, x + side * q] = al[a:b, x]
    return out if (out > 128).any(0).sum() >= 14 else np.zeros_like(out)


def join_temple(al, v, c, side):
    """枠から離れたつるを、つるの向きのまま枠まで延ばす。離れていなければ al をそのまま返す。

    瞳が枠のすぐそばに来る角度では、瞳の周りを層から除くときに、枠の一部とつるの根元も消えている。
    """
    edge = c[:, 0].max() if side > 0 else c[:, 0].min()
    y0, y1 = int(v[1] - v[3]), int(v[1] + 0.7 * v[3])
    mids = []  # 枠の外の列ごとの (枠からの距離, 線の中央の y, 太さ)
    for n in range(int(HALF) + 2, 70):
        x = int(round(edge + side * n))
        q = np.nonzero(al[y0:y1, x] > 128)[0]
        ok = 5 <= len(q) <= 20 and q[-1] - q[0] < len(q) + 2
        mids.append((n, y0 + q.mean(), len(q)) if ok else None)
    start = next((i for i in range(len(mids) - 25) if all(mids[i : i + 25])), None)
    if not start:  # 根元までつながっているか、つるが見つからない
        return al
    n, y, w = np.array(mids[start : start + 25]).T
    k, b = np.polyfit(n, y, 1)
    out = al.copy()
    # 始まりの数列は端が欠けて細いので、太さのそろった所まで重ねて描く
    p, q = [(edge + side * t, k * t + b) for t in (-HALF, n[0] + 8)]
    fix = np.zeros(al.shape, np.uint8)
    pts = np.round((np.array([p, q]) + 0.5) * 16).astype(np.int32)
    cv2.polylines(fix, [pts], False, 255, int(round(np.median(w))) - 2, cv2.LINE_AA, 4)
    return np.maximum(out, fix.astype(out.dtype))


def draw(al, v0, v1, dy, yaw, S, color, rims=True):
    """枠・ブリッジ・つるを描いた層 (BGRA)。rims=False ならつるだけ。つるは元の層から、手前側の枠につながる線だけを使う。"""
    Z = 4  # 大きく描いて縮める
    a = np.zeros((S * Z, S * Z), np.uint8)
    pts = lambda p: [np.round((np.asarray(p) + 0.5) * Z * 16).astype(np.int32)]
    th = np.linspace(0, 2 * np.pi, 240, endpoint=False)
    c0, c1 = curve(v0, th), curve(v1, th)
    w = int(2 * HALF * Z)
    for c in (c0, c1):
        cv2.polylines(a, pts(c), True, 255, w, cv2.LINE_AA, 4)
    y = (v0[1] + v1[1]) / 2 + dy
    right = c0[c0[:, 0] > v0[0]]
    left = c1[c1[:, 0] < v1[0]]
    p, q = right[np.abs(right[:, 1] - y).argmin()], left[np.abs(left[:, 1] - y).argmin()]
    cv2.polylines(a, pts([p, q]), False, 255, int(BRIDGE * Z), cv2.LINE_AA, 4)
    a = cv2.resize(a, (S, S), interpolation=cv2.INTER_AREA)
    # つる: 枠の外側だけを見て、枠に触れているかたまりを残す
    xs = np.arange(S)[None].repeat(S, 0)
    rim = cv2.dilate((a > 128).astype(np.uint8), np.ones((5, 5), np.uint8))
    if not rims:
        a[:] = 0
    for side, v, c in ((-1, v0, c0), (1, v1, c1)):
        if yaw * side > 12:
            a = np.maximum(a, far_temple(al, v, c, side))
            continue
        al = join_temple(al, v, c, side)
        out = (xs < v[0]) if side < 0 else (xs > v[0])
        ring = np.zeros((S, S), np.uint8)
        cv2.fillPoly(ring, [np.round(c).astype(np.int32)], 1)
        m = ((al > 20) & out & (ring == 0)).astype(np.uint8)
        _, lab = cv2.connectedComponents(m)
        edge = c[:, 0].min() - HALF if side < 0 else c[:, 0].max() + HALF
        beyond = (xs < edge) if side < 0 else (xs > edge)
        ids = np.unique(lab[(rim > 0) & (m > 0)])
        keep = np.isin(lab, ids[ids > 0]) & (beyond | (np.abs(xs - edge) < 14))
        a = np.maximum(a, np.where(keep, al, 0).astype(np.uint8))
    return np.dstack([np.full((S, S, 3), color, np.uint8), a])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bundle", default=str(SRC))
    ap.add_argument("--out", default=str(EXP / "out/glasses.json"), help="値の出力先。一覧の絵は同じ名前の .jpg")
    ap.add_argument("--sources", help="束を作った sources.json。渡すと元の絵の線も使う")
    a = ap.parse_args()
    orig = {}
    if a.sources:
        orig = {f["id"]: str(REPO / f["orig"]) for c in json.loads(Path(a.sources).read_text())["clips"] for f in c["frames"]}
    B = Bundle(Path(a.bundle))
    res, sheets = {"bundle": a.bundle, "half": HALF, "rows": {}}, []
    for p, row in B.rows().items():
        yaw = np.array([B.keys[k]["pose"][0] for k in row])
        mid = int(np.abs(yaw).argmin())
        al = [B.glasses(k)[..., 3] for k in row]
        Ds = [np.minimum(cv2.distanceTransform((~core(x)).astype(np.uint8), cv2.DIST_L2, 5), 60) for x in al]
        Is = [ink(orig[B.keys[k]["id"]]) for k in row] if orig else None
        fits = [fit_row(Ds, mid, B.keys[row[mid]]["eyes"][s]["center"], Is) for s in (0, 1)]
        V = [np.c_[P, np.full(len(row), sq)] for P, sq, _ in fits]
        dy = [bridge(al[i], V[0][i], V[1][i]) for i in range(len(row))]
        got = [i for i, d in enumerate(dy) if d is not None]
        dy = np.interp(range(len(row)), got, [dy[i] for i in got])
        dy = np.array([np.median(dy[max(0, i - 1) : i + 2]) for i in range(len(row))])
        # 値だけを持つ角度を n 個に減らし、間を直線で補ったときのずれ (曲線の上の最大, px)
        interp = {}
        for n in (3, 4, 5, 6, 7, 9):
            id = np.unique(np.round(np.linspace(0, len(row) - 1, n)).astype(int))
            e = [np.linalg.norm(curve(v[i]) - curve(np.array([np.interp(yaw[i], yaw[id], v[id, c]) for c in range(6)])), axis=1).max()
                 for v in V for i in range(len(row)) if i not in id]
            interp[n] = [float(max(e)), float(np.mean(e))]
        res["rows"][str(p)] = dict(keys=row, yaw=yaw.tolist(), rims=[v.tolist() for v in V], bridge=dy.tolist(),
                                   hit=[f[2] for f in fits], interp=interp)
        print(f"pitch {p:+d} 線に乗った割合の最小 {min(min(f[2]) for f in fits):.2f}  補間のずれ 最大/平均 "
              + " ".join(f"{n}:{x:.1f}/{y:.1f}" for n, (x, y) in interp.items()))
        ims = []
        for i, k in enumerate(row):
            im = np.clip(over(B.base(k), B.glasses(k)), 0, 255).astype(np.uint8).copy()
            for v in V:
                cv2.polylines(im, [np.round(curve(v[i]) * 8).astype(np.int32)], True, (0, 0, 255), 3, cv2.LINE_AA, 3)
            y = max(0, int((V[0][i, 1] + V[1][i, 1]) / 2 - 75))
            im = im[y : y + 150, 60:700]
            cv2.putText(im, f"{p} {B.keys[k]['label'][0]:.0f}", (5, 22), 0, 0.7, (255, 0, 0), 2)
            ims.append(im)
        ims += [np.full_like(ims[0], 255)] * (-len(ims) % 5)
        sheets.append(np.vstack([np.hstack(ims[i : i + 5]) for i in range(0, len(ims), 5)]))
    Path(a.out).write_text(json.dumps(res))
    cv2.imwrite(str(Path(a.out).with_suffix(".jpg")), cv2.resize(np.vstack(sheets), None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA))


if __name__ == "__main__":
    main()
