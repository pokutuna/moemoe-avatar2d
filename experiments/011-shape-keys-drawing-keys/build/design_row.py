# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["numpy", "opencv-python"]
# ///
"""見上げ 10° の段を、設定画を見本に描いた左右の絵から作り直す。

side_row.py は既にある絵 1 枚から左側だけを回した。ここでは見上げ 0° の回転動画のフレームを設定画にして、
見上げ 10° の左右の絵を画像生成で描かせ、それぞれから回転動画を作る。

  design:  設定画のシート design.png (4x4) を作る。1・3 行目が見上げ 0°、2・4 行目が見上げ 10° (6 マスが空)
  cells:   描かせたシートを cells/ に切る
  sheet:   左右の回転動画の外側のフレームを frames/ に書き、眼鏡を消すためのシート sheet.png を作る
  sources: 眼鏡を消したシートを ng/ に切り、side_row.py の sources.json の段の外側を入れ替えて keys/sources.json を書く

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
OUT = EXP / "out/sheet-seed"
COLS, C, LINE, PAD = 4, 1024, 4, 8
SIZE, TURN = 768, 72
WHITE = 254.0
LEFT, RIGHT = (-75, -60, -45, -30), (30, 45, 60, 75)
ORBIT = REPO / "experiments/007-face-driven-avatar/out/frames/orbit"
# 傾ける量の手本にする、既にある見上げ 10° の絵
UP = {
    -30: EXP / "out/side-seed/seed-p+10_y-30.png",
    30: REPO / "experiments/008-grid-keys/out/cells/orig/p+10_y+30.png",
}
# 回転動画の元の絵の yaw。i 番のフレームは yaw = SEED - 5i。
# 使うのは元の絵から真横へ向かう 8 フレームだけ。正面へ戻る側は、元の絵に写っていない所 (反対の耳、髪留め) が変わる
SIDES = {
    "left": (-45, list(range(-45, -81, -5))),
    "right": (45, list(range(45, 81, 5))),
}
# 内側に残すキーの端 (名目の yaw)。外側の先頭と、絵から測った yaw が並ぶ所で切る
INNER_LEFT, INNER_RIGHT = -40, 35
EAR_Y, EAR_X, DARK = (330, 480), {"left": (480, 720), "right": (90, 330)}, 90


def rel(p: Path) -> str:
    return str(p.resolve().relative_to(REPO))


def name(side: str, yaw: int) -> str:
    return f"{side}-{(SIDES[side][0] - yaw) // 5 % TURN:04d}"


def whiten(img: np.ndarray) -> np.ndarray:
    img = cv2.resize(img, (SIZE, SIZE), interpolation=cv2.INTER_LANCZOS4).astype(
        np.float32
    )
    bg = np.median(img[10:60, 10:60].reshape(-1, 3), axis=0)
    return (img * (WHITE / bg)).clip(0, 255).round().astype(np.uint8)


def lay(cells: list[np.ndarray | None]) -> np.ndarray:
    sheet = np.full((COLS * C, COLS * C, 3), 255, np.uint8)
    for j, img in enumerate(cells):
        if img is None:
            continue
        r, c = divmod(j, COLS)
        sheet[r * C : (r + 1) * C, c * C : (c + 1) * C] = cv2.resize(
            img, (C, C), interpolation=cv2.INTER_CUBIC
        )
    for k in range(1, COLS):
        cv2.line(sheet, (k * C, 0), (k * C, COLS * C), (200, 200, 200), LINE)
        cv2.line(sheet, (0, k * C), (COLS * C, k * C), (200, 200, 200), LINE)
    return sheet


def cut(sheet: np.ndarray, j: int) -> np.ndarray:
    s = sheet.shape[0] / COLS
    r, c = divmod(j, COLS)
    x = sheet[round(r * s) : round((r + 1) * s), round(c * s) : round((c + 1) * s)]
    x = cv2.resize(x, (SIZE, SIZE), interpolation=cv2.INTER_AREA)
    return cv2.copyMakeBorder(
        x[PAD:-PAD, PAD:-PAD], PAD, PAD, PAD, PAD, cv2.BORDER_REPLICATE
    )


def cmd_design(_) -> None:
    cells = []
    for yaws in (LEFT, RIGHT):
        cells += [
            whiten(cv2.imread(str(ORBIT / f"{-y // 5 % TURN:04d}.png"))) for y in yaws
        ]
        cells += [whiten(cv2.imread(str(UP[y]))) if y in UP else None for y in yaws]
    cv2.imwrite(str(OUT / "design.png"), lay(cells))


def cmd_cells(a) -> None:
    sheet, ref = cv2.imread(a.sheet), cv2.imread(str(OUT / "design.png"))
    (OUT / "cells").mkdir(exist_ok=True)
    for row, yaws in enumerate((LEFT, RIGHT)):
        for p, r in ((0, 2 * row), (10, 2 * row + 1)):
            for c, y in enumerate(yaws):
                x = cut(sheet, r * COLS + c)
                cv2.imwrite(str(OUT / f"cells/p+{p:02d}_y{y:+03d}.png"), x)
                if p == 0 or y in UP:  # 描き直していないはずのマス
                    d = np.abs(x.astype(int) - cut(ref, r * COLS + c)).mean()
                    print(f"p+{p:02d} y{y:+03d} MAE={d:.1f}")


def cmd_sheet(_) -> None:
    (OUT / "frames").mkdir(exist_ok=True)
    cells = []
    for side, (_, yaws) in SIDES.items():
        cap, fr = cv2.VideoCapture(str(max(OUT.glob(f"*-orbit-{side}.mp4")))), []
        while True:
            ok, x = cap.read()
            if not ok:
                break
            fr.append(x)
        for yaw in yaws:
            n = name(side, yaw)
            cells.append(whiten(fr[int(n[-4:])]))
            cv2.imwrite(str(OUT / f"frames/{n}.png"), cells[-1])
    cv2.imwrite(str(OUT / "sheet.png"), lay(cells))


def keep_ear(
    orig: np.ndarray, ng: np.ndarray, side: str, ear_y: tuple[int, int] = EAR_Y
) -> tuple[np.ndarray, int]:
    """眼鏡を消した絵で描き足された、耳の上端の線を取り除く。戻り値は直した絵と、描き足された画素数。

    画像モデルは、つるを消すときに耳の輪を閉じる。段ごとに耳の描かれ方が変わるので元に戻す。
    左向きは耳の上端が髪に隠れ、つるもかからないので、元の絵をそのまま戻す。
    右向きはつるの端が耳の上にあるので、描き足された線を、つるの高さで髪と肌の色に塗り分けて消す。
    """
    (y0, y1), (x0, x1) = ear_y, EAR_X[side]
    do, dn = (cv2.cvtColor(x, cv2.COLOR_BGR2GRAY) < DARK for x in (orig, ng))
    win = np.zeros((SIZE, SIZE), bool)
    win[y0:y1, x0:x1] = True
    if side == "left":
        near = cv2.dilate(do.astype(np.uint8), np.ones((9, 9), np.uint8)).astype(bool)
        n, lab, st, _ = cv2.connectedComponentsWithStats(
            (dn & ~near & win).astype(np.uint8)
        )
        new = np.isin(lab, [i for i in range(1, n) if st[i][4] >= 20])
        if not new.any():
            return ng, 0
        ys, xs = np.nonzero(new)
        m = np.zeros((SIZE, SIZE), np.float32)
        m[ys.min() - 12 : ys.max() + 60, xs.min() - 26 : xs.max() + 24] = 1
        m = cv2.GaussianBlur(m, (0, 0), 1.5)[..., None]
        return (orig * m + ng * (1 - m)).round().astype(np.uint8), int(new.sum())
    # 描き足された線は、耳とも髪とも離れた、横に短い線として残る
    n, lab, st, _ = cv2.connectedComponentsWithStats(dn.astype(np.uint8))
    out, total = ng.copy(), 0
    for i in range(1, n):
        x, y, w, h, area = st[i]
        inside = x >= x0 and x + w <= x1 and y >= y0 and y + h <= y1
        if not inside or not 25 <= w <= 90 or h > 45:
            continue
        band = slice(y - 14, y + h + 14)
        cols = np.arange(x - 5, x + w + 5)
        rows = [np.nonzero(do[band, c])[0] for c in cols]
        ok = [k for k, r in enumerate(rows) if r.size]
        fit = np.polyfit(cols[ok], [rows[k].mean() + y - 14 for k in ok], 1)
        hair = np.median(ng[y - 30 : y - 12, x : x + w].reshape(-1, 3), axis=0)
        skin = np.median(ng[y + h + 12 : y + h + 30, x : x + w].reshape(-1, 3), axis=0)
        line = (
            cv2.dilate((dn & (lab != i)).astype(np.uint8), np.ones((5, 5), np.uint8))
            > 0
        )
        for c in cols:
            for r in range(y - 5, y + h + 5):
                if not line[r, c]:
                    out[r, c] = hair if r < np.polyval(fit, c) else skin
        total += int(area)
    return out, total


def cmd_sources(a) -> None:
    (OUT / "ng").mkdir(exist_ok=True)
    sheet, j, outer = cv2.imread(a.sheet), 0, {}
    for side, (_, yaws) in SIDES.items():
        outer[side] = []
        for yaw in yaws:
            n, x = name(side, yaw), cut(sheet, j)
            j += 1
            orig = cv2.imread(str(OUT / f"frames/{n}.png"))
            x, px = keep_ear(orig, x, side)
            cv2.imwrite(str(OUT / f"ng/{n}.png"), x)
            mae = np.abs(x.astype(int) - orig.astype(int)).mean()
            print(side, yaw, f"MAE={mae:.1f} ear={px}")
            outer[side].append(
                {
                    "id": f"design-p+10/{n}",
                    "orig": rel(OUT / f"frames/{n}.png"),
                    "ng": rel(OUT / f"ng/{n}.png"),
                    "pose": [float(yaw), 10.0],
                    "key": True,
                }
            )
    # side_row.py の束の段をもとに、左右の外側だけを入れ替える
    src = json.loads((EXP / "out/side-seed/keys/sources.json").read_text())
    clips, links = [], []
    for c in src["clips"]:
        if c["name"] == "side-p+10-out":
            c = {**c, "frames": [f for f in c["frames"] if f["pose"][0] >= INNER_LEFT]}
            add = ("left", c["frames"][-1]["id"])
        elif c["name"] == "orbit-p+10-right":
            c = {**c, "frames": [f for f in c["frames"] if f["pose"][0] <= INNER_RIGHT]}
            add = ("right", c["frames"][-1]["id"])
        else:
            clips.append(c)
            continue
        side, inner = add
        # 元の絵は見上げ 0° の同じ向きのマスを見て描いたので、そのフレームと直接つなぐ。内側の端ともつなぐ
        seed = f"orbit/{-SIDES[side][0] // 5 % TURN:04d}"
        clips += [
            c,
            {"name": f"design-p+10-{side}", "seed": seed, "frames": outer[side]},
        ]
        links.append([inner, outer[side][0]["id"]])
    (OUT / "keys").mkdir(exist_ok=True)
    (OUT / "keys/sources.json").write_text(
        json.dumps(
            {**src, "clips": clips, "links": links}, ensure_ascii=False, indent=1
        )
    )


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("design")
    sub.add_parser("cells").add_argument("--sheet", required=True)
    sub.add_parser("sheet")
    sub.add_parser("sources").add_argument("--sheet", required=True)
    a = ap.parse_args()
    cmds = {
        "design": cmd_design,
        "cells": cmd_cells,
        "sheet": cmd_sheet,
        "sources": cmd_sources,
    }
    cmds[a.cmd](a)


if __name__ == "__main__":
    main()
