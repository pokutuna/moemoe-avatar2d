# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["numpy", "opencv-python", "scipy"]
# ///
"""上下の段 (pitch ±10, ±20) のキーの絵を、回転動画のフレームを設定画にして作る。

手順 4 までで作った pitch 0 の段 (OUT/sources.json, OUT/frames/orbit/) から始め、OUT/rows/ の下に段ごとの素材を作り、
最後に 5 段そろった OUT/sources.json を書く。実行の順と確かめ方は RUNBOOK.md の手順 5。

  canvas                    正面の列を描かせるシート (5x5、中段だけ回転動画のフレーム) を rows/front/canvas.png に作る
  fronts --sheet [--ng]     描かせたシートの正面の列を、頭の幅を中段にそろえて rows/front/{orig,ng}/ に切る
  prompt <種類> [段]        prompts/rows-*.txt に設定ファイルの値を入れ、rows/prompts/ に書く (種類: PROMPTS)
  design <段>               設定画のシート (4x4)。1・3 行目が見本の段、2・4 行目が作る段 (正面だけ埋まっている)
  cells <段> --sheet        描かせたシートを切り、見本と並べた rows/<段>/review-cells.jpg を書く
  redo <段> --yaw           指した角度のマスだけを空に戻した設定画を作る。描かせたら cells --sheet ... --yaw で差し替える
  videos front|<段>         正面の上下をつなぐ動画 4 本 (Wan)、または段の回転動画 5 本 (HF Space)。できている物は飛ばす
  frames <段>               使うフレームを取り出し、眼鏡を消すシート 2 枚 (正面寄り 3x3、横 5x5) を作る
  ng <段> --front --side    眼鏡を消したシートを切る
  sources --measure <段>    高さを測るための sources.json を rows/<段>/measure/ に書く (eyes_sam.py と layers.py で測る)
  fit <段>                  測った目・口・あごの高さを正面の動画に合わせ、見本の段と並べた review-frames.jpg を書く
  sources                   5 段の sources.json を OUT に書く
  heights                   OUT/layers.json で、段の中の目と口の高さのばらつきを出す

キャラごとの値は characters/<名前>.json (--conf で変えられる。既定は AVATAR_OUT の最後の名前)。
"""

from __future__ import annotations

import argparse
import shlex
import subprocess
import sys
import time
from pathlib import Path

import cv2
import numpy as np
from common import EXP, OUT, REPO, load_json, read, save_json
from scipy.interpolate import PchipInterpolator

SIZE, TURN, PAD = 768, 72, 8
WHITE = 254.0
R = OUT / "rows"
ROWS = {"p+10": 10, "p-10": -10, "p+20": 20, "p-20": -20}  # 作る順
MODEL_ROW = {"p+20": "p+10", "p-20": "p-10"}  # 見本にする段。±10 は pitch 0 の回転動画
LEFT, RIGHT = (-60, -45, -30, 0), (0, 30, 45, 60)
DRAWN = (
    -45,
    -30,
    30,
    45,
)  # 回転動画の元にする角度。±60 は並びを読ませるために描かせるだけで、使わない
# 回転動画の名前 → (元の絵の yaw, 使うフレームの yaw)。回転動画は元の絵に写った所だけを保つので、
# 正面寄りは正面の絵、間は ±30° の絵、外側は ±45° の絵から作った動画を使う
CLIPS = {
    "front": (0, [0, -5, -10, -15, -20, 5, 10, 15, 20]),
    "left": (-45, list(range(-35, -76, -5))),
    "left-in": (-30, [-10, -15, -20, -25, -30]),
    "right": (45, list(range(40, 71, 5))),
    "right-in": (30, [15, 20, 25, 30]),
}
SHEETS = {
    "front": (("front",), 3),
    "side": (("left", "left-in", "right", "right-in"), 5),
}
# 正面の動画のキーを使う端と、横の動画のキーの先頭 (名目の yaw の大きさ)。
# 設定ファイルの inner で段と側ごとに変える
INNER = (15, 20)
PROMPTS = {
    "grid": "rows-grid.txt",
    "bridge": "rows-bridge.txt",
    "tilt": "rows-tilt.txt",
    "noglasses": "rows-noglasses.txt",
}
# review の検査。見本へ光の流れで合わせた後に残る、線と色の違い (768px 四方の画素数)
EXTRA, MISSING, COLOR = 100, 100, 300
SHIFT = (
    12  # 眼鏡を消した絵と元の絵の差 (MAE)。絵がずれたり入れ替わったりすると 20 を超える
)
LEVEL = 6  # 同じ段の中の目と口の高さの差 (px) の上限


def rel(p: Path) -> str:
    return str(p.resolve().relative_to(REPO))


def settings(a) -> dict:
    p = Path(a.conf) if a.conf else EXP / f"characters/{OUT.name}.json"
    if not p.exists():
        raise SystemExit(f"設定ファイルが無い: {p}")
    return load_json(p)


def orbit(yaw: int, kind: str = "orbit") -> Path:
    return OUT / f"frames/{kind}/{-yaw // 5 % TURN:04d}.png"


def name(clip: str, yaw: int) -> str:
    return f"{clip}-{(CLIPS[clip][0] - yaw) // 5 % TURN:04d}"


def best_clip(yaw: int) -> str:
    """その yaw を元の絵、またはいちばん近い元の絵から作った動画。"""
    if yaw == 0:
        return "front"
    return ("left" if yaw < 0 else "right") + ("-in" if abs(yaw) <= 30 else "")


def model(row: str, yaw: int) -> Path:
    if row not in MODEL_ROW:
        return orbit(yaw)
    return R / MODEL_ROW[row] / f"fit/frames/{name(best_clip(yaw), yaw)}.png"


def whiten(img: np.ndarray) -> np.ndarray:
    img = cv2.resize(img, (SIZE, SIZE), interpolation=cv2.INTER_LANCZOS4)
    bg = np.median(img[10:60, 10:60].reshape(-1, 3), axis=0)
    return (img * (WHITE / bg)).clip(0, 255).round().astype(np.uint8)


def lay(cells: list[np.ndarray | None], n: int, size: int = 4096) -> np.ndarray:
    c = size // n
    sheet = np.full((n * c, n * c, 3), 255, np.uint8)
    for j, img in enumerate(cells):
        if img is not None:
            y, x = (j // n) * c, (j % n) * c
            sheet[y : y + c, x : x + c] = cv2.resize(
                img, (c, c), interpolation=cv2.INTER_CUBIC
            )
    for k in range(1, n):
        cv2.line(sheet, (k * c, 0), (k * c, n * c), (200, 200, 200), 4)
        cv2.line(sheet, (0, k * c), (n * c, k * c), (200, 200, 200), 4)
    return sheet


def cut(sheet: np.ndarray, j: int, n: int) -> np.ndarray:
    s = sheet.shape[0] / n
    r, c = divmod(j, n)
    x = sheet[round(r * s) : round((r + 1) * s), round(c * s) : round((c + 1) * s)]
    x = cv2.resize(x, (SIZE, SIZE), interpolation=cv2.INTER_AREA)
    return cv2.copyMakeBorder(
        x[PAD:-PAD, PAD:-PAD], PAD, PAD, PAD, PAD, cv2.BORDER_REPLICATE
    )


def mae(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.abs(a.astype(int) - b.astype(int)).mean())


# ---- 検査と一覧 ----

DIS = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)


def differ(
    ref: np.ndarray, img: np.ndarray, below: int, chin: int
) -> tuple[np.ndarray, ...]:
    """見本に無い線、見本から消えた線、色の違う所 (bool)。below より下 (首と体) は見ない。

    見上げると、あごと首の境の線は正しく消えるので、消えた線は chin より上だけで数える。

    傾きの違いで線は動くので、見本を光の流れで img に合わせてから、6px 以内に相手のいない線だけを数える
    """
    ga, gb = (cv2.cvtColor(x, cv2.COLOR_BGR2GRAY) for x in (ref, img))
    soft = [cv2.GaussianBlur(x, (0, 0), 2) for x in (gb, ga)]
    f = DIS.calc(*soft, None)
    yy, xx = np.mgrid[0:SIZE, 0:SIZE].astype(np.float32)
    w = cv2.remap(
        ref, xx + f[..., 0], yy + f[..., 1], cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_REPLICATE,
    )  # fmt: skip
    gw = cv2.cvtColor(w, cv2.COLOR_BGR2GRAY)
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (13, 13))

    def alone(p: np.ndarray, q: np.ndarray) -> np.ndarray:
        m = (p < 110) & (cv2.dilate((q < 150).astype(np.uint8), k) == 0)
        _, lab, st, _ = cv2.connectedComponentsWithStats(m.astype(np.uint8), 8)
        keep = np.nonzero(st[:, 4] >= 60)[0]
        return np.isin(lab, keep[keep > 0])

    la, lb = (
        cv2.cvtColor(cv2.medianBlur(x, 9), cv2.COLOR_BGR2LAB).astype(int)
        for x in (w, img)
    )
    d = np.abs(la - lb)[..., 1:].max(-1) > 18
    d = (d & (gw > 120) & (gb > 120)).astype(np.uint8)
    col = cv2.morphologyEx(d, cv2.MORPH_OPEN, np.ones((7, 7), np.uint8)) > 0
    out = alone(gb, gw), alone(gw, gb), col
    for m in out:
        m[below:] = False
    out[1][chin:] = False
    return out


def review(
    pairs: list[tuple[str, np.ndarray, np.ndarray]], path: Path, per: int
) -> int:
    """見本 (上)、描いた絵 (中)、違う所の印 (下) を並べる。赤 = 増えた線、青 = 消えた線、橙 = 色の違い。"""
    h = load_json(OUT / "sources.json")["hints"]
    eye, mouth = np.mean(h["eyes"], axis=0)[1], h["mouth"][1]
    below = int(2 * mouth - eye)
    chin = int(mouth + (mouth - eye) / 2)
    cols, flagged = [], 0
    fat = lambda m: cv2.dilate(m.astype(np.uint8), np.ones((7, 7), np.uint8)) > 0
    for label, ref, img in pairs:
        ex, ms, col = differ(ref, img, below, chin)
        n = [int(m.sum()) for m in (ex, ms, col)]
        bad = n[0] >= EXTRA or n[1] >= MISSING or n[2] >= COLOR
        flagged += bad
        print(
            f"{label}: 増えた線 {n[0]}, 消えた線 {n[1]}, 色の違い {n[2]}{'  <- 見る' if bad else ''}"
        )
        v = img.copy()
        v[fat(col)], v[fat(ms)], v[fat(ex)] = (0, 160, 255), (255, 0, 0), (0, 0, 255)
        col_img = np.vstack(
            [
                cv2.resize(x, (384, 384), interpolation=cv2.INTER_AREA)
                for x in (ref, img, v)
            ]
        )
        color = (0, 0, 255) if bad else (90, 90, 90)
        cv2.putText(col_img, label, (8, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)
        cols.append(col_img)
    while len(cols) % per:
        cols.append(np.full_like(cols[0], 255))
    strips = [np.hstack(cols[i : i + per]) for i in range(0, len(cols), per)]
    cv2.imwrite(str(path), np.vstack(strips), [cv2.IMWRITE_JPEG_QUALITY, 90])
    print(f"見る {flagged} / {len(pairs)} 枚 -> {path}")
    return flagged


# ---- 正面の列 ----


def cmd_canvas(a) -> None:
    (R / "front").mkdir(parents=True, exist_ok=True)
    mid = [read(orbit(y)) for y in (-30, -15, 0, 15, 30)]
    sheet = lay([None] * 10 + mid + [None] * 10, 5, 3840)
    cv2.imwrite(str(R / "front/canvas.png"), sheet)
    print(R / "front/canvas.png")


def head(img: np.ndarray, depth: int) -> tuple[float, float, int]:
    """頭の幅、中心の x、上端の y。幅は上端から depth px 下までで測る (長い髪や肩を含めない)。"""
    ink = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) < 235
    top = int(np.nonzero(ink.sum(1) > 25)[0][0])
    xs = np.nonzero(ink[top : top + depth].any(0))[0]
    return float(xs.max() - xs.min()), (xs.max() + xs.min()) / 2, top


def cmd_fronts(a) -> None:
    """画像モデルは上下の段を小さめに描くので、正面を向いた中段と頭の幅が同じになるよう、肩を軸に拡大する。"""
    glasses = settings(a)["glasses"]
    if glasses != bool(a.ng):
        raise SystemExit("眼鏡のあるキャラでは --ng を渡し、無いキャラでは渡さない")
    sheet, ng = cv2.imread(a.sheet), cv2.imread(a.ng) if a.ng else None
    base = read(orbit(0))
    eye = np.mean(load_json(OUT / "sources.json")["hints"]["eyes"], axis=0)[1]
    depth = int(eye) - head(base, 10)[2]
    w0, c0, _ = head(base, depth)
    e = mae(cut(sheet, 12, 5), base)
    print(f"中段のずれ {e:.1f}{'  <- 見る' if e > SHIFT else ''}")
    for k in ("orig", "ng"):
        (R / "front" / k).mkdir(parents=True, exist_ok=True)
    thumbs = {0: base}
    for r, p in ((0, 20), (1, 10), (3, -10), (4, -20)):
        w, c, _ = head(cut(sheet, r * 5 + 2, 5), depth)
        s = w0 / w
        M = np.array([[s, 0, c0 - s * c], [0, s, (1 - s) * (SIZE - 1)]], np.float32)
        print(f"p{p:+03d} 拡大率 {s:.3f}")
        for k, sh in (("orig", sheet), ("ng", ng if glasses else sheet)):
            x = cv2.warpAffine(
                cut(sh, r * 5 + 2, 5), M, (SIZE, SIZE), flags=cv2.INTER_CUBIC,
                borderMode=cv2.BORDER_REPLICATE,
            )  # fmt: skip
            cv2.imwrite(str(R / f"front/{k}/p{p:+03d}.png"), x)
            if k == "orig":
                thumbs[p] = x
    strip = np.hstack([thumbs[p] for p in (20, 10, 0, -10, -20)])
    cv2.imwrite(
        str(R / "front/review.jpg"), cv2.resize(strip, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)
    )  # fmt: skip
    print(R / "front/review.jpg")


def cmd_prompt(a) -> None:
    conf = settings(a)
    up = a.row is None or a.row in ("p+10", "p+20", "up")
    text = (EXP / "prompts" / PROMPTS[a.kind]).read_text()
    sides = conf.get("sides", {})
    note = lambda k: "".join(f"- {s}\n" for s in sides.get(k, []))
    values = {
        **{k: conf[k] for k in ("subject", "looks", "eyes", "paint", "body")},
        "glasses": ", glasses" if conf["glasses"] else "",
        "left": note("left"),
        "right": note("right"),
        "n": str({"front": 3, "side": 5, "grid": 5}.get(a.row, 5)),
        "DIR": "UP" if up else "DOWN",
        "UPWARD": "UPWARD" if up else "DOWNWARD",
        "chin": "raises the chin" if up else "lowers the chin",
        "motion": "move up on the face, the chin shows more and the bangs look shorter"
        if up
        else "move down on the face, the top of the head shows more and the chin looks shorter",
    }
    for k, v in values.items():
        text = text.replace("{{" + k + "}}", v)
    if "{{" in text:
        raise SystemExit(f"埋まらない所がある: {text[text.index('{{') :][:40]}")
    dest = R / "prompts" / f"{a.kind}{'-' + a.row if a.row else ''}.txt"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(text)
    print(rel(dest))


# ---- 段 ----


def cmd_design(a) -> None:
    d = R / a.row
    d.mkdir(parents=True, exist_ok=True)
    front = whiten(read(R / f"front/orig/{a.row}.png"))
    cells = []
    for yaws in (LEFT, RIGHT):
        cells += [whiten(read(model(a.row, y))) for y in yaws]
        cells += [front if y == 0 else None for y in yaws]
    cv2.imwrite(str(d / "design.png"), lay(cells, 4))
    print(rel(d / "design.png"))


def cells_of() -> list[tuple[int, int]]:
    return [(j, (LEFT if j < 8 else RIGHT)[j % 4]) for j in range(16)]


def cmd_cells(a) -> None:
    d, only = R / a.row, set(a.yaw or [])
    (d / "cells").mkdir(exist_ok=True)
    sheet = cv2.imread(a.sheet)
    src = cv2.imread(str(d / ("redo.png" if only else "design.png")))
    worst = 0.0
    for j, yaw in cells_of():
        x = cut(sheet, j, 4)
        drawn = j // 4 % 2 and yaw and (not only or yaw in only)
        if drawn:
            cv2.imwrite(str(d / f"cells/y{yaw:+03d}.png"), x)
        else:  # 描き直していないはずのマス
            worst = max(worst, mae(x, cut(src, j, 4)))
    print(
        f"そのまま残すマスのずれの最大 {worst:.1f}{'  <- 見る' if worst > SHIFT else ''}"
    )
    review(
        [
            (
                f"{a.row} y{y:+03d}",
                whiten(read(model(a.row, y))),
                read(d / f"cells/y{y:+03d}.png"),
            )
            for y in DRAWN
        ],
        d / "review-cells.jpg",
        4,
    )


def cmd_redo(a) -> None:
    """残すマスは描いた絵で埋め、描き直すマスだけを空にする。残した絵も見本になる。"""
    d = R / a.row
    sheet, out = cv2.imread(str(d / "design.png")), []
    for j, yaw in cells_of():
        if j // 4 % 2 and yaw:
            out.append(None if yaw in a.yaw else read(d / f"cells/y{yaw:+03d}.png"))
        else:
            out.append(cut(sheet, j, 4))
    cv2.imwrite(str(d / "redo.png"), lay(out, 4))
    print(rel(d / "redo.png"))


def run(cmd: list[str], dry: bool) -> bool:
    print("$", shlex.join(cmd), flush=True)
    return dry or subprocess.run(cmd, cwd=REPO, check=False).returncode == 0


def cmd_videos(a) -> None:
    jobs = []
    if a.row == "front":
        d = R / "front"
        pic = lambda p: rel(d / f"orig/p{p:+03d}.png") if p else rel(orbit(0))
        for p0, p1 in ((0, 10), (10, 20), (0, -10), (-10, -20)):
            way = "up" if p1 > 0 else "down"
            jobs.append((f"bridge-p{p0:+03d}-p{p1:+03d}", [
                "uv", "run", "tools/gen_video.py", "-m", "alibaba/wan-3.0",
                "--first-frame", pic(p0), "--last-frame", pic(p1),
                "--prompt-file", rel(R / f"prompts/bridge-{way}.txt"), "--aspect-ratio", "1:1",
                "--resolution", "480p", "--duration", "2", "--seed", str(a.seed or 1), "--no-audio",
            ]))  # fmt: skip
    else:
        d = R / a.row
        for clip, (yaw, _) in CLIPS.items():
            img = d / f"cells/y{yaw:+03d}.png" if yaw else R / f"front/orig/{a.row}.png"
            cmd = [
                "uv",
                "run",
                "experiments/009-dense-flow/build/gen_orbit.py",
                rel(img),
            ]
            jobs.append(
                (f"orbit-{clip}", cmd + (["--seed", str(a.seed)] if a.seed else []))
            )
    failed = []
    for n, cmd in jobs:
        if a.only and n.split("-", 1)[1] not in a.only:
            continue
        if not a.only and list(d.glob(f"*-{n}.mp4")):
            print("ある:", n)
            continue
        for t in range(3):
            if run([*cmd, "--name", n, "-o", rel(d)], a.dry_run):
                break
            time.sleep(20)
        else:
            failed.append(n)
    if failed:
        raise SystemExit(f"できなかった動画: {' '.join(failed)}")


def video(d: Path, clip: str) -> list[np.ndarray]:
    found = sorted(d.glob(f"*-{clip}.mp4"))
    if not found:
        raise SystemExit(f"{d} に {clip} の動画が無い (videos)")
    cap, fr = cv2.VideoCapture(str(found[-1])), []  # 作り直したら新しい方
    while (got := cap.read())[0]:
        fr.append(got[1])
    return fr


def cmd_frames(a) -> None:
    d = R / a.row
    (d / "frames").mkdir(parents=True, exist_ok=True)
    for s, (clips, n) in SHEETS.items():
        cells = []
        for clip in clips:
            fr = video(d, f"orbit-{clip}")
            if len(fr) != TURN + 1:
                raise SystemExit(f"{clip}: {len(fr)} フレーム (73 のはず)")
            for yaw in CLIPS[clip][1]:
                k = name(clip, yaw)
                img = (
                    read(R / f"front/orig/{a.row}.png") if yaw == 0 else fr[int(k[-4:])]
                )
                cells.append(whiten(img))
                cv2.imwrite(str(d / f"frames/{k}.png"), cells[-1])
        cv2.imwrite(str(d / f"sheet-{s}.png"), lay(cells, n))
        print(rel(d / f"sheet-{s}.png"))


def cmd_ng(a) -> None:
    d, conf = R / a.row, settings(a)
    ear = conf.get("ear")
    if ear:
        sys.path.insert(0, str(REPO / "experiments/011-shape-keys-drawing-keys/build"))
        from design_row import keep_ear
    (d / "ng").mkdir(exist_ok=True)
    for s, (clips, n) in SHEETS.items():
        sheet, j = cv2.imread(getattr(a, s)), 0
        for clip in clips:
            for yaw in CLIPS[clip][1]:
                k, x = name(clip, yaw), cut(sheet, j, n)
                j += 1
                orig = read(d / f"frames/{k}.png")
                if ear and s == "side":
                    y = tuple(v + ear["shift"].get(a.row, 0) for v in ear["y"])
                    x, _ = keep_ear(orig, x, clip.split("-")[0], y)
                cv2.imwrite(str(d / f"ng/{k}.png"), x)
                e = mae(x, orig)
                print(f"{a.row} {clip} {yaw:+d}: ずれ {e:.1f}{'  <- 見る' if e > SHIFT else ''}")  # fmt: skip


# ---- 高さ ----


def outline(img: np.ndarray, x: float, mouth: float) -> tuple[float, float]:
    """頭の上端と、口の下であごの線が始まる高さ。"""
    ink = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) < 120
    top = np.nonzero(ink.sum(1) > 25)[0][0]
    y = int(mouth) + 20
    low = [np.nonzero(ink[y:, c])[0] for c in range(int(x) - 20, int(x) + 21, 4)]
    return float(top), float(np.median([c[0] for c in low if len(c)] or [np.nan]) + y)


def marks(rec: dict, ng: np.ndarray) -> np.ndarray:
    """頭の上端、目、口、あごの高さ。測れない所は NaN。"""
    eyes = [e["center"][1] for e in rec["eyes"] if e]
    if not rec["mouth"]:
        return np.array([np.nan, np.mean(eyes) if eyes else np.nan, np.nan, np.nan])
    x, y = rec["mouth"]["mid"]
    top, chin = outline(ng, x, y)
    return np.array([top, np.mean(eyes) if eyes else np.nan, y, chin])


def cmd_fit(a) -> None:
    """±30°, ±45° の絵は傾きが足りず、目の高さが正面の絵とずれる。横を向いても高さは変わらないので、正面の動画の
    高さに合うよう縦に伸び縮みさせる。ずれは動画の中でほぼ一定なので、動画ごとに 1 組の移動量を決める。"""
    d, conf = R / a.row, settings(a)
    recs = load_json(d / "measure/layers.json")["frames"]
    got = {
        c: {
            y: marks(recs[f"rows-{a.row}/{name(c, y)}"], read(d / f"ng/{name(c, y)}.png" if conf["glasses"] else d / f"frames/{name(c, y)}.png"))
            for y in yaws
        }
        for c, (_, yaws) in CLIPS.items()
    }  # fmt: skip
    front = got["front"]
    level = np.nanmedian(list(front.values()), axis=0)
    neck = None
    if conf.get("neck"):
        sys.path.insert(0, str(REPO / "experiments/011-shape-keys-drawing-keys/build"))
        from tilt_rows import wipe_neck as neck
    for k in ("frames", "ng"):
        (d / "fit" / k).mkdir(parents=True, exist_ok=True)
    for clip, (_, yaws) in CLIPS.items():
        at = np.nanmedian(list(got[clip].values()), axis=0)
        if np.isnan(at).any():
            raise SystemExit(f"{clip}: 目か口を測れたフレームが無い")
        # あごの線の高さは横を向くほど変わるので、正面の動画と同じ yaw (無ければいちばん近い yaw) で比べる
        near = lambda y: min(front, key=lambda o: abs(o - y))
        both = [y for y in yaws if y in front] or [min(yaws, key=abs)]
        move = np.zeros(4) if clip == "front" else level - at
        if clip != "front":
            move[3] = np.nanmedian([front[near(y)][3] - got[clip][y][3] for y in both])
        print(a.row, clip, "頭・目・口・あごの移動 (px)", *(f"{v:+.0f}" for v in move))
        # あごより 45px 下 (襟と肩) から先は動かさない
        src = np.r_[at[0] - 40, at, at[3] + 45, SIZE]
        dst = np.r_[at[0] - 40 + move[0], at + move, at[3] + 45, SIZE]
        my = PchipInterpolator(dst, src)(np.arange(SIZE)).astype(np.float32)
        mx, my = np.meshgrid(np.arange(SIZE, dtype=np.float32), my)
        for y in yaws:
            for k in ("frames", "ng") if conf["glasses"] else ("frames",):
                x = read(d / k / f"{name(clip, y)}.png")
                if clip != "front":
                    x = cv2.remap(
                        x, mx, my, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE
                    )
                if neck and f"{a.row}/{clip}" in conf["neck"]:
                    x, _ = neck(x)
                cv2.imwrite(str(d / "fit" / k / f"{name(clip, y)}.png"), x)
    pairs = []
    for clip, yaws in used(conf, a.row):
        for y in yaws:
            m = (
                R / MODEL_ROW[a.row] / f"fit/frames/{name(clip, y)}.png"
                if a.row in MODEL_ROW
                else orbit(y)
            )
            pairs.append((y, (f"{a.row} y{y:+03d} {clip}", whiten(read(m)), read(d / f"fit/frames/{name(clip, y)}.png"))))  # fmt: skip
    review(
        [p for _, p in sorted(pairs, key=lambda t: t[0])], d / "review-frames.jpg", 7
    )


# ---- sources.json ----


def used(conf: dict, row: str) -> list[tuple[str, list[int]]]:
    """段で使うキー。動画ごとに (名前, yaw の並び)。yaw は元の絵から外へ向かう順。"""
    inner = conf.get("inner", {}).get(row, {})
    out = [("front", [0])]
    for side, sign in (("left", -1), ("right", 1)):
        keep, first = inner.get(side, INNER)
        out.append(("front", [sign * y for y in range(5, keep + 1, 5)]))
        for clip in (f"{side}-in", side):
            out.append(
                (clip, sorted((y for y in CLIPS[clip][1] if abs(y) >= first), key=abs))
            )
    return out


def key(row: str, clip: str, yaw: int, fit: bool, glasses: bool) -> dict:
    n = name(clip, yaw)
    d = R / row / "fit" if fit else R / row
    return {
        "id": f"rows-{row}/{n}",
        "orig": rel(d / f"frames/{n}.png"),
        "ng": rel(d / f"{'ng' if glasses else 'frames'}/{n}.png"),
        "pose": [float(yaw), float(ROWS[row])],
        "key": True,
    }


def front_clips(glasses: bool) -> list[dict]:
    """正面の上下をつなぐクリップ。段の正面 (±10, ±20) だけがキーで、動画のフレームは瞳・口・線を追うためだけに使う。"""
    out = []
    for way, sign in (("up", 1), ("down", -1)):
        fr = []
        for p0, p1 in ((0, 10 * sign), (10 * sign, 20 * sign)):
            v = f"bridge-p{p0:+03d}-p{p1:+03d}"
            dest = R / "front/frames" / v
            dest.mkdir(parents=True, exist_ok=True)
            imgs = video(R / "front", v)
            # 先頭と末尾は段の絵とほぼ同じなので使わない
            for i in range(1, len(imgs) - 1, 2):
                p = dest / f"{i:04d}.png"
                if not p.exists():
                    cv2.imwrite(str(p), cv2.resize(imgs[i], (SIZE, SIZE), interpolation=cv2.INTER_LANCZOS4))  # fmt: skip
                fr.append({"id": f"{v}/{i:04d}", "orig": rel(p), "pose": [0.0, 0.0], "key": False})  # fmt: skip
            row = f"p{p1:+03d}"
            fr.append(
                {
                    "id": f"front/{row}",
                    "orig": rel(R / f"front/orig/{row}.png"),
                    "ng": rel(R / f"front/{'ng' if glasses else 'orig'}/{row}.png"),
                    "pose": [0.0, float(p1)],
                    "key": True,
                }
            )
        out.append({"name": f"front-{way}", "seed": "orbit/0000", "frames": fr})
    return out


def model_id(row: str, yaw: int) -> str:
    if row in MODEL_ROW:
        return f"rows-{MODEL_ROW[row]}/{name(best_clip(yaw), yaw)}"
    return f"orbit/{-yaw // 5 % TURN:04d}"


def row_clips(row: str, conf: dict, fit: bool, every: bool) -> tuple[list, list]:
    """every: 高さを測るために、使わないフレームも全部入れる。"""
    mk = lambda clip, ys: [key(row, clip, y, fit, conf["glasses"]) for y in ys]
    clips, links, root = [], [], f"front/{row}"
    plan = dict.fromkeys(CLIPS)
    for c, ys in used(conf, row):
        plan[c] = (plan[c] or []) + ys
    for side, sign in (("left", -1), ("right", 1)):
        ys = CLIPS["front"][1] if every else plan["front"]
        fr = mk("front", [y for y in ys if y * sign > 0])
        clips.append({"name": f"rows-{row}-front-{side}", "seed": root, "frames": fr})
        last = fr[-1]["id"] if fr else root
        for clip, at in ((f"{side}-in", 30), (side, 45)):
            ys = sorted(CLIPS[clip][1] if every else plan[clip], key=abs)
            # 瞳と線は動画の元の絵から追い始めるので、外向きと内向きに分ける
            out = mk(clip, [y for y in ys if abs(y) >= at])
            inn = mk(clip, [y for y in reversed(ys) if abs(y) < at])
            base = f"rows-{row}-{clip}"
            clips.append(
                {"name": base, "seed": model_id(row, sign * at), "frames": out}
            )
            if inn:
                clips.append(
                    {"name": f"{base}-back", "seed": out[0]["id"], "frames": inn}
                )
            links.append([last, [*out[:1], *inn][-1]["id"]])
            last = out[-1]["id"]
    return clips, links


def cmd_sources(a) -> None:
    conf, base = settings(a), load_json(OUT / "sources.json")
    orb = [c for c in base["clips"] if c["name"].startswith("orbit-")]
    clips, links = [*orb, *front_clips(conf["glasses"])], []
    rows = [MODEL_ROW.get(a.measure), a.measure] if a.measure else list(ROWS)
    for row in filter(None, rows):
        c, ln = row_clips(row, conf, row != a.measure, row == a.measure)
        if a.measure and row != a.measure:  # 見本の段は、追い始める ±30°, ±45° だけ要る
            c, ln = [x for x in c if not x["name"].endswith("-back")], []
        if a.measure == row:  # 段の正面も、ほかのフレームと同じ絵で測る
            f0 = key(row, "front", 0, False, conf["glasses"])
            c.insert(
                0, {"name": f"rows-{row}-front", "seed": f"front/{row}", "frames": [f0]}
            )
        clips, links = clips + c, links + ln
    for c in clips:
        for f in c["frames"]:
            if not (REPO / f["orig"]).exists():
                raise SystemExit(f"{f['orig']} が無い")
    dest = R / a.measure / "measure" if a.measure else OUT
    save_json(dest / "sources.json", {**base, "clips": clips, "links": links})
    keys = {f["id"]: f["pose"][1] for c in clips for f in c["frames"] if f.get("key", True)}  # fmt: skip
    for p in sorted(set(keys.values())):
        print(f"pitch {p:+.0f}: {sum(v == p for v in keys.values())} 枚")
    print(dest / "sources.json")


def cmd_heights(a) -> None:
    rows: dict[float, list] = {}
    for fid, r in load_json(OUT / "layers.json")["frames"].items():
        eyes = [e["center"][1] for e in r["eyes"] if e]
        if r["pose"][1] and eyes and r["mouth"]:
            rows.setdefault(r["pose"][1], []).append((fid, r["pose"][0], np.mean(eyes), r["mouth"]["mid"][1]))  # fmt: skip
    bad = 0
    for p, rs in sorted(rows.items()):
        m = np.array([r[2:] for r in rs])
        d = m - np.median(m, 0)
        print(
            f"pitch {p:+.0f}: 目と口の高さのずれの最大 {np.abs(d).max(0).round(1)} px ({len(rs)} 枚)"
        )
        for (fid, yaw, *_), v in zip(rs, d, strict=True):
            if np.abs(v).max() > LEVEL:
                bad += 1
                print(f"  {fid} yaw {yaw:+.0f}: 目 {v[0]:+.1f}, 口 {v[1]:+.1f}")
    print(f"{LEVEL}px を超えるキー {bad} 枚")


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument(
        "--conf", help="設定ファイル (既定: characters/<AVATAR_OUT の最後の名前>.json)"
    )
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = {}
    for c in ("canvas", "fronts", "prompt", "design", "cells", "redo", "videos", "frames", "ng", "sources", "fit", "heights"):  # fmt: skip
        p[c] = sub.add_parser(c)
        p[c].set_defaults(fn=globals()[f"cmd_{c}"])
    for c in ("design", "cells", "redo", "frames", "ng", "fit"):
        p[c].add_argument("row", choices=ROWS)
    p["videos"].add_argument("row", choices=["front", *ROWS])
    p["videos"].add_argument(
        "--only", nargs="+", help="作り直す動画の名前 (left, right-in, p+00-p+10 など)"
    )
    p["videos"].add_argument("--seed", type=int)
    p["videos"].add_argument(
        "--dry-run", action="store_true", help="コマンドを表示するだけ"
    )
    p["prompt"].add_argument("kind", choices=PROMPTS)
    p["prompt"].add_argument(
        "row", nargs="?", choices=[*ROWS, "up", "down", "grid", "front", "side"]
    )
    for c in ("fronts", "cells"):
        p[c].add_argument("--sheet", required=True)
    p["fronts"].add_argument("--ng", help="眼鏡を消したシート")
    p["cells"].add_argument("--yaw", type=int, nargs="+", help="redo で描き直した角度")
    p["redo"].add_argument("--yaw", type=int, nargs="+", required=True, choices=DRAWN)  # fmt: skip
    p["ng"].add_argument("--front", required=True)
    p["ng"].add_argument("--side", required=True)
    p["sources"].add_argument("--measure", choices=ROWS)
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
