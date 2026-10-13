# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["numpy", "opencv-python"]
# ///
"""「眼鏡だけ」を描かせた絵を、元の絵の眼鏡に重ねて眼鏡の部品 (RGBA) を作る。

差分で切った眼鏡は、枠が目や髪の線と重なる所で欠ける。そこでモデルに眼鏡だけを描かせ、
差分で切った眼鏡 (diff_parts.py の glasses-*-part.png の alpha) を目印に ECC で位置を合わせる。

- alpha: 白地の線画なので、暗さをそのまま不透明度にする
- 位置合わせ: 両方の線をぼかした画像どうしで、アフィン変換を ECC で求める
- 合ったかどうか: 合わせた後の線と、差分で切った線の重なり (IoU) で測る

例:
  uv run experiments/006-ai-part-removal/fit_glasses.py experiments/006-ai-part-removal/out/keys/f04.png \\
      experiments/006-ai-part-removal/out/keys-edits/*-006-glasses-only-f04.png \\
      experiments/006-ai-part-removal/out/keys-parts/f04/glasses-f04-part.png -o out/glasses/f04
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2
import numpy as np


def line_alpha(img: np.ndarray) -> np.ndarray:
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).astype(np.float32)
    return np.clip((235 - g) / (235 - 60), 0, 1)


def ecc(template: np.ndarray, moving: np.ndarray) -> np.ndarray | None:
    t = cv2.GaussianBlur(template, (0, 0), 4)
    m = cv2.GaussianBlur(moving, (0, 0), 4)
    warp = np.eye(2, 3, dtype=np.float32)
    crit = (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 300, 1e-6)
    try:
        _, warp = cv2.findTransformECC(t, m, warp, cv2.MOTION_AFFINE, crit, None, 5)
    except cv2.error:
        return None
    return warp


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("orig")
    ap.add_argument("glasses_only")
    ap.add_argument("diff_part", help="diff_parts.py が出した眼鏡の部品 (RGBA)")
    ap.add_argument("-o", "--out", required=True)
    args = ap.parse_args()

    orig = cv2.imread(args.orig)
    h, w = orig.shape[:2]
    only = cv2.resize(
        cv2.imread(args.glasses_only), (w, h), interpolation=cv2.INTER_AREA
    )
    ref = cv2.imread(args.diff_part, cv2.IMREAD_UNCHANGED)
    # 差分で切った部品のうち、線 (暗い所) だけを目印にする
    ref_a = (ref[..., 3] / 255.0 * line_alpha(ref[..., :3])).astype(np.float32)
    a = line_alpha(only)

    warp = ecc(ref_a, a)
    rec: dict = {"name": Path(args.out).name, "ecc": warp is not None}
    if warp is None:
        warp = np.eye(2, 3, dtype=np.float32)
    fit = cv2.warpAffine(a, warp, (w, h), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP)

    def iou(x: np.ndarray, y: np.ndarray) -> float:
        x, y = x > 0.5, y > 0.5
        return round(float((x & y).sum() / max((x | y).sum(), 1)), 3)

    # 線の太さ 1〜2px のずれで IoU は大きく落ちるので、片方を 2px 太らせた重なりも出す
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    rec |= {
        "iou_before": iou(a, ref_a),
        "iou_after": iou(fit, ref_a),
        "covered": round(
            float(
                ((cv2.dilate(fit, k) > 0.5) & (ref_a > 0.5)).sum()
                / max((ref_a > 0.5).sum(), 1)
            ),
            3,
        ),  # 差分の線のうち、合わせた眼鏡が覆う割合
        "extra": round(
            float(
                ((fit > 0.5) & ~(cv2.dilate(ref_a, k) > 0.5)).sum()
                / max((fit > 0.5).sum(), 1)
            ),
            3,
        ),  # 合わせた眼鏡のうち、差分の線から外れる割合 (欠けを埋めた所 + 形の違い)
        "scale": [round(float(warp[0, 0]), 3), round(float(warp[1, 1]), 3)],
        "shift": [round(float(warp[0, 2]), 1), round(float(warp[1, 2]), 1)],
    }

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    part = np.zeros((h, w, 4), np.uint8)
    part[..., :3] = 20
    part[..., 3] = (fit * 255).astype(np.uint8)
    cv2.imwrite(str(out / "glasses-part.png"), part)
    view = orig.copy()
    view[ref_a > 0.5] = (255, 160, 0)  # 差分で切った眼鏡: 水色
    view[fit > 0.5] = (0, 0, 230)  # 合わせた眼鏡: 赤
    view[(fit > 0.5) & (ref_a > 0.5)] = (0, 160, 0)  # 両方: 緑
    cv2.imwrite(str(out / "overlay.png"), view)
    (out / "fit.json").write_text(json.dumps(rec, indent=1))
    print(json.dumps(rec))


if __name__ == "__main__":
    main()
