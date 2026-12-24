# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["numpy", "opencv-python"]
# ///
"""素材の動画をフレームに展開し、どのフレームをどの向き (yaw, pitch) のキーにするかを out/sources.json に書く。

素材は「クリップ」の並び。クリップは正面 (0, 0) のフレームから外へ向かう順にフレームを並べたもの。
目・口は正面のフレームでヒントの位置から選び、クリップの順にたどる。

- orbit: 360° 回転動画 (`--orbit`) と、その眼鏡を消した版 (`--orbit-ng`)。正面から左右へ 1 本ずつ、計 2 クリップ
- tilt: 回転動画の 1 フレームを先頭に固定して上・下を向かせた動画 (`--tilt`、何本でも)。先頭から
  `--tilt-every` おきのフレームを並べ、瞳と口をたどるのに使う。キーにするのは向き終えたフレーム (既定 3 秒目) 1 枚だけで、
  pose は (先頭の yaw, ±`--tilt-pitch`)。途中のフレームは key: false (たどるだけ)。
  たどり始めは同じ yaw の回転動画のフレーム (seed) で見つけた瞳と口の位置
  bundle.py は pitch が 0 でないキーがあると (yaw, pitch) の三角形でつなぎ、ビューアもそれで混ぜる

例:
  uv run experiments/007-face-driven-avatar/build/sources.py \\
      --orbit imgs/yokko-orbit.mp4 \\
      --orbit-ng experiments/006-ai-part-removal/media/flux-video-edit-glasses.mp4 \\
      --tilt up,0,<上を向く動画>,<その眼鏡なし版> --tilt down,-30,<下を向く動画>,<眼鏡なし版>
"""

from __future__ import annotations

import argparse
import subprocess
from pathlib import Path

from common import OUT, REPO, save_json


def extract(video: str, dest: Path) -> int:
    dest.mkdir(parents=True, exist_ok=True)
    if not any(dest.glob("*.png")):
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-i",
                str(REPO / video),
                "-start_number",
                "0",
                str(dest / "%04d.png"),
            ],
            check=True,
        )
    return len(list(dest.glob("*.png")))


def video_fps(path: Path) -> float:
    r = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=r_frame_rate",
            "-of",
            "csv=p=0",
            str(path),
        ],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    a, b = r.split("/")
    return float(a) / float(b)


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--orbit", required=True)
    ap.add_argument("--orbit-ng", required=True, help="眼鏡を消した回転動画")
    ap.add_argument(
        "--orbit-faceless",
        help="顔の部品 (瞳・眉・口) と眼鏡を消した回転動画。渡すと土台をこれから作り、部品を消さない (010)",
    )
    ap.add_argument(
        "--orbit-faceless-glasses",
        help="顔の部品だけを消し、眼鏡を残した回転動画。--orbit-faceless との差で眼鏡の層を作る (010)",
    )
    ap.add_argument(
        "--tilt-faceless",
        action="append",
        default=[],
        help="上下を向く動画ののっぺらぼう版: 向き(up|down),先頭の yaw,部品と眼鏡を消した動画,部品だけ消した動画 (010)",
    )
    ap.add_argument("--loop", type=int, default=72, help="360° に当たるフレーム数")
    ap.add_argument("--max-yaw", type=float, default=80)
    ap.add_argument(
        "--eyes", default="266,385;490,385", help="正面の瞳のおおよその位置 (画面左;右)"
    )
    ap.add_argument("--mouth", default="370,515", help="正面の口のおおよその位置")
    ap.add_argument(
        "--nose",
        action="store_true",
        help="口の線とつながった、線より太い鼻がある (動物など)。layers.py が鼻を土台に残し、口だけを消す",
    )
    ap.add_argument(
        "--tilt",
        action="append",
        default=[],
        help="上下を向く動画: 向き(up|down),先頭の yaw,動画,眼鏡なしの動画[,キーにするフレーム番号]",
    )
    ap.add_argument(
        "--tilt-pitch", type=float, default=20, help="向き終えたフレームの pitch (度)"
    )
    ap.add_argument("--tilt-every", type=int, default=2, help="たどるフレームの間隔")
    ap.add_argument(
        "--tilt-key-sec", type=float, default=3.0, help="キーにするフレームの時刻 (秒)"
    )
    args = ap.parse_args()

    orig = OUT / "frames" / "orbit"
    ng = OUT / "frames" / "orbit-ng"
    n = extract(args.orbit, orig)
    extract(args.orbit_ng, ng)
    if bool(args.orbit_faceless) != bool(args.orbit_faceless_glasses):
        ap.error("--orbit-faceless と --orbit-faceless-glasses は両方渡す")
    fl = OUT / "frames" / "orbit-fl"
    flg = OUT / "frames" / "orbit-flg"
    if args.orbit_faceless:
        extract(args.orbit_faceless, fl)
        extract(args.orbit_faceless_glasses, flg)
    step = 360 / args.loop
    k = int(args.max_yaw // step)

    def frame(i: int) -> dict:
        # 動画はフレームが進むと画面の左を向く (yaw -)。002 と同じ向き
        yaw = -i * step if i <= args.loop // 2 else (args.loop - i) * step
        f = {
            "id": f"orbit/{i:04d}",
            "orig": str((orig / f"{i:04d}.png").relative_to(REPO)),
            "ng": str((ng / f"{i:04d}.png").relative_to(REPO)),
            "pose": [round(yaw, 3), 0.0],
        }
        if args.orbit_faceless:
            f["fl"] = str((fl / f"{i:04d}.png").relative_to(REPO))
            f["flg"] = str((flg / f"{i:04d}.png").relative_to(REPO))
        return f

    clips = [
        {"name": "orbit-left", "frames": [frame(i) for i in range(0, k + 1)]},
        {
            "name": "orbit-right",
            "frames": [frame((args.loop - i) % args.loop) for i in range(0, k + 1)],
        },
    ]
    faceless = {}
    for spec in args.tilt_faceless:
        direction, yaw, v_fl, v_flg = spec.split(",")
        faceless[f"tilt-{direction}{float(yaw):+.0f}"] = (v_fl, v_flg)
    for spec in args.tilt:
        direction, yaw, video, video_ng, *rest = spec.split(",")
        yaw = float(yaw)
        assert direction in ("up", "down"), spec
        name = f"tilt-{direction}{yaw:+.0f}"
        t_orig = OUT / "frames" / name
        t_ng = OUT / "frames" / f"{name}-ng"
        nt = extract(video, t_orig)
        nt_ng = extract(video_ng, t_ng)
        fps = video_fps(REPO / video)
        key = int(rest[0]) if rest else round(args.tilt_key_sec * fps)
        key = min(key, nt - 1)
        pitch = args.tilt_pitch if direction == "up" else -args.tilt_pitch
        # 眼鏡なし版はフレーム数が違うことがある (FLUX Video Edit は 80 → 81)。
        # 差が 2 以下なら同じ番号どうし (先頭がそろう)、それより大きければ時刻の比で対応させる
        def match(n_other):
            if abs(n_other - nt) <= 2:
                return lambda i: min(n_other - 1, i)
            return lambda i: min(n_other - 1, round(i * (n_other - 1) / max(1, nt - 1)))

        ng_of = match(nt_ng)
        seed_i = round(-yaw / step) % args.loop
        if name in faceless:
            # のっぺらぼう版も元の動画を編集したもの。眼鏡なし版と同じ規則でフレームを対応させる
            t_fl, t_flg = OUT / "frames" / f"{name}-fl", OUT / "frames" / f"{name}-flg"
            fl_of = match(extract(faceless[name][0], t_fl))
            flg_of = match(extract(faceless[name][1], t_flg))
        tf = []
        for i in list(range(0, key, args.tilt_every)) + [key]:
            tf.append(
                {
                    "id": f"{name}/{i:04d}",
                    "orig": str((t_orig / f"{i:04d}.png").relative_to(REPO)),
                    "ng": str((t_ng / f"{ng_of(i):04d}.png").relative_to(REPO)),
                    "pose": [yaw, pitch if i == key else 0.0],
                    "key": i == key,
                }
            )
            if name in faceless:
                tf[-1]["fl"] = str((t_fl / f"{fl_of(i):04d}.png").relative_to(REPO))
                tf[-1]["flg"] = str((t_flg / f"{flg_of(i):04d}.png").relative_to(REPO))
        clips.append({"name": name, "seed": f"orbit/{seed_i:04d}", "frames": tf})

    save_json(
        OUT / "sources.json",
        {
            "size": 768,
            "hints": {
                "eyes": [list(map(float, h.split(","))) for h in args.eyes.split(";")],
                "mouth": list(map(float, args.mouth.split(","))),
                **({"nose": True} if args.nose else {}),
            },
            "clips": clips,
            "frames_in_video": n,
        },
    )
    for c in clips:
        keys = [f for f in c["frames"] if f.get("key", True)]
        print(
            f"{c['name']}: {len(c['frames'])} frames, keys {[f['id'] + str(f['pose']) for f in keys][-1:]} ({len(keys)})"
        )


if __name__ == "__main__":
    main()
