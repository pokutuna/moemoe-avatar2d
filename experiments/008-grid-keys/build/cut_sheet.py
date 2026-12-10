# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy", "opencv-python"]
# ///
"""生成したシート (眼鏡あり・なし) をマスに切り、中段に大きさと位置をそろえて 768px のキーの絵にする。

    uv run build/cut_sheet.py --sheet out/gen/A.jpg --sheet-ng out/gen/B.jpg \\
        --yaws=-30,-15,0,15,30 --pitches=20,10,0,-10,-20

画像モデルは中段以外を小さめに描く (5x5 で上下 10° は約 0.95 倍、20° は約 0.9 倍)。
上下を向いても頭の幅はほぼ変わらないので、同じ列の中段 (回転動画の実フレーム) と頭の幅が同じになるよう、
マスの下端 (肩) を軸に拡大し、頭の中心の x を中段に合わせる。眼鏡なしのシートにも同じ変換をかける。

出力: out/cells/{orig,ng}/p<pitch>_y<yaw>.png、out/cells/cells.json (変換の記録)、out/cells/sheet.jpg (確認用)
中段 (pitch 0) は書き出さない (回転動画のフレームをそのまま使う)。
"""

import argparse
import json
from pathlib import Path

import cv2
import numpy as np

from measure import ORBIT, cells, head_box

EXP = Path(__file__).resolve().parent.parent


def name(p: float, y: float) -> str:
    return f"p{p:+03.0f}_y{y:+03.0f}"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sheet", required=True)
    ap.add_argument("--sheet-ng", required=True)
    ap.add_argument("--yaws", default="-30,-15,0,15,30")
    ap.add_argument("--pitches", default="20,10,0,-10,-20", help="上の段から")
    ap.add_argument("-o", "--out", default=str(EXP / "out/cells"))
    a = ap.parse_args()
    yaws = [float(v) for v in a.yaws.split(",")]
    pitches = [float(v) for v in a.pitches.split(",")]
    R, Cn = len(pitches), len(yaws)
    A = cells(cv2.imread(a.sheet), R, Cn)
    N = cells(cv2.imread(a.sheet_ng), R, Cn)
    out = Path(a.out)
    (out / "orig").mkdir(parents=True, exist_ok=True)
    (out / "ng").mkdir(parents=True, exist_ok=True)
    mid = pitches.index(0)
    rec = {}
    thumbs = []
    for r, p in enumerate(pitches):
        row = []
        for c, y in enumerate(yaws):
            src = cv2.imread(str(ORBIT / f"{round(-y / 5) % 72:04d}.png"))
            if r == mid:
                row.append(src)
                continue
            bx = head_box(A[r, c])
            bm = head_box(src)
            s = (bm[2] - bm[0]) / (bx[2] - bx[0])
            ax, ay = (bx[0] + bx[2]) / 2, 767.0
            tx = (bm[0] + bm[2]) / 2 - ax
            M = np.array([[s, 0, (1 - s) * ax + tx], [0, s, (1 - s) * ay]], np.float32)
            warp = lambda im: cv2.warpAffine(  # noqa: E731
                im, M, (768, 768), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE
            )
            o, n = warp(A[r, c]), warp(N[r, c])
            k = name(p, y)
            cv2.imwrite(str(out / "orig" / f"{k}.png"), o)
            cv2.imwrite(str(out / "ng" / f"{k}.png"), n)
            rec[k] = {"pose": [y, p], "scale": round(s, 4), "M": np.round(M, 3).tolist(),
                      "head_before": bx, "head_after": head_box(o), "head_mid": bm}
            row.append(o)
        thumbs.append(np.concatenate([cv2.resize(x, (256, 256), interpolation=cv2.INTER_AREA) for x in row], 1))
    cv2.imwrite(str(out / "sheet.jpg"), np.concatenate(thumbs, 0))
    (out / "cells.json").write_text(json.dumps(rec, indent=1))
    for k, v in rec.items():
        print(k, "scale", v["scale"], "head", v["head_before"], "->", v["head_after"], "mid", v["head_mid"])


if __name__ == "__main__":
    main()
