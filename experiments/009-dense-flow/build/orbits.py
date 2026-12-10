# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["numpy", "opencv-python"]
# ///
"""上下の段 (pitch ±10, ±20) も、1 本の 360° 回転動画 (build/gen_orbit.py) のフレームをキーにする。

008 の上下の段は、シートのマス (15° おき) だけだった。段ごとに、そのマスの yaw 0 から回した回転動画を作り、
中段 (007 の回転動画) と同じく 5° おきのフレームをキーにする。回転動画は 73 フレームで 1 周し、
フレーム番号と yaw の対応は中段と同じ (i 番 = yaw −5i°、右回り)。

- 段どうしは、008 の yaw 0 の上下のつなぐ動画 (grid-up+0, grid-down+0) でつながる。
  ほかの yaw の上下のつなぐ動画と、yaw 0 以外のマスは使わない (回転動画のフレームと絵が違う)
- 眼鏡なしの絵は、キーを 6x6 のシートに並べて Nano Banana 3 で消す (mids.py と同じ)

  sheet:   キーのフレームを out/orbit-keys/orig/ に書き、シート out/orbit-keys/sheet-N.png を作る
  cut:     眼鏡を消したシートを (sheet-1, sheet-2, ... の順に) 切って out/orbit-keys/ng/ に書く
  sources: out/orbit-keys/sources.json を書く (007 の layers.py / bundle.py の入力)

例 (リポジトリのルートで):
  uv run experiments/009-dense-flow/build/orbits.py sheet
  for n in 1 2; do uv run tools/gen_image.py -m google/gemini-nano-banana-3 \\
      -i experiments/009-dense-flow/out/orbit-keys/sheet-$n.png \\
      --prompt-file experiments/009-dense-flow/prompts/remove-glasses-sheet.txt --aspect-ratio 1:1 --resolution 4K \\
      --name orbit-ng-$n -o experiments/009-dense-flow/out/gen; done
  uv run experiments/009-dense-flow/build/orbits.py cut --sheet <sheet-1 の出力> <sheet-2 の出力>
  uv run experiments/009-dense-flow/build/orbits.py sources
"""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

import cv2
import numpy as np

EXP = Path(__file__).resolve().parent.parent
REPO = EXP.parent.parent
SRC008 = REPO / "experiments/008-grid-keys/out/sources.json"
CELLS = REPO / "experiments/008-grid-keys/out/cells"
OUT = EXP / "out/orbit-keys"
COLS, C, LINE = (
    6,
    640,
    3,
)  # シートの列数、マスの大きさ、区切りの線の太さ (mids.py と同じ)
PITCHES = (10, 20, -10, -20)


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


def video_of(pitch: int) -> Path:
    found = sorted((EXP / "out/videos").glob(f"*-orbit-p{pitch:+d}.mp4"))
    if not found:
        raise SystemExit(f"pitch {pitch:+d} の回転動画が無い (build/gen_orbit.py)")
    return found[-1]  # 作り直したら新しい方


def keys(max_yaw: int, size: int) -> list[dict]:
    """上下の段のキー (yaw 0 はマスなので除く)。左 (yaw −5, −10, ...) と右 (+5, +10, ...) の順"""
    out = []
    n = max_yaw // 5
    for p in PITCHES:
        fr = extract(video_of(p), EXP / "out/frames" / video_of(p).stem, size)
        for side in (-1, 1):
            for k in range(1, n + 1):
                i = k if side < 0 else len(fr) - 1 - k  # 末尾 (72 番) は先頭と同じ向き
                out.append(
                    {
                        "id": f"orbit-p{p:+03d}/{i:04d}",
                        "orig": rel(fr[i]),
                        "pose": [float(side * 5 * k), float(p)],
                        "key": True,
                    }
                )
    return out


def safe(fid: str) -> str:
    return fid.replace("/", "_")


def cmd_sheet(a) -> None:
    ks = keys(a.max_yaw, json.loads(SRC008.read_text())["size"])
    (OUT / "orig").mkdir(parents=True, exist_ok=True)
    per = COLS * COLS
    for s in range(0, len(ks), per):
        part = ks[s : s + per]
        rows = (len(part) + COLS - 1) // COLS
        sheet = np.full((rows * C, COLS * C, 3), 255, np.uint8)
        for j, f in enumerate(part):
            img = cv2.imread(str(REPO / f["orig"]))
            cv2.imwrite(str(OUT / "orig" / f"{safe(f['id'])}.png"), img)
            r, c = divmod(j, COLS)
            sheet[r * C : (r + 1) * C, c * C : (c + 1) * C] = cv2.resize(
                img, (C, C), interpolation=cv2.INTER_AREA
            )
        for k in range(1, COLS):
            cv2.line(sheet, (k * C, 0), (k * C, sheet.shape[0]), (200, 200, 200), LINE)
        for k in range(1, rows):
            cv2.line(sheet, (0, k * C), (sheet.shape[1], k * C), (200, 200, 200), LINE)
        path = OUT / f"sheet-{s // per + 1}.png"
        cv2.imwrite(str(path), sheet)
        print(f"{len(part)} keys -> {path}")
    (OUT / "keys.json").write_text(json.dumps(ks, indent=1))


def cmd_cut(a) -> None:
    ks = json.loads((OUT / "keys.json").read_text())
    size = json.loads(SRC008.read_text())["size"]
    per = COLS * COLS
    (OUT / "ng").mkdir(parents=True, exist_ok=True)
    pad = 6  # 区切りの線をマスに入れない。縁は内側の画素で埋める
    for n, path in enumerate(a.sheet):
        part = ks[n * per : (n + 1) * per]
        sheet = cv2.imread(path)
        rows = (len(part) + COLS - 1) // COLS
        sy, sx = sheet.shape[0] / (rows * C), sheet.shape[1] / (COLS * C)
        for j, f in enumerate(part):
            r, c = divmod(j, COLS)
            cell = sheet[
                round(r * C * sy) : round((r + 1) * C * sy),
                round(c * C * sx) : round((c + 1) * C * sx),
            ]
            cell = cv2.resize(cell, (size, size), interpolation=cv2.INTER_LANCZOS4)
            cell = cv2.copyMakeBorder(
                cell[pad:-pad, pad:-pad], pad, pad, pad, pad, cv2.BORDER_REPLICATE
            )
            cv2.imwrite(str(OUT / "ng" / f"{safe(f['id'])}.png"), cell)
            orig = cv2.imread(str(OUT / "orig" / f"{safe(f['id'])}.png"))
            # 眼鏡の外のずれ (色の差)。大きければシートがマスを崩している
            print(
                f"{f['id']} pose={f['pose']} MAE={np.abs(cell.astype(int) - orig.astype(int)).mean():.1f}"
            )


def cmd_sources(a) -> None:
    src = json.loads(SRC008.read_text())
    ks = json.loads((OUT / "keys.json").read_text())
    for f in ks:
        ng = OUT / "ng" / f"{safe(f['id'])}.png"
        if not ng.exists():
            raise SystemExit(f"{ng} が無い (sheet → 眼鏡を消す → cut を先に)")
        f["ng"] = rel(ng)
    clips = [
        c
        for c in src["clips"]
        if c["name"].startswith("orbit") or c["name"] in ("grid-up+0", "grid-down+0")
    ]
    for p in PITCHES:
        seed = f"grid/p{p:+03d}_y+00"
        row = [f for f in ks if f["pose"][1] == p]
        for side, name in ((-1, "left"), (1, "right")):
            fr = sorted(
                (f for f in row if f["pose"][0] * side > 0),
                key=lambda f: abs(f["pose"][0]),
            )
            clips.append(
                {"name": f"orbit-p{p:+03d}-{name}", "seed": seed, "frames": fr}
            )
    data = {**src, "clips": clips}
    out = OUT / "sources.json"
    out.write_text(json.dumps(data, ensure_ascii=False, indent=1))
    for c in clips:
        kk = [f["id"] for f in c["frames"] if f.get("key", True)]
        print(f"{c['name']}: {len(c['frames'])} frames, {len(kk)} keys")


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("sheet")
    p.add_argument("--max-yaw", type=int, default=45)
    p = sub.add_parser("cut")
    p.add_argument("--sheet", nargs="+", required=True)
    sub.add_parser("sources")
    a = ap.parse_args()
    {"sheet": cmd_sheet, "cut": cmd_cut, "sources": cmd_sources}[a.cmd](a)


if __name__ == "__main__":
    main()
