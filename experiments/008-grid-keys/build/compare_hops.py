# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["numpy", "opencv-python", "scipy"]
# ///
"""隣り合うマスの対応点を、直接 LK で 1 歩 / つなぐ動画のフレームを 2 つおきにたどる、の 2 通りで取り、残る点の数と往復の誤差 (p90, px) を比べる。

    uv run experiments/008-grid-keys/build/compare_hops.py
"""
import sys, glob, subprocess, tempfile
from pathlib import Path
import cv2, numpy as np
EXP = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(EXP.parent / "007-face-driven-avatar/build"))
from bundle import spread_corners, track
ORB = EXP.parent / "007-face-driven-avatar/out/frames/orbit"
def cell(p, y):
    return f"{ORB}/{round(-y/5)%72:04d}.png" if p == 0 else f"{EXP}/out/cells/orig/p{p:+03d}_y{y:+03d}.png"
def chain(seq):
    G = [cv2.cvtColor(x, cv2.COLOR_BGR2GRAY) for x in seq]
    pa = spread_corners(G[0], 300); p = pa; good = np.ones(len(pa), bool)
    for a, b in zip(G, G[1:]): p, ok = track(a, b, p); good &= ok
    q = p
    for a, b in zip(G[::-1], G[-2::-1]): q, ok = track(a, b, q); good &= ok
    err = np.linalg.norm(q[:,0]-pa[:,0], axis=1)[good]
    return f"{good.sum():3d}/{len(pa)} err p90 {np.percentile(err,90):.2f}"
for y in (-30, -15, 0, 15, 30):
    for p0, p1 in ((0,10),(10,20),(0,-10),(-10,-20)):
        a, b = cv2.imread(cell(p0,y)), cv2.imread(cell(p1,y))
        line = f"y{y:+03d} {p0:+03d}->{p1:+03d}  direct {chain([a,b])}"
        v = sorted(glob.glob(f"{EXP}/out/videos/*-br-y{y:+03d}-p{p0:+03d}-p{p1:+03d}.mp4"))
        if v:
            d = tempfile.mkdtemp()
            subprocess.run(["ffmpeg","-v","error","-i",v[-1],"-vf","scale=768:768:flags=lanczos",f"{d}/%04d.png"],check=True)
            fr = sorted(glob.glob(f"{d}/*.png"))
            line += f"   video {chain([a]+[cv2.imread(f) for f in fr[1:-1:2]]+[b])}"
        print(line)
