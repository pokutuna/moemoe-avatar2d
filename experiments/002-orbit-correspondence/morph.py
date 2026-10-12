# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["numpy", "opencv-python", "torch", "torchvision"]
# ///
"""orbit 動画の隣り合うフレームの間を、対応の取り方を変えて補間し、比較用に書き出す。

方式:
  crossfade  対応を取らずに重ねるだけ (基準)
  dis        OpenCV DIS オプティカルフローで両側から変形して重ねる
  raft       RAFT (torchvision) のフローで同じことをする
  grid       RAFT のフローを粗い格子 (メッシュ) に落としてから変形する。Inochi2D の格子変形に近い
  sparse     特徴点を LK で追い、三角形分割して三角形ごとに変形する (点を手で打つメッシュ変形の自動版)

例:
  uv run experiments/002-orbit-correspondence/morph.py imgs/yokko-orbit.mp4
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
METHODS = ["crossfade", "dis", "raft", "grid", "sparse"]


def load_frames(video: Path) -> list[np.ndarray]:
    """動画、または連番画像の入ったディレクトリを読む。"""
    if video.is_dir():
        return [cv2.imread(str(p)) for p in sorted(video.glob("*.png"))]
    cap = cv2.VideoCapture(str(video))
    frames = []
    while True:
        ok, f = cap.read()
        if not ok:
            break
        frames.append(f)
    return frames


def sequence(n_loop: int, max_deg: float) -> list[tuple[int, float]]:
    """yaw -max..+max を並べたフレーム番号の列。動画はフレームが進むと画面の左を向く (yaw -)。"""
    step = 360 / n_loop
    k = int(max_deg // step)
    return [(i % n_loop, -i * step) for i in range(k, -k - 1, -1)]


# ---- フロー ----


def flow_dis(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
    ga, gb = cv2.cvtColor(a, cv2.COLOR_BGR2GRAY), cv2.cvtColor(b, cv2.COLOR_BGR2GRAY)
    return dis.calc(ga, gb, None)


class Raft:
    def __init__(self) -> None:
        import torch
        from torchvision.models.optical_flow import Raft_Large_Weights, raft_large

        self.torch = torch
        self.device = "mps" if torch.backends.mps.is_available() else "cpu"
        w = Raft_Large_Weights.DEFAULT
        self.model = raft_large(weights=w).eval().to(self.device)
        self.tf = w.transforms()

    def __call__(self, a: np.ndarray, b: np.ndarray) -> np.ndarray:
        t = self.torch
        ta = t.from_numpy(cv2.cvtColor(a, cv2.COLOR_BGR2RGB)).permute(2, 0, 1)[None]
        tb = t.from_numpy(cv2.cvtColor(b, cv2.COLOR_BGR2RGB)).permute(2, 0, 1)[None]
        ta, tb = self.tf(ta, tb)
        with t.no_grad():
            out = self.model(ta.to(self.device), tb.to(self.device))[-1]
        return out[0].permute(1, 2, 0).cpu().numpy()


def to_grid(flow: np.ndarray, cells: int) -> np.ndarray:
    """フローを cells x cells の格子点に落とし、格子内は双線形で埋め戻す (格子メッシュ変形と同じ)。"""
    h, w = flow.shape[:2]
    coarse = cv2.resize(flow, (cells + 1, cells + 1), interpolation=cv2.INTER_AREA)
    return cv2.resize(coarse, (w, h), interpolation=cv2.INTER_LINEAR)


# ---- 変形 ----


def backwarp(img: np.ndarray, flow: np.ndarray) -> np.ndarray:
    h, w = flow.shape[:2]
    gx, gy = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
    return cv2.remap(
        img,
        gx + flow[..., 0],
        gy + flow[..., 1],
        cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_REPLICATE,
    )


def interp_flow(a, b, f_ab, f_ba, t: float) -> np.ndarray:
    """Super SloMo の線形近似で中間の時刻 t から両端へのフローを作り、両側を変形して重ねる。"""
    f_t0 = -(1 - t) * t * f_ab + t * t * f_ba
    f_t1 = (1 - t) * (1 - t) * f_ab - t * (1 - t) * f_ba
    wa, wb = backwarp(a, f_t0), backwarp(b, f_t1)
    return cv2.addWeighted(wa, 1 - t, wb, t, 0)


def sparse_points(a: np.ndarray, b: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    ga, gb = cv2.cvtColor(a, cv2.COLOR_BGR2GRAY), cv2.cvtColor(b, cv2.COLOR_BGR2GRAY)
    pa = cv2.goodFeaturesToTrack(ga, maxCorners=600, qualityLevel=0.01, minDistance=12)
    lk = dict(winSize=(31, 31), maxLevel=4)
    pb, st, _ = cv2.calcOpticalFlowPyrLK(ga, gb, pa, None, **lk)
    pa2, st2, _ = cv2.calcOpticalFlowPyrLK(gb, ga, pb, None, **lk)
    good = (
        (st[:, 0] == 1)
        & (st2[:, 0] == 1)
        & (np.linalg.norm(pa - pa2, axis=2)[:, 0] < 1.0)
    )
    pa, pb = pa[good, 0], pb[good, 0]
    h, w = ga.shape
    # 画面の縁は固定して、三角形が全面を覆うようにする
    edge = [(x, y) for x in np.linspace(0, w - 1, 9) for y in (0, h - 1)]
    edge += [(x, y) for y in np.linspace(0, h - 1, 9)[1:-1] for x in (0, w - 1)]
    edge = np.array(edge, np.float32)
    return np.vstack([pa, edge]), np.vstack([pb, edge])


def warp_triangles(
    img: np.ndarray, src: np.ndarray, dst: np.ndarray, tris: np.ndarray
) -> np.ndarray:
    out = np.zeros_like(img)
    for tri in tris:
        s, d = src[tri].astype(np.float32), dst[tri].astype(np.float32)
        x, y, w, h = cv2.boundingRect(d)
        if w == 0 or h == 0:
            continue
        m = cv2.getAffineTransform(s, d - np.float32([x, y]))
        patch = cv2.warpAffine(
            img, m, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT
        )
        mask = np.zeros((h, w), np.uint8)
        cv2.fillConvexPoly(mask, np.int32(np.round(d - [x, y])), 1, lineType=cv2.LINE_8)
        y0, x0 = max(y, 0), max(x, 0)
        y1, x1 = min(y + h, img.shape[0]), min(x + w, img.shape[1])
        if y1 <= y0 or x1 <= x0:
            continue
        sub = (slice(y0 - y, y1 - y), slice(x0 - x, x1 - x))
        region = out[y0:y1, x0:x1]
        mk = mask[sub].astype(bool)
        region[mk] = patch[sub][mk]
    return out


def delaunay(points: np.ndarray, w: int, h: int) -> np.ndarray:
    sub = cv2.Subdiv2D((0, 0, w + 1, h + 1))
    for p in points:
        sub.insert((float(np.clip(p[0], 0, w - 1)), float(np.clip(p[1], 0, h - 1))))
    index = {
        (round(float(p[0]), 2), round(float(p[1]), 2)): i for i, p in enumerate(points)
    }
    tris = []
    for t in sub.getTriangleList():
        pts = [(round(float(t[i]), 2), round(float(t[i + 1]), 2)) for i in (0, 2, 4)]
        if all(p in index for p in pts):
            tris.append([index[p] for p in pts])
    return np.array(tris)


def interp_sparse(a, b, pa, pb, tris, t: float) -> np.ndarray:
    pt = (1 - t) * pa + t * pb
    wa = warp_triangles(a, pa, pt, tris)
    wb = warp_triangles(b, pb, pt, tris)
    return cv2.addWeighted(wa, 1 - t, wb, t, 0)


# ---- main ----


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("video")
    ap.add_argument("--loop", type=int, default=72, help="360° に割り当てるフレーム数")
    ap.add_argument("--max-deg", type=float, default=45)
    ap.add_argument("--steps", type=int, default=5, help="1 区間を何分割するか")
    ap.add_argument("--grid", type=int, default=16, help="grid 方式の格子の分割数")
    ap.add_argument("--methods", default=",".join(METHODS))
    ap.add_argument("-o", "--out", default=str(HERE / "out"))
    args = ap.parse_args()

    frames = load_frames(Path(args.video))
    seq = sequence(args.loop, args.max_deg)
    methods = args.methods.split(",")
    out = Path(args.out)
    raft = Raft() if {"raft", "grid"} & set(methods) else None

    manifest = {
        "video": args.video,
        "steps": args.steps,
        "methods": methods,
        "items": [],
        "timing": {},
    }
    timing = {m: 0.0 for m in methods}
    idx = 0
    for (fa, ya), (fb, yb) in zip(seq, seq[1:]):
        a, b = frames[fa], frames[fb]
        f_dis = (flow_dis(a, b), flow_dis(b, a)) if "dis" in methods else None
        f_raft = (raft(a, b), raft(b, a)) if raft else None
        if "sparse" in methods:
            pa, pb = sparse_points(a, b)
            tris = delaunay((pa + pb) / 2, a.shape[1], a.shape[0])
        last = (fb, yb) == seq[-1]
        for s in range(args.steps + (1 if last else 0)):
            t = s / args.steps
            for m in methods:
                t0 = time.perf_counter()
                if t == 0:
                    img = a
                elif t == 1:
                    img = b
                elif m == "crossfade":
                    img = cv2.addWeighted(a, 1 - t, b, t, 0)
                elif m == "dis":
                    img = interp_flow(a, b, *f_dis, t)
                elif m == "raft":
                    img = interp_flow(a, b, *f_raft, t)
                elif m == "grid":
                    img = interp_flow(
                        a,
                        b,
                        to_grid(f_raft[0], args.grid),
                        to_grid(f_raft[1], args.grid),
                        t,
                    )
                elif m == "sparse":
                    img = interp_sparse(a, b, pa, pb, tris, t)
                timing[m] += time.perf_counter() - t0
                d = out / m
                d.mkdir(parents=True, exist_ok=True)
                cv2.imwrite(
                    str(d / f"{idx:04d}.jpg"), img, [cv2.IMWRITE_JPEG_QUALITY, 90]
                )
            manifest["items"].append(
                {"yaw": round(ya + (yb - ya) * t, 3), "frames": [fa, fb], "t": t}
            )
            idx += 1
        print(f"frames {fa:2d} -> {fb:2d}  yaw {ya:+6.1f} -> {yb:+6.1f}")

    manifest["timing"] = {m: round(v, 2) for m, v in timing.items()}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1))
    print(f"{idx} 枚 x {len(methods)} 方式 -> {out}")
    print("合成だけの時間 (秒):", manifest["timing"])


if __name__ == "__main__":
    main()
