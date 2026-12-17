"""共有メッシュの束 (009 の shared.py の出力) を読み、ビューアと同じ混ぜ方でキーの絵を別の形へ寄せて描く。"""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np

EXP = Path(__file__).resolve().parents[1]
REPO = EXP.parents[1]
SRC = REPO / "experiments/009-dense-flow/out/orbit-keys-yaw-shared6/bundle"
DARK = 120  # これより暗い画素を線とする (009 と同じ)
FAR = 3  # 線どうしがこれより離れたら合っていないとする (px。009 と同じ)
INK_SHARP, OCC_SHARP, GAMMA = 8.0, 24.0, 4.0  # 007 のビューアの既定


class Bundle:
    def __init__(self, path: Path = SRC):
        self.path = path
        self.m = json.loads((path / "manifest.json").read_text())
        assert "shared_mesh" in self.m, "全キーで 1 つのメッシュを共有する束が要る"
        self.S = self.m["size"]
        self.keys = self.m["keys"]
        nk = len(self.keys)
        self.X = [None] * nk
        self.occ = [None] * nk
        for s in self.m["simplices"]:
            K, n, nt = len(s["keys"]), s["mesh"]["n"], s["mesh"]["nt"]
            raw = (path / s["mesh"]["src"]).read_bytes()
            pos = np.frombuffer(raw, np.int16, K * n * 2).reshape(K, n, 2) / 8
            off = K * n * 4
            T = np.frombuffer(raw, np.uint16, nt, offset=off).reshape(-1, 3)
            off += -(-nt * 2 // 4) * 4
            occ = np.frombuffer(raw, np.uint8, K * n, offset=off).reshape(K, n) / 255
            for i, k in enumerate(s["keys"]):
                self.X[k], self.occ[k] = pos[i].astype(np.float32), occ[i].astype(np.float32)
        self.T = T.astype(np.int64)

    def rows(self) -> dict[int, list[int]]:
        """pitch の段 → yaw の小さい順のキー。"""
        out: dict[int, list[int]] = {}
        for i, k in enumerate(self.keys):
            out.setdefault(round(k["pose"][1]), []).append(i)
        return {p: sorted(v, key=lambda i: self.keys[i]["pose"][0]) for p, v in sorted(out.items())}

    def base(self, k: int) -> np.ndarray:
        return cv2.imread(str(self.path / self.keys[k]["base"])).astype(np.float32)

    def glasses(self, k: int) -> np.ndarray:
        """眼鏡の層 (S, S, 4)。色は透明度を掛けたもの、0〜255。無ければ全部 0。"""
        out = np.zeros((self.S, self.S, 4), np.float32)
        g = self.keys[k].get("glasses")
        if g:
            im = cv2.imread(str(self.path / g["src"]), cv2.IMREAD_UNCHANGED).astype(np.float32)
            im[..., :3] *= im[..., 3:] / 255
            x, y = g["rect"][:2]
            out[y : y + im.shape[0], x : x + im.shape[1]] = im
        return out


class Target:
    """メッシュの頂点が P にある形。出力の画素ごとに、どの三角形のどこかを持つ。"""

    def __init__(self, P: np.ndarray, T: np.ndarray, S: int):
        a, b, c = P[T[:, 0]], P[T[:, 1]], P[T[:, 2]]
        M = np.stack([b - a, c - a], -1).astype(np.float64)
        det = M[:, 0, 0] * M[:, 1, 1] - M[:, 0, 1] * M[:, 1, 0]
        ok = det > 1e-3
        idx = np.full((S, S), -1, np.int32)
        q = np.round(P * 16).astype(np.int32)
        for i in np.nonzero(ok)[0]:
            cv2.fillConvexPoly(idx, q[T[i]], int(i), lineType=cv2.LINE_8, shift=4)
        self.hole = idx < 0
        ti = np.maximum(idx, 0)
        inv = np.zeros_like(M)
        inv[ok] = np.linalg.inv(M[ok])
        ys, xs = np.mgrid[0:S, 0:S].astype(np.float32)
        d = np.stack([xs, ys], -1) - a[ti]
        I = inv[ti]
        l1 = I[..., 0, 0] * d[..., 0] + I[..., 0, 1] * d[..., 1]
        l2 = I[..., 1, 0] * d[..., 0] + I[..., 1, 1] * d[..., 1]
        self.lam = np.stack([1 - l1 - l2, l1, l2], -1).astype(np.float32)
        self.V = T[ti]

    def field(self, v: np.ndarray) -> np.ndarray:
        """頂点の値 v を画素へ。"""
        if v.ndim == 1:
            return (v[self.V] * self.lam).sum(-1)
        return np.einsum("hwk,hwkc->hwc", self.lam, v[self.V])

    def pull(self, img: np.ndarray, Xk: np.ndarray, border) -> np.ndarray:
        m = self.field(Xk).astype(np.float32)
        out = cv2.remap(img, m[..., 0], m[..., 1], cv2.INTER_LINEAR,
                        borderMode=cv2.BORDER_CONSTANT, borderValue=border)
        out[self.hole] = border if np.ndim(border) else border
        return out


def ink(c: np.ndarray) -> np.ndarray:
    """白の上に置いたときの暗さ 0〜1。c は BGR、または透明度を掛けた BGRA (0〜255)。"""
    a = c[..., 3] if c.shape[-1] == 4 else 255.0
    return (a - c[..., :3] @ np.array([0.114, 0.587, 0.299], np.float32)) / 255


def mix(ims: list[np.ndarray], ws: list[float], occ: np.ndarray) -> np.ndarray:
    """renderer.js の mixKeys と同じ混ぜ方 (時間で溶かす useFade は使わない)。"""
    cw = np.array(ws, np.float32) ** GAMMA
    cw /= cw.sum()
    on = cw >= 0.02
    k = np.stack([ink(im) for im, o in zip(ims, on) if o])
    g = 1 + INK_SHARP * np.clip(k.max(0) - k.min(0), 0, 1) + OCC_SHARP * np.clip(occ, 0, 1)  # 穴では三角形の外へ延びて範囲を出る
    c = [np.power(w, g) for w in cw]
    s = np.maximum(sum(c), 1e-6)
    return sum((ci / s)[..., None] * im for ci, im in zip(c, ims))


def over(base: np.ndarray, gl: np.ndarray) -> np.ndarray:
    return base * (1 - gl[..., 3:] / 255) + gl[..., :3]


def lines(img: np.ndarray) -> np.ndarray:
    return cv2.cvtColor(np.clip(img, 0, 255).astype(np.uint8), cv2.COLOR_BGR2GRAY) < DARK


def dist(line: np.ndarray) -> np.ndarray:
    return cv2.distanceTransform((~line).astype(np.uint8), cv2.DIST_L2, 5)
