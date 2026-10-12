"""動画からフレームを抜き出す (ffmpeg のラッパー)。並べた一覧画像も作れる。

例:
  uv run tools/frames.py imgs/yokko-orbit.mp4 --frames 0,3,6,66,69,72
  uv run tools/frames.py imgs/yokko-orbit.mp4 --every 3 --sheet 5
  uv run tools/frames.py imgs/yokko-orbit.mp4 --info
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import genlib


def probe(video: Path) -> dict:
    out = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-count_frames",
            "-show_entries",
            "stream=width,height,r_frame_rate,nb_read_frames,duration",
            "-of",
            "json",
            str(video),
        ],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    return json.loads(out)["streams"][0]


def extract(video: Path, indices: list[int], dest: Path) -> list[Path]:
    """フレーム番号 (0 始まり) を指定して PNG で書き出す。"""
    expr = "+".join(f"eq(n\\,{i})" for i in indices)
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-y",
                "-i",
                str(video),
                "-vf",
                f"select='{expr}'",
                "-fps_mode",
                "vfr",
                f"{tmp}/%04d.png",
            ],
            check=True,
        )
        got = sorted(Path(tmp).glob("*.png"))
        if len(got) != len(indices):
            sys.exit(
                f"{len(indices)} 枚を指定したが {len(got)} 枚しか取れませんでした (範囲外の番号?)"
            )
        paths = []
        for i, src in zip(sorted(indices), got):
            path = dest / f"{video.stem}-f{i:04d}.png"
            shutil.move(src, path)
            paths.append(path)
    return paths


def sheet(paths: list[Path], cols: int, dest: Path, width: int = 256) -> None:
    rows = (len(paths) + cols - 1) // cols
    inputs = sum((["-i", str(p)] for p in paths), [])
    scaled = "".join(f"[{i}:v]scale={width}:-1[s{i}];" for i in range(len(paths)))
    # 正方形でない動画でも崩れないよう、高さも width 基準で並べる (はみ出しは切れる)
    layout = "|".join(
        f"{(i % cols) * width}_{(i // cols) * width}" for i in range(len(paths))
    )
    labels = "".join(f"[s{i}]" for i in range(len(paths)))
    filt = f"{scaled}{labels}xstack=inputs={len(paths)}:layout={layout}:fill=white"
    if len(paths) == 1:
        filt = f"[0:v]scale={width}:-1"
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-y",
            *inputs,
            "-filter_complex",
            filt,
            "-frames:v",
            "1",
            str(dest),
        ],
        check=True,
    )
    print(f"sheet: {genlib.rel(dest)} ({cols}x{rows}, 左上から番号順)")


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("video")
    ap.add_argument("--frames", help="カンマ区切りのフレーム番号 (0 始まり)")
    ap.add_argument("--every", type=int, help="N フレームごと")
    ap.add_argument(
        "--sheet",
        type=int,
        metavar="COLS",
        help="抜いたフレームを COLS 列で並べた一覧画像も作る",
    )
    ap.add_argument(
        "--info", action="store_true", help="解像度・fps・フレーム数を表示して終わる"
    )
    ap.add_argument("-o", "--out-dir", help="既定: outputs/frames/<動画名>")
    args = ap.parse_args()

    video = Path(args.video)
    if not video.is_file():
        sys.exit(f"動画が見つかりません: {video}")
    info = probe(video)
    total = int(info["nb_read_frames"])
    if args.info:
        print(json.dumps(info, indent=2))
        return

    if args.frames:
        indices = sorted({int(x) for x in args.frames.split(",")})
    elif args.every:
        indices = list(range(0, total, args.every))
    else:
        sys.exit("--frames か --every を指定してください")
    if indices[-1] >= total:
        sys.exit(f"フレーム番号は 0〜{total - 1} です")

    dest = genlib.out_dir(f"frames/{video.stem}", args.out_dir)
    paths = extract(video, indices, dest)
    for p in paths:
        print(genlib.rel(p))
    if args.sheet:
        sheet(paths, args.sheet, dest / f"{video.stem}-sheet.png")


if __name__ == "__main__":
    main()
