# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["numpy", "opencv-python"]
# ///
"""見上げ 10° の段の左側のキーを、横向きの絵から回した回転動画のフレームに入れ替える。

009 の上下の段は、正面の絵 1 枚から回した。正面では耳がほとんど見えず、段ごとに違う耳が描かれる。
ここでは 007 の「yaw -30 から見上げる動画」(tilt-up-30) の 18 番を元の絵にして回す (009 の gen_orbit.py)。
i 番のフレームは yaw = -30 - 5i°。

  sheet:   キーのフレームを frames/ に書き (背景が白になるよう明るさを合わせる)、4x4 のシート sheet.png を作る
  sources: 眼鏡を消したシートを ng/ に切り、009 の sources.json の orbit-p+10-left を入れ替えて keys/sources.json を書く

実行の手順は README の「動かし方」。
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2
import numpy as np

EXP = Path(__file__).resolve().parent.parent
REPO = EXP.parent.parent
OUT = EXP / "out/side-seed"
COLS, C, LINE, PAD = 4, 1024, 4, 8
SIZE, TURN = 768, 72
SEED_YAW, TILT_FRAME = -30, 18
YAWS = [-30, -35, -40, -45, -50, -55, -60, -65, -70, -25, -20, -15, -10, -5]
WHITE = 254.0


def rel(p: Path) -> str:
    return str(p.resolve().relative_to(REPO))


def name(yaw: int) -> str:
    return f"{(SEED_YAW - yaw) // 5 % TURN:04d}"


def cmd_sheet(_) -> None:
    video = sorted(OUT.glob("*-orbit-side-p+10.mp4"))[-1]
    cap, fr = cv2.VideoCapture(str(video)), []
    while True:
        ok, x = cap.read()
        if not ok:
            break
        fr.append(cv2.resize(x, (SIZE, SIZE), interpolation=cv2.INTER_LANCZOS4))
    (OUT / "frames").mkdir(exist_ok=True)
    sheet = np.full((COLS * C, COLS * C, 3), 255, np.uint8)
    for j, yaw in enumerate(YAWS):
        img = fr[int(name(yaw))].astype(np.float32)
        bg = np.median(img[10:60, 10:60].reshape(-1, 3), axis=0)
        img = (img * (WHITE / bg)).clip(0, 255).round().astype(np.uint8)
        cv2.imwrite(str(OUT / "frames" / f"{name(yaw)}.png"), img)
        r, c = divmod(j, COLS)
        sheet[r * C : (r + 1) * C, c * C : (c + 1) * C] = cv2.resize(
            img, (C, C), interpolation=cv2.INTER_CUBIC
        )
    for k in range(1, COLS):
        cv2.line(sheet, (k * C, 0), (k * C, COLS * C), (200, 200, 200), LINE)
        cv2.line(sheet, (0, k * C), (COLS * C, k * C), (200, 200, 200), LINE)
    cv2.imwrite(str(OUT / "sheet.png"), sheet)


def cmd_sources(a) -> None:
    sheet = cv2.imread(a.sheet)
    (OUT / "ng").mkdir(exist_ok=True)
    s = sheet.shape[0] / COLS
    rec = {}
    for j, yaw in enumerate(YAWS):
        r, c = divmod(j, COLS)
        cell = sheet[round(r * s) : round((r + 1) * s), round(c * s) : round((c + 1) * s)]
        cell = cv2.resize(cell, (SIZE, SIZE), interpolation=cv2.INTER_AREA)
        cell = cv2.copyMakeBorder(
            cell[PAD:-PAD, PAD:-PAD], PAD, PAD, PAD, PAD, cv2.BORDER_REPLICATE
        )
        n = name(yaw)
        cv2.imwrite(str(OUT / "ng" / f"{n}.png"), cell)
        orig = cv2.imread(str(OUT / "frames" / f"{n}.png"))
        print(yaw, n, f"MAE={np.abs(cell.astype(int) - orig.astype(int)).mean():.1f}")
        rec[yaw] = {
            "id": f"side-p+10/{n}",
            "orig": rel(OUT / "frames" / f"{n}.png"),
            "ng": rel(OUT / "ng" / f"{n}.png"),
            "pose": [float(yaw), 10.0],
            "key": True,
        }
    src = json.loads(
        (REPO / "experiments/009-dense-flow/out/orbit-keys/sources.json").read_text()
    )
    src7 = json.loads(
        (REPO / "experiments/007-face-driven-avatar/out/sources.json").read_text()
    )
    tilt = next(c for c in src7["clips"] if c["name"] == "tilt-up-30")
    tf = [
        {**f, "key": False}
        for f in tilt["frames"]
        if int(f["id"].split("/")[1]) <= TILT_FRAME
    ]
    out = []
    for c in src["clips"]:
        if c["name"] != "orbit-p+10-left":
            out.append(c)
            continue
        out.append({"name": "tilt-up-30", "seed": "orbit/0006", "frames": tf})
        side = [rec[y] for y in YAWS if y <= SEED_YAW]
        out.append({"name": "side-p+10-out", "seed": tf[-1]["id"], "frames": side})
        out.append(
            {
                "name": "side-p+10-in",
                "seed": side[0]["id"],
                "frames": [rec[y] for y in YAWS if y > SEED_YAW],
            }
        )
    (OUT / "keys").mkdir(exist_ok=True)
    (OUT / "keys/sources.json").write_text(
        json.dumps({**src, "clips": out}, ensure_ascii=False, indent=1)
    )


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("sheet")
    sub.add_parser("sources").add_argument("--sheet", required=True)
    a = ap.parse_args()
    {"sheet": cmd_sheet, "sources": cmd_sources}[a.cmd](a)


if __name__ == "__main__":
    main()
