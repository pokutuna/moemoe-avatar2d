"""ビルドの各段で共有する入出力と小さな画像処理。"""

from __future__ import annotations

import json
import os
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
# 出力先。キャラや服ごとに分けるときは AVATAR_OUT=out/<名前> のように実験のディレクトリからの相対で指定する
OUT = EXP / os.environ.get("AVATAR_OUT", "out")
REPO = EXP.parent.parent
DARK = 90  # これより暗い画素を線とみなす (003, 004 と同じ)


def load_json(path: Path) -> dict:
    return json.loads(Path(path).read_text())


def save_json(path: Path, data, indent: int | None = 1) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=indent))


def read(path: str | Path) -> np.ndarray:
    p = Path(path)
    if not p.is_absolute():
        p = REPO / p
    img = cv2.imread(str(p), cv2.IMREAD_COLOR)
    if img is None:
        raise FileNotFoundError(p)
    return img


def gray(img: np.ndarray) -> np.ndarray:
    return cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)


def dark_mask(img: np.ndarray, thr: int = DARK) -> np.ndarray:
    return (gray(img) < thr).astype(np.uint8)


def disk(d: int) -> np.ndarray:
    return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (d, d))


def align_to(ref: np.ndarray, img: np.ndarray) -> tuple[np.ndarray, list[float]]:
    """img を ref に平行移動で合わせる (ECC)。編集した動画は 0〜2px ずれることがある (006)。"""
    a = cv2.resize(gray(ref), None, fx=0.5, fy=0.5).astype(np.float32)
    b = cv2.resize(gray(img), None, fx=0.5, fy=0.5).astype(np.float32)
    warp = np.eye(2, 3, dtype=np.float32)
    try:
        _, warp = cv2.findTransformECC(
            a,
            b,
            warp,
            cv2.MOTION_TRANSLATION,
            (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 100, 1e-5),
            None,
            5,
        )
    except cv2.error:
        return img, [0.0, 0.0]
    warp[:, 2] *= 2
    h, w = img.shape[:2]
    out = cv2.warpAffine(
        img,
        warp,
        (w, h),
        flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP,
        borderMode=cv2.BORDER_REPLICATE,
    )
    return out, [round(float(warp[0, 2]), 2), round(float(warp[1, 2]), 2)]


def crop_rgba(rgb: np.ndarray, alpha: np.ndarray, pad: int = 2):
    """alpha が 0 でない範囲だけを RGBA で切り出す。戻り値は (画像, [x, y, w, h]) か None。"""
    ys, xs = np.nonzero(alpha > 0)
    if len(xs) == 0:
        return None
    h, w = alpha.shape
    x0, x1 = max(xs.min() - pad, 0), min(xs.max() + pad + 1, w)
    y0, y1 = max(ys.min() - pad, 0), min(ys.max() + pad + 1, h)
    rgba = np.dstack([rgb[y0:y1, x0:x1], alpha[y0:y1, x0:x1]])
    return rgba, [int(x0), int(y0), int(x1 - x0), int(y1 - y0)]
