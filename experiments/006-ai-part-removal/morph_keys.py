# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["numpy", "opencv-python"]
# ///
"""AI で部品を消したキーフレーム (下の層) を、回転動画の対応を使ってモーフィングでつなぐ。

- キーは 20° おき (0, ±20, ±40, ±60°)。キーの間の対応点は、元の動画のフレームを 1 枚ずつ (5° ずつ) LK で追ってつなぐ。
  20° 離れたキーどうしを直接追うより外れにくい
- 求めた対応 (点 + Delaunay) で、元のキーフレームと下の層の両方を同じように変形して混ぜる。
  元のキーフレームの方は比較用 (20° おきのモーフィングそのものの粗さ)。差は、下の層が角度間で揃っているかを表す
- 下の層 = 元のフレームに、眼鏡と目を消した編集と、おさげを消した編集を重ねたもの (どちらもマスクの近くだけ差し替えた絵)

例:
  uv run experiments/006-ai-part-removal/morph_keys.py imgs/yokko-orbit.mp4
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "002-orbit-correspondence"))
from morph import delaunay, interp_sparse, load_frames, warp_triangles  # noqa: E402

LOOP = 72
# yaw の小さい順。動画はフレームが進むと画面の左を向く (yaw -)
KEYS = [12, 8, 4, 0, 68, 64, 60]
THRESH = 12.0  # 食い違いとみなす Lab の色差


def yaw_of(f: int) -> float:
    return -((f + LOOP // 2) % LOOP - LOOP // 2) * 360 / LOOP


def track(frames: list[np.ndarray], path: list[int]) -> tuple[np.ndarray, np.ndarray]:
    """path の先頭のフレームで取った特徴点を、フレームを 1 枚ずつ追って最後のフレームまで運ぶ。"""
    gray = [cv2.cvtColor(frames[i], cv2.COLOR_BGR2GRAY) for i in path]
    p0 = cv2.goodFeaturesToTrack(
        gray[0], maxCorners=1000, qualityLevel=0.01, minDistance=10
    )
    p = p0.copy()
    alive = np.ones(len(p0), bool)
    lk = dict(winSize=(31, 31), maxLevel=4)
    for ga, gb in zip(gray, gray[1:]):
        q, st, _ = cv2.calcOpticalFlowPyrLK(ga, gb, p, None, **lk)
        r, st2, _ = cv2.calcOpticalFlowPyrLK(gb, ga, q, None, **lk)
        alive &= (
            (st[:, 0] == 1)
            & (st2[:, 0] == 1)
            & (np.linalg.norm(p - r, axis=2)[:, 0] < 1.0)
        )
        p = q
    pa, pb = p0[alive, 0], p[alive, 0]
    h, w = gray[0].shape
    edge = [(x, y) for x in np.linspace(0, w - 1, 9) for y in (0, h - 1)]
    edge += [(x, y) for y in np.linspace(0, h - 1, 9)[1:-1] for x in (0, w - 1)]
    edge = np.array(edge, np.float32)
    return np.vstack([pa, edge]), np.vstack([pb, edge])


def frame_path(fa: int, fb: int) -> list[int]:
    """fa から fb へ、yaw が単調に変わるようにフレーム番号をたどる。"""
    step = 1 if (fb - fa) % LOOP < LOOP // 2 else -1
    path = [fa]
    while path[-1] != fb:
        path.append((path[-1] + step) % LOOP)
    return path


def under_layer(parts: Path, orig: np.ndarray, f: int) -> np.ndarray:
    out = orig.copy()
    for name in ("eyes-glasses", "ponytail"):
        u = cv2.imread(str(parts / f"f{f:02d}" / f"{name}-f{f:02d}-under.png"))
        changed = np.any(u != orig, axis=2)
        out[changed] = u[changed]
    return out


def delta_e(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    la = cv2.cvtColor(a.astype(np.float32) / 255, cv2.COLOR_BGR2Lab)
    lb = cv2.cvtColor(b.astype(np.float32) / 255, cv2.COLOR_BGR2Lab)
    return np.linalg.norm(la - lb, axis=2)


def residual(oa, ob, ua, ub, pa, pb, tris) -> tuple[dict, np.ndarray]:
    """キー A をキー B の形まで変形して B と比べる。

    元のキーどうしの食い違いは、対応 (点と三角形) の粗さによるもの。
    下の層どうしの食い違いがそれを超える所は、AI が角度ごとに違う絵を描いた所 (モーフィングで二重に見える)。
    """
    ro = delta_e(warp_triangles(oa, pa, pb, tris), ob)
    ru = delta_e(warp_triangles(ua, pa, pb, tris), ub)
    extra = np.clip(ru - ro, 0, None) > THRESH
    rec = {
        "orig_pct": round(float((ro > THRESH).mean() * 100), 2),
        "under_pct": round(float((ru > THRESH).mean() * 100), 2),
        "extra_pct": round(float(extra.mean() * 100), 2),
    }
    view = ub.copy()
    view[(ro > THRESH) & ~extra] = (255, 160, 0)  # 対応の粗さ: 水色
    view[extra] = (0, 0, 255)  # AI 由来: 赤
    return rec, view


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("video")
    ap.add_argument("--parts", default=str(HERE / "out" / "keys-parts"))
    ap.add_argument(
        "--steps", type=int, default=20, help="キーの間を何分割するか (20 で 1° ずつ)"
    )
    ap.add_argument("-o", "--out", default=str(HERE / "out" / "morph"))
    args = ap.parse_args()

    frames = load_frames(Path(args.video))
    parts = Path(args.parts)
    out = Path(args.out)
    for d in ("orig", "under", "truth"):
        (out / d).mkdir(parents=True, exist_ok=True)

    items = []
    segments = []
    views = []
    idx = 0
    for fa, fb in zip(KEYS, KEYS[1:]):
        path = frame_path(fa, fb)
        pa, pb = track(frames, path)
        tris = delaunay((pa + pb) / 2, frames[fa].shape[1], frames[fa].shape[0])
        oa, ob = frames[fa], frames[fb]
        ua, ub = under_layer(parts, oa, fa), under_layer(parts, ob, fb)
        rec, view = residual(oa, ob, ua, ub, pa, pb, tris)
        segments.append({"yaw": [yaw_of(fa), yaw_of(fb)], **rec})
        views.append(cv2.resize(view, (384, 384), interpolation=cv2.INTER_AREA))
        last = fb == KEYS[-1]
        for s in range(args.steps + (1 if last else 0)):
            t = s / args.steps
            if t == 0:
                o, u = oa, ua
            elif t == 1:
                o, u = ob, ub
            else:
                o = interp_sparse(oa, ob, pa, pb, tris, t)
                u = interp_sparse(ua, ub, pa, pb, tris, t)
            # 比較用: その角度に一番近い元の動画のフレーム (5° おき)
            truth = frames[path[round(t * (len(path) - 1))]]
            for d, img in (("orig", o), ("under", u), ("truth", truth)):
                cv2.imwrite(
                    str(out / d / f"{idx:04d}.jpg"), img, [cv2.IMWRITE_JPEG_QUALITY, 90]
                )
            yaw = yaw_of(fa) + (yaw_of(fb) - yaw_of(fa)) * t
            items.append({"yaw": round(yaw, 2), "frames": [fa, fb], "t": round(t, 3)})
            idx += 1
        print(
            f"frames {fa:2d} -> {fb:2d}  yaw {yaw_of(fa):+.0f} -> {yaw_of(fb):+.0f}  点 {len(pa)}  {rec}"
        )

    (out / "manifest.json").write_text(
        json.dumps(
            {"steps": args.steps, "segments": segments, "items": items}, indent=1
        )
    )
    half = len(views) // 2
    cv2.imwrite(
        str(out / "residual.jpg"),
        np.vstack([np.hstack(views[:half]), np.hstack(views[half:])]),
    )
    print(f"{idx} 枚 -> {out}")


if __name__ == "__main__":
    main()
