# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["numpy", "opencv-python"]
# ///
"""連番画像 (003 の口を消した土台) から瞳を見つけて消し、瞳の位置と大きさを記録する。

瞳は「線より太い黒」として拾う。瞳はメガネの枠と接することがあり、連結成分だけでは枠ごと拾ってしまうため。
線は太さ 15px 前後なので、黒い画素の距離変換 (一番近い黒以外までの距離) が CORE を超える所を瞳の芯とし、
黒を線より大きい円で opening して残ったかたまりのうち、芯に重なるものの凸包を瞳とする。

消すときは、瞳のまわりを肌で埋めてから瞳の外の線 (枠) を元の絵から戻す。瞳と重なっていた枠は
元の絵に無いので切れたままになる。目を開いている間は描いた瞳が覆う。

0 フレーム目で左右の瞳を選び、そこから両方向に、前のフレームの位置に一番近い芯をたどる。
見つからなくなったら (横顔で奥の目が隠れた等) その目はそこから先「見えない」とする。

例:
  uv run experiments/004-orbit-eye-part/extract_eyes.py experiments/003-orbit-mouth-part/out/base
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
DARK = 90
CORE = 9  # 線の半径 (約 7.5) より大きい
MIN_CORE_AREA = 60
MAX_JUMP = 40  # 隣のフレームで瞳が動ける距離 (px)
OPEN = 19  # 線の太さより大きい円
SMOOTH = 2  # 大きさを前後このフレーム数の中央値でならす


def dark_mask(frame: np.ndarray) -> np.ndarray:
    return (cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY) < DARK).astype(np.uint8)


def cores(frame: np.ndarray) -> list[dict]:
    dark = dark_mask(frame)
    d = cv2.distanceTransform(dark, cv2.DIST_L2, 5)
    core = (d > CORE).astype(np.uint8)
    # ハイライトの穴で芯が割れるので、少し閉じてからまとめる
    core = cv2.morphologyEx(core, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    n, lab, st, cen = cv2.connectedComponentsWithStats(core, 8)
    out = []
    for i in range(1, n):
        if st[i][4] >= MIN_CORE_AREA:
            out.append(
                {"center": cen[i], "mask": lab == i, "radius": float(d[lab == i].max())}
            )
    return out


def pupil_mask(frame: np.ndarray, core: dict) -> np.ndarray:
    """線より太い黒のかたまりのうち、芯に重なるものの凸包を瞳とする。

    黒を直径 OPEN の円で opening すると、太さ 15px 前後の線 (メガネの枠・輪郭) は消え、瞳だけ残る。
    瞳が枠に接していても枠を巻き込まない。ハイライトの穴は凸包で埋まる。
    """
    disk = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (OPEN, OPEN))
    blobs = cv2.morphologyEx(dark_mask(frame), cv2.MORPH_OPEN, disk)
    n, lab = cv2.connectedComponents(blobs, connectivity=8)
    hit = set(np.unique(lab[core["mask"]])) - {0}
    m = np.isin(lab, list(hit)) if hit else core["mask"]
    ys, xs = np.nonzero(m)
    hull = cv2.convexHull(np.stack([xs, ys], 1).astype(np.int32))
    filled = np.zeros(m.shape, np.uint8)
    cv2.fillConvexPoly(filled, hull, 1)
    return filled.astype(bool)


def describe(mask: np.ndarray) -> dict:
    ys, xs = np.nonzero(mask)
    (cx, cy), (w, h), ang = cv2.fitEllipse(np.stack([xs, ys], 1).astype(np.float32))
    # fitEllipse の w, h は回転した軸の長さ。ほぼ縦長の楕円なので、画面の横幅・縦幅として扱う
    if w > h:
        w, h, ang = h, w, ang - 90
    return {
        "center": [round(cx, 1), round(cy, 1)],
        "w": round(w, 1),
        "h": round(h, 1),
        "angle": round(ang, 1),
    }


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("frames", help="連番 PNG のディレクトリ")
    ap.add_argument(
        "--hint",
        default="266,385;490,385",
        help="0 フレーム目の瞳のおおよその位置 (画面左;右)",
    )
    ap.add_argument("-o", "--out", default=str(HERE / "out"))
    args = ap.parse_args()

    paths = sorted(Path(args.frames).glob("*.png"))
    frames = [cv2.imread(str(p)) for p in paths]
    n = len(frames)
    found = [cores(f) for f in frames]
    hints = [np.array(list(map(float, h.split(",")))) for h in args.hint.split(";")]

    # eyes[k][i]: k 番目の目 (0 = 画面左, 1 = 画面右) の i フレーム目の芯
    eyes: list[list[dict | None]] = [[None] * n for _ in hints]
    for k, hint in enumerate(hints):
        start = min(found[0], key=lambda c: np.linalg.norm(c["center"] - hint))
        eyes[k][0] = start
        for step in (1, -1):
            prev = start
            for j in range(1, n // 2 + 1):
                i = (j * step) % n
                if not found[i]:
                    break
                c = min(
                    found[i], key=lambda c: np.linalg.norm(c["center"] - prev["center"])
                )
                if np.linalg.norm(c["center"] - prev["center"]) > MAX_JUMP:
                    break
                eyes[k][i] = c
                prev = c

    out = Path(args.out)
    (out / "base").mkdir(parents=True, exist_ok=True)
    records = []
    for i, f in enumerate(frames):
        remove = np.zeros(f.shape[:2], np.uint8)
        rec = []
        for k in range(len(hints)):
            c = eyes[k][i]
            # 両目が同じ芯を指したら (横顔で片目だけ見える時など) 後の方を捨てる
            if c is not None and any(eyes[j][i] is c for j in range(k)):
                eyes[k][i] = c = None
            if c is None:
                rec.append(None)
                continue
            m = pupil_mask(f, c)
            rec.append(describe(m))
            remove |= m.astype(np.uint8)
        # 縁のアンチエイリアスまで含めて肌で埋める。メガネの枠など瞳の外の黒もいったん埋め
        # (残すと inpaint で穴の中に黒がにじむ)、あとで元の絵から戻す。
        # 瞳と重なっていた枠は元の絵に無いので戻らない (切れ目は描いた瞳が覆う)
        region = cv2.dilate(remove, np.ones((9, 9), np.uint8))
        lines = dark_mask(f) & ~cv2.dilate(remove, np.ones((5, 5), np.uint8))
        keep = (cv2.dilate(lines, np.ones((3, 3), np.uint8)) & region).astype(bool)
        base = f
        if region.any():
            base = cv2.inpaint(f, region * 255, 7, cv2.INPAINT_TELEA)
            base[keep] = f[keep]
        cv2.imwrite(str(out / "base" / f"{i:04d}.png"), base)
        records.append({"frame": i, "eyes": rec})
    # 奥側の目は枠に一部隠れて大きさがばらつくので、大きさだけ前後のフレームの中央値でならす。
    # 測ったままの値は raw に残す
    for k in range(len(hints)):
        for i in range(n):
            e = records[i]["eyes"][k]
            if not e:
                continue
            near = [records[(i + d) % n]["eyes"][k] for d in range(-SMOOTH, SMOOTH + 1)]
            near = [x for x in near if x]
            e["raw"] = {"w": e["w"], "h": e["h"]}
            for key in ("w", "h"):
                e[key] = round(
                    float(np.median([x.get("raw", x)[key] for x in near])), 1
                )
    (out / "eyes.json").write_text(json.dumps({"loop": n, "frames": records}, indent=1))
    for k in range(len(hints)):
        seen = [i for i in range(n) if records[i]["eyes"][k]]
        print(f"目 {k}: {len(seen)} フレーム", seen)


if __name__ == "__main__":
    main()
