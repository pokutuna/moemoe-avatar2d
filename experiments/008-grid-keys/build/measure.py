# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy", "opencv-python"]
# ///
"""生成したシートをマスに切り、中段が入力からどれだけずれたか、マスごとの頭の大きさを測る。

    uv run build/measure.py out/gen/xxx.jpg --yaws=-30,0,30 --rows 3
"""

import argparse
from pathlib import Path

import cv2
import numpy as np

REPO = Path(__file__).resolve().parents[3]
ORBIT = REPO / "experiments/007-face-driven-avatar/out/frames/orbit"


def cells(sheet: np.ndarray, rows: int, cols: int, size: int = 768):
    h, w = sheet.shape[:2]
    out = {}
    for r in range(rows):
        for c in range(cols):
            y0, y1 = round(r * h / rows), round((r + 1) * h / rows)
            x0, x1 = round(c * w / cols), round((c + 1) * w / cols)
            out[r, c] = clean_border(
                cv2.resize(sheet[y0:y1, x0:x1], (size, size), interpolation=cv2.INTER_AREA)
            )
    return out


def clean_border(im: np.ndarray, band: int = 6) -> np.ndarray:
    """マスの境の灰色の線を消す: 縁から band px を、その内側の行・列で置き換える"""
    im = im.copy()
    im[:band] = im[band]
    im[-band:] = im[-band - 1]
    im[:, :band] = im[:, band : band + 1]
    im[:, -band:] = im[:, -band - 1 : -band]
    return im


def head_box(im: np.ndarray):
    """髪と肌 (白でもシャツのピンクでもない画素) の外接矩形。シャツより上だけ"""
    hsv = cv2.cvtColor(im, cv2.COLOR_BGR2HSV)
    nonwhite = (hsv[..., 2] < 200) | (hsv[..., 1] > 40)
    pink = (hsv[..., 0] > 160) | (hsv[..., 0] < 5)
    pink &= hsv[..., 1] > 60
    m = nonwhite & ~pink
    ys, xs = np.nonzero(m[: int(im.shape[0] * 0.62)])
    return int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())


def ecc_affine(a: np.ndarray, b: np.ndarray):
    ga = cv2.GaussianBlur(cv2.cvtColor(a, cv2.COLOR_BGR2GRAY), (0, 0), 2).astype(np.float32)
    gb = cv2.GaussianBlur(cv2.cvtColor(b, cv2.COLOR_BGR2GRAY), (0, 0), 2).astype(np.float32)
    M = np.eye(2, 3, dtype=np.float32)
    try:
        _, M = cv2.findTransformECC(ga, gb, M, cv2.MOTION_AFFINE,
                                    (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 200, 1e-6), None, 5)
    except cv2.error:
        pass
    return M


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("sheet")
    ap.add_argument("--yaws", default="-30,0,30")
    ap.add_argument("--rows", type=int, default=3)
    a = ap.parse_args()
    yaws = [float(v) for v in a.yaws.split(",")]
    sheet = cv2.imread(a.sheet)
    C = cells(sheet, a.rows, len(yaws))
    mid = a.rows // 2
    print("中段の入力とのずれ (affine: 拡大率, 平行移動 px / 768, 差の平均)")
    for c, y in enumerate(yaws):
        src = cv2.imread(str(ORBIT / f"{round(-y / 5) % 72:04d}.png"))
        M = ecc_affine(src, C[mid, c])
        s = np.sqrt(abs(np.linalg.det(M[:, :2])))
        mae = np.abs(C[mid, c].astype(int) - src.astype(int)).mean()
        print(f"  yaw {y:+.0f}: scale {s:.3f} shift ({M[0,2]:+.1f},{M[1,2]:+.1f}) mae {mae:.1f}")
    print("頭の外接矩形 (x0,y0,x1,y1) 幅")
    for r in range(a.rows):
        row = []
        for c in range(len(yaws)):
            x0, y0, x1, y1 = head_box(C[r, c])
            row.append(f"({x0:3d},{y0:3d},{x1:3d}) w{x1 - x0:3d}")
        print("  " + "  ".join(row))
    src_row = [head_box(cv2.imread(str(ORBIT / f"{round(-y / 5) % 72:04d}.png"))) for y in yaws]
    print("  入力: " + "  ".join(f"({b[0]:3d},{b[1]:3d},{b[2]:3d}) w{b[2] - b[0]:3d}" for b in src_row))


if __name__ == "__main__":
    main()
