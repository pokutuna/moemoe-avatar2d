# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["numpy", "opencv-python", "scipy"]
# ///
"""layers.json のキーを、ビューアが読む 1 つの束 (out/bundle/) にまとめる。

- キー: 向き (yaw, pitch) ごとの土台・瞳 (左右別)・眼鏡・口の形・おさげ
- 単体 (simplex): 向きの空間で隣り合うキーの組。2 つ (yaw だけ) か 3 つ (yaw と pitch)。
  組ごとに対応点を取り (002 の sparse: 角を LK で往復して追う)、三角形メッシュにする

向きの空間の分割は、キーの (yaw, pitch) の Delaunay。pitch が全部 0 なら yaw の隣どうしの線分になる。

例:
  uv run experiments/007-face-driven-avatar/build/bundle.py --max-yaw 60
"""

from __future__ import annotations

import argparse
import importlib.util
import shutil

import cv2
import numpy as np
from scipy.spatial import Delaunay

from common import OUT, REPO, crop_rgba, load_json, read, save_json

EDGE_N = 9


def load_ponytail_finder():
    path = REPO / "experiments/005-orbit-ponytail-sway/extract_ponytail.py"
    spec = importlib.util.spec_from_file_location("extract_ponytail", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.find


# ---- 対応点 ----


def track(
    ga: np.ndarray, gb: np.ndarray, pa: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    lk = dict(winSize=(31, 31), maxLevel=4)
    pb, st, _ = cv2.calcOpticalFlowPyrLK(ga, gb, pa, None, **lk)
    pa2, st2, _ = cv2.calcOpticalFlowPyrLK(gb, ga, pb, None, **lk)
    good = (
        (st[:, 0] == 1)
        & (st2[:, 0] == 1)
        & (np.linalg.norm(pa - pa2, axis=2)[:, 0] < 1.0)
    )
    return pb, good


def correspond(imgs: list[np.ndarray], max_pts: int = 600) -> np.ndarray:
    """imgs[0] の角を残りのすべてへ追う。戻り値は (キー数, 点数, 2)。画面の縁の点は固定で足す。"""
    gs = [cv2.cvtColor(i, cv2.COLOR_BGR2GRAY) for i in imgs]
    pa = cv2.goodFeaturesToTrack(
        gs[0], maxCorners=max_pts, qualityLevel=0.01, minDistance=12
    )
    good = np.ones(len(pa), bool)
    pts = [pa]
    for g in gs[1:]:
        pb, ok = track(gs[0], g, pa)
        pts.append(pb)
        good &= ok
    P = np.stack([p[good, 0] for p in pts])
    h, w = gs[0].shape
    edge = [(x, y) for x in np.linspace(0, w - 1, EDGE_N) for y in (0, h - 1)]
    edge += [(x, y) for y in np.linspace(0, h - 1, EDGE_N)[1:-1] for x in (0, w - 1)]
    E = np.repeat(np.array(edge, np.float32)[None], len(imgs), 0)
    return np.concatenate([P, E], 1)


def triangulate(P: np.ndarray) -> np.ndarray:
    """キーの平均位置で三角形を切る。どのキーでも裏返る三角形は捨てる (隙間は周りが埋める)。"""
    tri = Delaunay(P.mean(0)).simplices
    keep = np.ones(len(tri), bool)
    sign0 = None
    for k in range(P.shape[0]):
        a, b, c = P[k][tri[:, 0]], P[k][tri[:, 1]], P[k][tri[:, 2]]
        cross = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (
            c[:, 0] - a[:, 0]
        )
        s = np.sign(cross)
        if sign0 is None:
            sign0 = s
        keep &= s == sign0
    return tri[keep]


# ---- 向きの空間 ----


def pose_simplices(poses: np.ndarray) -> list[list[int]]:
    if np.ptp(poses[:, 1]) < 1e-6:
        order = np.argsort(poses[:, 0])
        return [[int(order[i]), int(order[i + 1])] for i in range(len(order) - 1)]
    return [sorted(map(int, s)) for s in Delaunay(poses).simplices]


# ---- main ----


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--max-yaw", type=float, default=60)
    ap.add_argument("--step", type=float, default=5, help="yaw のキーの間隔 (度)")
    args = ap.parse_args()

    L = load_json(OUT / "layers.json")
    src = load_json(OUT / "sources.json")
    origs = {f["id"]: f["orig"] for c in src["clips"] for f in c["frames"]}
    recs = [
        r
        for r in L["frames"].values()
        if abs(r["pose"][0]) <= args.max_yaw + 1e-6
        and abs(r["pose"][0] / args.step - round(r["pose"][0] / args.step)) < 1e-6
    ]
    recs.sort(key=lambda r: (r["pose"][1], r["pose"][0]))
    dest = OUT / "bundle"
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    find_ponytail = load_ponytail_finder()

    keys = []
    for i, r in enumerate(recs):
        lay = OUT / "layers" / r["id"].replace("/", "_")
        kd = dest / f"k{i:02d}"
        kd.mkdir()
        shutil.copy(lay / "base.jpg", kd / "base.jpg")
        key = {"id": r["id"], "pose": r["pose"], "base": f"k{i:02d}/base.jpg"}

        # 瞳: 左右を別の画像にする (まばたきを片目ずつ)
        eyes = []
        if "pupils" in r:
            pim = cv2.imread(str(lay / "pupils.png"), cv2.IMREAD_UNCHANGED)
            px, py, _, _ = r["pupils"]["rect"]
            full = np.zeros((L["size"], L["size"], 4), np.uint8)
            full[py : py + pim.shape[0], px : px + pim.shape[1]] = pim
            for e, eye in enumerate(r["eyes"]):
                if eye is None:
                    eyes.append(None)
                    continue
                x, y, w, h = eye["rect"]
                m = np.zeros(full.shape[:2], np.uint8)
                m[max(y - 6, 0) : y + h + 6, max(x - 6, 0) : x + w + 6] = 1
                cr = crop_rgba(full[..., :3], full[..., 3] * m)
                name = f"k{i:02d}/eye{e}.png"
                cv2.imwrite(str(dest / name), cr[0])
                eyes.append(
                    {
                        "src": name,
                        "rect": cr[1],
                        "center": eye["center"],
                        "w": eye["w"],
                        "h": eye["h"],
                    }
                )
        key["eyes"] = eyes
        if "glasses" in r:
            shutil.copy(lay / "glasses.png", kd / "glasses.png")
            key["glasses"] = {
                "src": f"k{i:02d}/glasses.png",
                "rect": r["glasses"]["rect"],
            }
        key["mouth"] = r["mouth"]

        # 線の色: 元の絵の暗い画素の中央値。閉じた目・口を描くのに使う
        o = read(origs[r["id"]])
        dark = o[cv2.cvtColor(o, cv2.COLOR_BGR2GRAY) < 60]
        b, g, rr = np.median(dark, 0) if len(dark) else (40, 30, 30)
        key["line_color"] = [int(rr), int(g), int(b)]

        # おさげ: 005 と同じ見つけ方。マスクは σ12 でぼけているので 1/4 で持つ
        base = cv2.imread(str(kd / "base.jpg"))
        pt, mask = find_ponytail(base)
        if pt:
            small = cv2.resize(
                mask, None, fx=0.25, fy=0.25, interpolation=cv2.INTER_AREA
            )
            cv2.imwrite(str(kd / "ponytail.png"), small)
            key["ponytail"] = {**pt, "mask": f"k{i:02d}/ponytail.png"}
        keys.append(key)

    poses = np.array([k["pose"] for k in keys], np.float64)
    simplices = []
    for s in pose_simplices(poses):
        # 対応点は眼鏡・瞳のある元の絵で取る (角が多い)
        imgs = [read(origs[keys[k]["id"]]) for k in s]
        P = correspond(imgs)
        tris = triangulate(P)
        simplices.append(
            {
                "keys": s,
                "points": [np.round(p, 1).flatten().tolist() for p in P],
                "tris": tris.flatten().tolist(),
            }
        )
        print(
            f"simplex {[keys[k]['pose'] for k in s]}: {P.shape[1]} points, {len(tris)} tris"
        )

    save_json(
        dest / "manifest.json",
        {
            "version": 1,
            "size": L["size"],
            "keys": keys,
            "simplices": simplices,
        },
        indent=None,
    )
    print(f"{len(keys)} keys, {len(simplices)} simplices -> {dest}")


if __name__ == "__main__":
    main()
