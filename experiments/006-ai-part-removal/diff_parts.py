# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["numpy", "opencv-python"]
# ///
"""画像編集モデルで部品を消した絵と元の絵の差から、部品のマスク・部品の RGBA・下の層を作る。

1. 編集後の絵を元の絵に位置合わせする (ECC, アフィン)。モデルが全体を少しずらすことがあるため
2. Lab の色差がしきい値を超える画素を「変わった所」とし、小さいかたまりを捨てて部品のマスクにする
3. マスクの外で変わった量 (はみ出した変化) を測る。「他は変えない」がどれだけ守られたか
4. 部品 = 元の絵の画素をマスクで切り出した RGBA。下の層 = マスクを太らせた内側だけ編集後の画素、外は元の絵

例:
  uv run experiments/006-ai-part-removal/diff_parts.py experiments/006-ai-part-removal/out/input-1024.png \\
      experiments/006-ai-part-removal/out/edits/*-006-glasses-qwen3.png
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
THRESH = 12.0  # Lab の色差 (ΔE76) のしきい値
MIN_AREA = (
    150  # これより小さい変化のかたまりは部品とみなさない (はみ出した変化として数える)
)
GROW = 6  # 下の層で編集後の画素を使う範囲を、マスクから太らせる量 (px)


def align(src: np.ndarray, dst: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """src を dst に合わせるアフィン変換を ECC で求め、変換した src と行列を返す。"""
    g1 = cv2.GaussianBlur(cv2.cvtColor(dst, cv2.COLOR_BGR2GRAY), (0, 0), 2).astype(
        np.float32
    )
    g2 = cv2.GaussianBlur(cv2.cvtColor(src, cv2.COLOR_BGR2GRAY), (0, 0), 2).astype(
        np.float32
    )
    warp = np.eye(2, 3, dtype=np.float32)
    crit = (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 200, 1e-6)
    try:
        _, warp = cv2.findTransformECC(g1, g2, warp, cv2.MOTION_AFFINE, crit, None, 5)
    except cv2.error:
        pass
    h, w = dst.shape[:2]
    out = cv2.warpAffine(
        src,
        warp,
        (w, h),
        flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP,
        borderMode=cv2.BORDER_REPLICATE,
    )
    return out, warp


def delta_e(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    la = cv2.cvtColor(a.astype(np.float32) / 255, cv2.COLOR_BGR2Lab)
    lb = cv2.cvtColor(b.astype(np.float32) / 255, cv2.COLOR_BGR2Lab)
    return np.linalg.norm(la - lb, axis=2)


def refine(orig: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """差分のマスクを部品の形に寄せる。

    - 部品の線が下の層の線と重なる所 (眼鏡の枠と髪の線の交点など) は差分に出ず、部品が欠ける。
      マスクのすぐ近くにある元の絵の線 (暗い画素) を足して埋める
    - モデルが下の層の線を描き直した所 (肩の線の位置が変わった等) は、元の絵で白い背景なのに差分に入る。
      元の絵で白い画素は除く
    - 残ったかたまりのうち、一番大きいものの 1 割に満たないものは捨てる
    """
    lab = cv2.cvtColor(orig.astype(np.float32) / 255, cv2.COLOR_BGR2Lab)
    light, chroma = lab[..., 0], np.hypot(lab[..., 1], lab[..., 2])
    white = (light > 96) & (chroma < 5)
    dark = light < 35
    near = cv2.dilate(mask, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (11, 11))) > 0
    m = ((mask > 0) | (near & dark)) & ~white
    n, lab_, st, _ = cv2.connectedComponentsWithStats(
        m.astype(np.uint8), connectivity=8
    )
    if n <= 1:
        return np.zeros_like(mask)
    big = st[1:, 4].max()
    out = np.zeros_like(mask)
    for i in range(1, n):
        if st[i, 4] >= 0.1 * big:
            out[lab_ == i] = 255
    return out


def run(orig: np.ndarray, edit: np.ndarray, out: Path, name: str) -> dict:
    if edit.shape != orig.shape:
        edit = cv2.resize(edit, orig.shape[1::-1], interpolation=cv2.INTER_AREA)
    edit, warp = align(edit, orig)
    de = delta_e(orig, edit)
    changed = de > THRESH
    # 線の縁の 1px のずれを拾わないように少し開く
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    opened = cv2.morphologyEx(changed.astype(np.uint8), cv2.MORPH_OPEN, k)
    n, lab, st, _ = cv2.connectedComponentsWithStats(opened, connectivity=8)
    mask = np.zeros(orig.shape[:2], np.uint8)
    for i in range(1, n):
        if st[i, 4] >= MIN_AREA:
            mask[lab == i] = 255
    mask = cv2.morphologyEx(
        mask, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))
    )
    grown = cv2.dilate(
        mask, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * GROW + 1, 2 * GROW + 1))
    )

    part_mask = refine(orig, mask)
    outside = grown == 0
    stray = changed & outside
    rec = {
        "name": name,
        "shift_px": [round(float(warp[0, 2]), 2), round(float(warp[1, 2]), 2)],
        "scale": [round(float(warp[0, 0]), 4), round(float(warp[1, 1]), 4)],
        "mask_px": int((mask > 0).sum()),
        "part_px": int((part_mask > 0).sum()),
        "stray_px": int(stray.sum()),  # マスクの外で変わった画素
        "mean_de_outside": round(float(de[outside].mean()), 2),
        "p99_de_outside": round(float(np.percentile(de[outside], 99)), 2),
    }

    out.mkdir(parents=True, exist_ok=True)
    part = np.dstack([orig, part_mask])
    under = orig.copy()
    a = cv2.GaussianBlur(grown.astype(np.float32) / 255, (0, 0), 1.5)[..., None]
    under = (edit * a + orig * (1 - a)).astype(np.uint8)
    heat = cv2.applyColorMap(
        np.clip(de * 4, 0, 255).astype(np.uint8), cv2.COLORMAP_INFERNO
    )
    view = orig.copy()
    view[mask > 0] = (0.5 * view[mask > 0] + [0, 0, 127]).astype(np.uint8)
    view[stray] = (255, 0, 0)
    cv2.imwrite(str(out / f"{name}-part.png"), part)
    cv2.imwrite(str(out / f"{name}-under.png"), under)
    cv2.imwrite(str(out / f"{name}-diff.png"), heat)
    cv2.imwrite(str(out / f"{name}-mask.png"), view)
    return rec


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("orig")
    ap.add_argument("edits", nargs="+")
    ap.add_argument("-o", "--out", default=str(HERE / "out" / "parts"))
    args = ap.parse_args()

    orig = cv2.imread(args.orig)
    out = Path(args.out)
    recs = []
    for e in args.edits:
        name = Path(e).stem.split("-006-")[-1]
        rec = run(orig, cv2.imread(e), out, name)
        recs.append(rec)
        print(json.dumps(rec, ensure_ascii=False))
    (out / "summary.json").write_text(json.dumps(recs, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
