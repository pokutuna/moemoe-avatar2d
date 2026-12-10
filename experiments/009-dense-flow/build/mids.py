# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["numpy", "opencv-python", "pillow"]
# ///
"""つなぐ動画のまん中のフレームを、008 の 45 キーの間に足すキーにする (Ivy 氏の事例のような密なキー)。

- 上下: 008 のつなぐ動画 (yaw ごとに pitch 0→±10→±20) のまん中 → (yaw, ±5), (yaw, ±15)
- 左右: 009 で作る、上下の段の左右の隣どうしをつなぐ動画 (build/gen_hbridges.sh) のまん中 → (±7.5, ±22.5 の yaw, ±10/±20)

「まん中」は動画の時間のまん中ではなく、両端の間の向きにいるフレーム (along())。見つからなければ足さない。

足すキーにも眼鏡なしの絵 (ng) が要る。008 と同じく、絵を 1 枚のシートに並べて Nano Banana 3 で 1 回で消す。

  sheet:   まん中のフレームを out/mid/orig/ に書き出し、6x6 のシート out/mid/sheet.png を作る
  cut:     眼鏡を消したシートを切って out/mid/ng/ に書く
  sources: 008 の sources.json に足すキーと左右の動画のクリップを加え、out/dense-keys/sources.json に書く

例 (リポジトリのルートで):
  uv run experiments/009-dense-flow/build/mids.py sheet
  uv run tools/gen_image.py -m google/gemini-nano-banana-3 -i experiments/009-dense-flow/out/mid/sheet.png \\
      --prompt-file experiments/009-dense-flow/prompts/remove-glasses-sheet.txt --aspect-ratio 1:1 --resolution 4K \\
      --name mid-ng -o experiments/009-dense-flow/out/gen
  uv run experiments/009-dense-flow/build/mids.py cut --sheet experiments/009-dense-flow/out/gen/<日時>-mid-ng.jpg
  uv run experiments/009-dense-flow/build/mids.py sources
"""

from __future__ import annotations

import argparse
import copy
import json
import re
import subprocess
from pathlib import Path

import cv2
import numpy as np

EXP = Path(__file__).resolve().parent.parent
REPO = EXP.parent.parent
SRC008 = REPO / "experiments/008-grid-keys/out/sources.json"
CELLS = REPO / "experiments/008-grid-keys/out/cells"
MID = EXP / "out/mid"
COLS, C, LINE = 6, 640, 3  # シートの列数、マスの大きさ、区切りの線の太さ


def rel(p: Path) -> str:
    return str(p.resolve().relative_to(REPO))


def extract(video: Path, dest: Path, size: int) -> list[Path]:
    dest.mkdir(parents=True, exist_ok=True)
    if not any(dest.glob("*.png")):
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-i",
                str(video),
                "-vf",
                f"scale={size}:{size}:flags=lanczos",
                "-start_number",
                "0",
                str(dest / "%04d.png"),
            ],
            check=True,
        )
    return sorted(dest.glob("*.png"))


def newest(kind: str) -> dict[tuple[int, int, int], Path]:
    """つなぐ動画: (kind が hb なら pitch, from_yaw, to_yaw) -> path。作り直したら新しい方"""
    out = {}
    for v in sorted((EXP / "out/videos").glob(f"*-{kind}-*.mp4")):
        m = re.search(kind + r"-[py]([+-]\d+)-[py]([+-]\d+)-[py]([+-]\d+)", v.stem)
        out[tuple(int(x) for x in m.groups())] = v
    return out


def cell_id(pitch: int, yaw: int) -> str:
    """008 の格子のマスの id。pitch 0 の段は 007 の回転動画のフレーム (5° ごと、右回り)"""
    if pitch == 0:
        return f"orbit/{(-yaw // 5) % 72:04d}"
    return f"grid/p{pitch:+03d}_y{yaw:+03d}"


def bridge_clips(name, v, size, pose_a, pose_b) -> tuple[dict | None, list[dict]]:
    """先頭のマスを seed にして、動画の前半をまん中までたどるクリップと、
    末尾のマスを seed にして、後半を逆にまん中までたどるクリップ (まん中のフレームは同じものを両方に入れる)。
    まん中は along() で選ぶ。間の向きを通らない動画は (None, [])"""
    fr = extract(v, EXP / "out/frames" / v.stem, size)
    k = along(fr[1:-1], fr[0], fr[-1])
    if k is None:
        return None, []
    m = k + 1
    inner = sorted({*range(1, len(fr) - 1, 2), m})
    fid = lambda i: f"{name}/{i:04d}"  # noqa: E731
    mid = {
        "id": fid(m),
        "orig": rel(fr[m]),
        "pose": [(pose_a[0] + pose_b[0]) / 2, (pose_a[1] + pose_b[1]) / 2],
        "key": True,
    }
    track = lambda idx, pose: [  # noqa: E731
        {"id": fid(i), "orig": rel(fr[i]), "pose": [float(x) for x in pose], "key": False}
        for i in idx
    ]
    seed = lambda pose: cell_id(int(pose[1]), int(pose[0]))  # noqa: E731
    clips = [
        {"name": f"{name}-a", "seed": seed(pose_a), "frames": [*track([i for i in inner if i < m], pose_a), mid]},
        {"name": f"{name}-b", "seed": seed(pose_b), "frames": [*track([i for i in reversed(inner) if i > m], pose_b), mid]},
    ]
    return mid, clips


DIS = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)


def gray(path) -> np.ndarray:
    im = cv2.imread(str(REPO / path), cv2.IMREAD_GRAYSCALE)
    return cv2.resize(im, (320, 320), interpolation=cv2.INTER_AREA)


def along(paths: list, a, b, lo=0.25, hi=0.75, emax=0.45) -> int | None:
    """paths のうち、a から b への動きのまん中あたりにいるフレームの番号 (無ければ None)。

    a の線の上で、a→フレームのフローを a→b のフローへ射影した比 r (0 なら a、1 なら b のまま) と、
    射影から外れる大きさ e (a→b の動きの大きさとの比) を測る。r が lo〜hi で、e が emax 未満のうち、
    |r - 0.5| + e が一番小さいもの。Wan の動画は、止まる → 逆へ振れる → 終わりに一気に b へ飛ぶ、
    ということが多く、決まった位置のフレームは間の向きにならない
    """
    A = gray(a)
    m = cv2.dilate((A < 100).astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
    fe = DIS.calc(A, gray(b), None)[m]
    ee = float((fe * fe).sum())
    ne = np.sqrt(ee / len(fe))
    best = None
    for i, path in enumerate(paths):
        f = DIS.calc(A, gray(path), None)[m]
        r = float((f * fe).sum()) / ee
        e = float(np.sqrt(((f - r * fe) ** 2).sum(1).mean())) / ne
        if lo <= r <= hi and e < emax and (best is None or abs(r - 0.5) + e < best[0]):
            best = (abs(r - 0.5) + e, i)
    return None if best is None else best[1]


def collect(size: int) -> tuple[dict, list[dict]]:
    """008 の sources に、足すキー (key: true) と、それを追うクリップを加える。

    戻り値: 新しい sources と、足したキーのフレーム (ng は後で入れる)
    """
    src = json.loads(SRC008.read_text())
    origs = {f["id"]: f["orig"] for c in src["clips"] for f in c["frames"]}
    poses = {f["id"]: f["pose"] for c in src["clips"] for f in c["frames"]}
    mids = []
    # 上下: grid-<up|down><yaw> のクリップは「動画のフレーム ... マス ... 動画のフレーム ... マス」。
    # マスとマスの間の区間ごとに、両端の間の向きにいるフレームを along() で選ぶ。見つからなければキーを足さない
    for c in src["clips"]:
        if not c["name"].startswith("grid-"):
            continue
        seg, prev = [], c["seed"]
        for f in c["frames"]:
            if f.get("key", True):
                yaw, p0, p1 = f["pose"][0], poses[prev][1], f["pose"][1]
                k = along([g["orig"] for g in seg], origs[prev], f["orig"])
                mid = None if k is None else seg[k]
                if mid is None:
                    print(f"skip mid of {c['name']} ({yaw:+g}, {p0:+g} -> {p1:+g})")
                else:
                    mid["key"] = True
                    mid["pose"] = [yaw, (p0 + p1) / 2]
                    mids.append(mid)
                seg, prev = [], f["id"]
            else:
                seg.append(f)
    # 左右: 009 で作った、上下の段の左右の隣どうしをつなぐ動画 (hb-)
    for (p, y0, y1), v in sorted(newest("hb").items()):
        name = f"hb-p{p:+03d}-y{y0:+03d}-y{y1:+03d}"
        mid, clips = bridge_clips(name, v, size, (y0, p), (y1, p))
        if mid is None:
            print(f"skip mid of {name}")
            continue
        src["clips"].extend(clips)
        mids.append(mid)
    return src, mids


def safe(fid: str) -> str:
    return fid.replace("/", "_")


def cmd_sheet(a) -> None:
    src, mids = collect(json.loads(SRC008.read_text())["size"])
    rows = (len(mids) + COLS - 1) // COLS
    (MID / "orig").mkdir(parents=True, exist_ok=True)
    sheet = np.full((rows * C, COLS * C, 3), 255, np.uint8)
    for i, f in enumerate(mids):
        img = cv2.imread(str(REPO / f["orig"]))
        cv2.imwrite(str(MID / "orig" / f"{safe(f['id'])}.png"), img)
        r, c = divmod(i, COLS)
        sheet[r * C : (r + 1) * C, c * C : (c + 1) * C] = cv2.resize(
            img, (C, C), interpolation=cv2.INTER_AREA
        )
    for k in range(1, COLS):
        cv2.line(sheet, (k * C, 0), (k * C, sheet.shape[0]), (200, 200, 200), LINE)
    for k in range(1, rows):
        cv2.line(sheet, (0, k * C), (sheet.shape[1], k * C), (200, 200, 200), LINE)
    cv2.imwrite(str(MID / "sheet.png"), sheet)
    (MID / "mids.json").write_text(
        json.dumps([{"id": f["id"], "pose": f["pose"]} for f in mids], indent=1)
    )
    print(
        f"{len(mids)} mids -> {MID / 'sheet.png'} ({sheet.shape[1]}x{sheet.shape[0]})"
    )


def cmd_cut(a) -> None:
    mids = json.loads((MID / "mids.json").read_text())
    size = json.loads(SRC008.read_text())["size"]
    sheet = cv2.imread(a.sheet)
    rows = (len(mids) + COLS - 1) // COLS
    sy, sx = sheet.shape[0] / (rows * C), sheet.shape[1] / (COLS * C)
    (MID / "ng").mkdir(parents=True, exist_ok=True)
    pad = 6  # 区切りの線をマスに入れない。縁は内側の画素で埋める
    for i, f in enumerate(mids):
        r, c = divmod(i, COLS)
        cell = sheet[
            round(r * C * sy) : round((r + 1) * C * sy),
            round(c * C * sx) : round((c + 1) * C * sx),
        ]
        cell = cv2.resize(cell, (size, size), interpolation=cv2.INTER_LANCZOS4)
        cell = cv2.copyMakeBorder(
            cell[pad:-pad, pad:-pad], pad, pad, pad, pad, cv2.BORDER_REPLICATE
        )
        orig = cv2.imread(str(MID / "orig" / f"{safe(f['id'])}.png"))
        cv2.imwrite(str(MID / "ng" / f"{safe(f['id'])}.png"), cell)
        # 眼鏡の外のずれ (色の差) を出しておく。大きければシートがマスを崩している
        d = np.abs(cell.astype(int) - orig.astype(int)).mean()
        print(f"{f['id']} pose={f['pose']} MAE={d:.1f}")


def cmd_sources(a) -> None:
    src, mids = collect(json.loads(SRC008.read_text())["size"])
    for f in mids:
        ng = MID / "ng" / f"{safe(f['id'])}.png"
        if not ng.exists():
            raise SystemExit(f"{ng} が無い (sheet → 眼鏡を消す → cut を先に)")
        f["ng"] = rel(ng)
    # 左右のクリップでは、まん中のフレームを 2 つのクリップに入れている。同じ中身にそろえる
    byid = {f["id"]: f for f in mids}
    for c in src["clips"]:
        c["frames"] = [copy.deepcopy(byid.get(f["id"], f)) for f in c["frames"]]
    out = EXP / "out/dense-keys/sources.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(src, ensure_ascii=False, indent=1))
    keys = [f for c in src["clips"] for f in c["frames"] if f.get("key", True)]
    print(
        f"{len(src['clips'])} clips, {len({f['id'] for f in keys})} keys ({len(mids)} added) -> {out}"
    )


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("sheet")
    p = sub.add_parser("cut")
    p.add_argument("--sheet", required=True)
    sub.add_parser("sources")
    a = ap.parse_args()
    {"sheet": cmd_sheet, "cut": cmd_cut, "sources": cmd_sources}[a.cmd](a)


if __name__ == "__main__":
    main()
