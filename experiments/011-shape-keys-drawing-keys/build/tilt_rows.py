# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["numpy", "opencv-python", "scipy"]
# ///
"""見上げ 20°、見下ろし 10°・20° の段を、隣の段のフレームを見本に描いた左右の絵から作り直す。

design_row.py (見上げ 10°) と同じ流れを、段を引数にして回す。違いは次の 4 つ。
  - 見本は、間をつなぐ相手になる隣の段 (REF)。見下ろし 20° は、作り直した見下ろし 10° を見本にする
  - 描かせた絵は傾きが足りず、目の高さが正面の絵とずれる (見上げ 20° で 30〜48px)。今までの段では、頭頂・目・口の
    高さは横を向いても 1px しか変わらないので、その高さに合うように絵を縦に伸び縮みさせる (fit)
  - 傾ける量の手本は正面の絵だけ。今までの ±30° の絵は耳の描かれ方が違うので見せない
  - 見下ろし 10° の左の動画は、首と髪の境目に黒い線が描かれるので、fit で塗り分けて消す (NECK)

  design  <段>:         設定画のシート (4x4)。1・3 行目が見本、2・4 行目が作る段 (正面だけ埋まっている)
  cells   <段> --sheet: 描かせたシートを cells/ に切る
  fix     <段> --sheet: 右向きの 2 枚だけを直すシート (2x2) を作る。fixed で結果を cells/ に書く
  sheet   <段>:         回転動画のフレームを frames/ に書き、眼鏡を消すためのシート (5x5) を作る
  ng      <段> --sheet: 眼鏡を消したシートを ng/ に切る
  fit     <段>:         頭頂・目・口・あごの高さを今までの段に合わせ、fit/ に書く
  sources:              3 段のキーを入れ替えた keys/sources.json を書く

段は p+20, p-10, p-20。出力は out/tilt-rows/<段>/。実行の手順は README の「動かし方」。
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2
import numpy as np
from design_row import EAR_Y, EXP, LINE, PAD, REPO, SIZE, TURN, keep_ear, rel, whiten
from scipy.interpolate import PchipInterpolator

OUT = EXP / "out/tilt-rows"
BASE = EXP / "out/sheet-eyes/keys/sources.json"
ROWS = {"p+20": 20.0, "p-10": -10.0, "p-20": -20.0}
NECK = {("p-10", "left")}  # 首と髪の境目に線が描かれた動画
LEFT, RIGHT = (-60, -45, -30, 0), (0, 30, 45, 60)
# 見本にするフレームの id (sources.json)。p-20 は、作り直した p-10 のフレームを使う
REF = {
    "p+20": {
        -60: "design-p+10/left-0003",
        -45: "design-p+10/left-0000",
        -30: "side-p+10/0000",
        0: "grid/p+10_y+00",
        30: "orbit-p+10/0066",
        45: "design-p+10/right-0000",
        60: "design-p+10/right-0069",
    },
    "p-10": {
        -60: "orbit/0012",
        -45: "orbit/0009",
        -30: "orbit/0006",
        0: "orbit/0000",
        30: "orbit/0066",
        45: "orbit/0063",
        60: "orbit/0060",
    },
}
# 回転動画の名前 → (元の絵の yaw, 使うフレームの yaw)。外側は ±45° の絵から真横まで、内側は ±30° の絵から
# 正面の手前まで。±45° の動画は正面へ戻るほど、元の絵に写っていない所が変わる (右は髪留めが緑になる)
CLIPS = {
    "left": (-45, list(range(-35, -76, -5))),
    "left-in": (-30, [-10, -15, -20, -25, -30]),
    "right": (45, list(range(40, 71, 5))),
    "right-in": (30, [15, 20, 25, 30]),
}
# 眼鏡を消した絵の耳を探す高さを、見上げ 10° からどれだけ下げるか (px)
EAR_SHIFT = {"p+20": 0, "p-10": 5, "p-20": 15}
# 正面に近い所に残す今までのキーの端と、作り直したキーの先頭 (名目の yaw の大きさ)。
# 横から描いた絵を正面へ戻すと向こう側の耳と輪郭が崩れるので、正面寄りは正面の絵から回した今までのキーを使う
INNER = {
    ("p+20", "left"): (10, 20),
    ("p+20", "right"): (20, 25),
    ("p-10", "left"): (10, 20),
    ("p-10", "right"): (20, 25),
    ("p-20", "left"): (15, 25),
    ("p-20", "right"): (20, 25),
}


def frames() -> dict[str, Path]:
    src = json.loads(BASE.read_text())
    return {f["id"]: REPO / f["orig"] for c in src["clips"] for f in c["frames"]}


def lay(cells: list[np.ndarray | None], n: int) -> np.ndarray:
    c = 4096 // n
    sheet = np.full((n * c, n * c, 3), 255, np.uint8)
    for j, img in enumerate(cells):
        if img is not None:
            y, x = (j // n) * c, (j % n) * c
            sheet[y : y + c, x : x + c] = cv2.resize(
                img, (c, c), interpolation=cv2.INTER_CUBIC
            )
    for k in range(1, n):
        cv2.line(sheet, (k * c, 0), (k * c, n * c), (200, 200, 200), LINE)
        cv2.line(sheet, (0, k * c), (n * c, k * c), (200, 200, 200), LINE)
    return sheet


def cut(sheet: np.ndarray, j: int, n: int) -> np.ndarray:
    s = sheet.shape[0] / n
    r, c = divmod(j, n)
    x = sheet[round(r * s) : round((r + 1) * s), round(c * s) : round((c + 1) * s)]
    x = cv2.resize(x, (SIZE, SIZE), interpolation=cv2.INTER_AREA)
    return cv2.copyMakeBorder(
        x[PAD:-PAD, PAD:-PAD], PAD, PAD, PAD, PAD, cv2.BORDER_REPLICATE
    )


def name(clip: str, yaw: int) -> str:
    return f"{clip}-{(CLIPS[clip][0] - yaw) // 5 % TURN:04d}"


def ref(row: str, yaw: int) -> np.ndarray:
    if row == "p-20":
        if yaw == 0:
            return cv2.imread(str(frames()["grid/p-10_y+00"]))
        clip = ("left" if yaw < 0 else "right") + ("-in" if abs(yaw) < 45 else "")
        return cv2.imread(str(OUT / f"p-10/frames/{name(clip, yaw)}.png"))
    return cv2.imread(str(frames()[REF[row][yaw]]))


def cmd_design(a) -> None:
    d = OUT / a.row
    d.mkdir(parents=True, exist_ok=True)
    front = whiten(cv2.imread(str(frames()[f"grid/{a.row}_y+00"])))
    cells = []
    for yaws in (LEFT, RIGHT):
        cells += [whiten(ref(a.row, y)) for y in yaws]
        cells += [front if y == 0 else None for y in yaws]
    cv2.imwrite(str(d / "design.png"), lay(cells, 4))


def cmd_cells(a) -> None:
    d = OUT / a.row
    (d / "cells").mkdir(exist_ok=True)
    sheet, src = cv2.imread(a.sheet), cv2.imread(str(d / "design.png"))
    for j in range(16):
        x, (r, c) = cut(sheet, j, 4), divmod(j, 4)
        yaw = (LEFT if r < 2 else RIGHT)[c]
        if r % 2 and yaw:
            cv2.imwrite(str(d / f"cells/y{yaw:+03d}.png"), x)
        else:  # 描き直していないはずのマス
            print(r, c, f"MAE={np.abs(x.astype(int) - cut(src, j, 4)).mean():.1f}")


def cmd_fix(a) -> None:
    """右向きの 30°, 45° だけを描き直すためのシート (2x2。上が見本、下が描かせた絵) を作る。"""
    d, sheet = OUT / a.row, cv2.imread(a.sheet)
    src = cv2.imread(str(d / "design.png"))
    cells = [cut(src, j, 4) for j in (9, 10)] + [cut(sheet, j, 4) for j in (13, 14)]
    cv2.imwrite(str(d / "fix-right.png"), lay(cells, 2))


def cmd_fixed(a) -> None:
    sheet = cv2.imread(a.sheet)
    for j, yaw in ((2, 30), (3, 45)):
        cv2.imwrite(str(OUT / a.row / f"cells/y{yaw:+03d}.png"), cut(sheet, j, 2))


def cmd_sheet(a) -> None:
    d, cells = OUT / a.row, []
    (d / "frames").mkdir(exist_ok=True)
    for clip, (_, yaws) in CLIPS.items():
        cap = cv2.VideoCapture(str(max(d.glob(f"*-orbit-{clip}.mp4"))))
        fr = []
        while (got := cap.read())[0]:
            fr.append(got[1])
        for yaw in yaws:
            n = name(clip, yaw)
            cells.append(whiten(fr[int(n[-4:])]))
            cv2.imwrite(str(d / f"frames/{n}.png"), cells[-1])
    cv2.imwrite(str(d / "sheet.png"), lay(cells, 5))


def cmd_ng(a) -> None:
    d, sheet, j = OUT / a.row, cv2.imread(a.sheet), 0
    (d / "ng").mkdir(exist_ok=True)
    ear_y = tuple(y + EAR_SHIFT[a.row] for y in EAR_Y)
    for clip, (_, yaws) in CLIPS.items():
        for yaw in yaws:
            n, x = name(clip, yaw), cut(sheet, j, 5)
            j += 1
            orig = cv2.imread(str(d / f"frames/{n}.png"))
            x, px = keep_ear(orig, x, clip.split("-")[0], ear_y)
            cv2.imwrite(str(d / f"ng/{n}.png"), x)
            mae = np.abs(x.astype(int) - orig.astype(int)).mean()
            print(a.row, clip, yaw, f"MAE={mae:.1f} ear={px}")


def marks(orig: np.ndarray, ng: np.ndarray) -> np.ndarray:
    """頭頂、目、口、あごの高さ。測れない所は NaN。"""
    ink = (cv2.cvtColor(orig, cv2.COLOR_BGR2GRAY) < 120).astype(np.uint8)
    top = np.nonzero(ink.sum(1) > 25)[0][0]
    g = (cv2.cvtColor(ng, cv2.COLOR_BGR2GRAY) < 120).astype(np.uint8)
    _, lab, st, ce = cv2.connectedComponentsWithStats(g, connectivity=8)
    w, h, area = st[:, 2], st[:, 3], st[:, 4]
    blob = (w > 18) & (w < 75) & (h > 30) & (h < 80) & (area > 0.6 * w * h)
    eyes = [i for i in np.nonzero(blob)[0] if 250 < ce[i, 1] < 500]
    if not eyes:
        return np.array([top, np.nan, np.nan, np.nan])
    e = ce[sorted(eyes, key=lambda i: -area[i])[:2]].mean(0)
    arc = (w > 55) & (h > 12) & (h < 70) & (np.abs(ce[:, 1] - e[1] - 95) < 55)
    arc = [i for i in np.nonzero(arc)[0] if abs(ce[i, 0] - e[0]) < 200]
    if not arc:
        return np.array([top, e[1], np.nan, np.nan])
    ys, xs = np.nonzero(lab == max(arc, key=lambda i: w[i]))
    x = int(np.median(xs))
    y = ys[np.abs(xs - x) < 4].mean()
    low = [np.nonzero(g[int(y) + 20 :, c])[0] for c in range(x - 20, x + 21, 4)]
    chin = np.median([c[0] for c in low if len(c)]) + int(y) + 20
    return np.array([top, e[1], y, chin])


def wipe_neck(im: np.ndarray) -> tuple[np.ndarray, int]:
    """首と髪の境目に描かれた縦の線を消す。下の端 (あごの下の線) から耳たぶまで上へたどり、肌と髪で塗る。

    この線があるのは p-10 の左向きだけで、隣の段では首と髪が色だけで分かれている。残すと、隣の段のあごの線が
    あごの線と首の線のどちらにも対応し、間の角度で線が二重になる。
    """
    g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
    hair = (cv2.cvtColor(im, cv2.COLOR_BGR2HSV)[..., 1] > 70) & (g > 110) & (g < 200)
    skin = g > 205

    def runs(y: int) -> list[tuple[int, int]]:
        """左が肌、右が髪で、さらに左に別の線 (あご) がある細い線。"""
        on = np.flatnonzero(g[y, :SIZE] < 135)
        out = []
        for r in np.split(on, np.flatnonzero(np.diff(on) > 1) + 1) if len(on) else []:
            x0, x1 = int(r[0]), int(r[-1])
            if not (440 < x0 < 600 and x1 - x0 < 18):
                continue
            side = (
                skin[y, x0 - 9 : x0 - 2].mean() > 0.4,
                hair[y, x1 + 3 : x1 + 10].mean() > 0.6,
            )
            jaw = (g[y, x0 - 75 : x0 - 8] < 60).sum() >= 6
            if all(side) and jaw:
                out.append((x0, x1))
        return out

    best: list[tuple[int, int, int]] = []
    for y0 in range(610, 480, -1):  # いちばん長く続くものを境目の線とする
        for x0, x1 in runs(y0):
            path = [(y0, x0, x1)]
            for y in range(y0 - 1, 440, -1):
                c = (path[-1][1] + path[-1][2]) / 2
                hit = [r for r in runs(y) if abs(sum(r) / 2 - c) < 4]
                if not hit:
                    break
                path.append((y, *hit[0]))
            if len(path) > len(best):
                best = path
    if len(best) < 20:
        return im, 0
    # 耳たぶの線は横へ曲がるので、幅が急に広がったらそこで止める
    wide = np.median([b - a for _, a, b in best]) + 6
    best = [q for q in best if q[2] - q[1] <= wide]
    out = im.astype(np.float32)
    w = np.zeros(g.shape, np.float32)
    want = out.copy()
    for y, x0, x1 in best:
        m = (x0 + x1) // 2 + 1
        want[y, x0 - 4 : m] = np.median(out[y, x0 - 10 : x0 - 4], 0)
        want[y, m : x1 + 5] = np.median(out[y, x1 + 5 : x1 + 11], 0)
        w[y, x0 - 4 : x1 + 5] = 1
    soft = cv2.GaussianBlur(want, (3, 3), 0)
    out = np.where(w[..., None] > 0, soft, out)
    return np.clip(out, 0, 255).astype(np.uint8), len(best)


def cmd_fit(a) -> None:
    """高さのずれは動画の中でほぼ一定なので、動画ごとに 1 組の移動量を決める。あごは同じ yaw どうしで比べる。"""
    d = OUT / a.row
    old = {}
    for c in json.loads(BASE.read_text())["clips"]:
        if c["name"].startswith(f"orbit-{a.row}"):
            for f in c["frames"]:
                im = [cv2.imread(str(REPO / f[k])) for k in ("orig", "ng")]
                old[f["pose"][0]] = marks(*im)
    level = np.nanmedian(list(old.values()), axis=0)
    for k in ("frames", "ng"):
        (d / "fit" / k).mkdir(parents=True, exist_ok=True)
    for clip, (_, yaws) in CLIPS.items():
        ims = {
            y: [
                cv2.imread(str(d / k / f"{name(clip, y)}.png"))
                for k in ("frames", "ng")
            ]
            for y in yaws
        }
        new = {y: marks(*im) for y, im in ims.items()}
        at = np.nanmedian(list(new.values()), axis=0)
        near = min(yaws, key=lambda y: min(abs(y - o) for o in old) * 100 + abs(y))
        both = [y for y in yaws if y in old] or [near]
        ref_y = lambda y: old[min(old, key=lambda o: abs(o - y))]
        move = level - at
        move[3] = np.nanmedian([ref_y(y)[3] - new[y][3] for y in both])
        # あごより下 (襟と肩) は動かさない
        src = np.r_[at, at[3] + 45, SIZE]
        dst = np.r_[at + move, at[3] + 45, SIZE]
        src, dst = np.r_[src[0] - 40, src], np.r_[dst[0] - 40, dst]
        my = PchipInterpolator(dst, src)(np.arange(SIZE)).astype(np.float32)
        mx, my = np.meshgrid(np.arange(SIZE, dtype=np.float32), my)
        print(
            a.row,
            clip,
            "頭頂・目・口・あごの移動",
            np.round(move),
            "あごを比べた yaw",
            both,
        )
        for y, im in ims.items():
            for k, x in zip(("frames", "ng"), im, strict=True):
                x = cv2.remap(
                    x, mx, my, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE
                )
                if (a.row, clip) in NECK:
                    x, n = wipe_neck(x)
                    if n:
                        print(f"  {name(clip, y)} {k} 首と髪の境目の線を {n} 行消した")
                cv2.imwrite(str(d / "fit" / k / f"{name(clip, y)}.png"), x)


def key(row: str, clip: str, yaw: int) -> dict:
    n = name(clip, yaw)
    return {
        "id": f"tilt-{row}/{n}",
        "orig": rel(OUT / row / f"fit/frames/{n}.png"),
        "ng": rel(OUT / row / f"fit/ng/{n}.png"),
        "pose": [float(yaw), ROWS[row]],
        "key": True,
    }


def ref_id(row: str, yaw: int) -> str:
    """段の絵を描くとき見本にしたフレームの id。形が近いので、線の対応をここから始める。"""
    if row == "p-20":
        clip = ("left" if yaw < 0 else "right") + ("-in" if abs(yaw) < 45 else "")
        return f"tilt-p-10/{name(clip, yaw)}"
    return REF[row][yaw]


def cmd_sources(_) -> None:
    src = json.loads(BASE.read_text())
    clips, links = [], list(src["links"])
    for c in src["clips"]:
        row, side = c["name"].removeprefix("orbit-")[:4], c["name"].rsplit("-", 1)[-1]
        if not c["name"].startswith("orbit-p") or row not in ROWS:
            clips.append(c)
            continue
        keep, first = INNER[row, side]
        old = [f for f in c["frames"] if abs(f["pose"][0]) <= keep]
        if old:
            clips.append({**c, "frames": old})
        # 対応の追跡は動画の元の絵から始めるので、元の絵のフレームから外向きと内向きに分ける
        ends = {}
        for clip, at in ((f"{side}-in", 30), (side, 45)):
            yaws = sorted((y for y in CLIPS[clip][1] if abs(y) >= first), key=abs)
            out = [key(row, clip, y) for y in yaws if abs(y) >= at]
            inn = [key(row, clip, y) for y in reversed(yaws) if abs(y) < at]
            base, at = f"tilt-{row}-{clip}", at * (-1 if side == "left" else 1)
            clips.append({"name": base, "seed": ref_id(row, at), "frames": out})
            if inn:
                back = {"name": f"{base}-back", "seed": out[0]["id"], "frames": inn}
                clips.append(back)
            ends[clip] = ([*out[:1], *inn][-1]["id"], out[-1]["id"])
        links.append([old[-1]["id"] if old else c["seed"], ends[f"{side}-in"][0]])
        links.append([ends[f"{side}-in"][1], ends[side][0]])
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
    cmds = {
        "design": cmd_design,
        "cells": cmd_cells,
        "fix": cmd_fix,
        "fixed": cmd_fixed,
        "sheet": cmd_sheet,
        "ng": cmd_ng,
        "fit": cmd_fit,
    }
    for cmd, fn in cmds.items():
        p = sub.add_parser(cmd)
        p.add_argument("row", choices=ROWS)
        p.set_defaults(fn=fn)
        if cmd in ("cells", "fix", "fixed", "ng"):
            p.add_argument("--sheet", required=True)
    sub.add_parser("sources").set_defaults(fn=cmd_sources)
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
