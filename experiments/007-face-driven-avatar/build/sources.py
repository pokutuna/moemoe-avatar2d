# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["numpy", "opencv-python"]
# ///
"""素材の動画をフレームに展開し、どのフレームをどの向き (yaw, pitch) のキーにするかを out/sources.json に書く。

素材は「クリップ」の並び。クリップは正面 (0, 0) のフレームから外へ向かう順にフレームを並べたもの。
目・口は正面のフレームでヒントの位置から選び、クリップの順にたどる。

- orbit: 360° 回転動画 (`--orbit`) と、その眼鏡を消した版 (`--orbit-ng`)。正面から左右へ 1 本ずつ、計 2 クリップ
- pitch (上下の向き) のクリップはまだ無い。pose の 2 つめ (pitch) が 0 でないフレームを clips に足せば、
  bundle.py は (yaw, pitch) の三角形でつなぎ、ビューアもそれで混ぜる (README の「上下の向き」を参照)

例:
  uv run experiments/007-face-driven-avatar/build/sources.py \\
      --orbit imgs/yokko-orbit.mp4 \\
      --orbit-ng experiments/006-ai-part-removal/media/flux-video-edit-glasses.mp4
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


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--orbit", required=True)
    ap.add_argument("--orbit-ng", required=True, help="眼鏡を消した回転動画")
    ap.add_argument("--loop", type=int, default=72, help="360° に当たるフレーム数")
    ap.add_argument("--max-yaw", type=float, default=80)
    ap.add_argument(
        "--eyes", default="266,385;490,385", help="正面の瞳のおおよその位置 (画面左;右)"
    )
    ap.add_argument("--mouth", default="370,515", help="正面の口のおおよその位置")
    args = ap.parse_args()

    orig = OUT / "frames" / "orbit"
    ng = OUT / "frames" / "orbit-ng"
    n = extract(args.orbit, orig)
    extract(args.orbit_ng, ng)
    step = 360 / args.loop
    k = int(args.max_yaw // step)

    def frame(i: int) -> dict:
        # 動画はフレームが進むと画面の左を向く (yaw -)。002 と同じ向き
        yaw = -i * step if i <= args.loop // 2 else (args.loop - i) * step
        return {
            "id": f"orbit/{i:04d}",
            "orig": str((orig / f"{i:04d}.png").relative_to(REPO)),
            "ng": str((ng / f"{i:04d}.png").relative_to(REPO)),
            "pose": [round(yaw, 3), 0.0],
        }

    clips = [
        {"name": "orbit-left", "frames": [frame(i) for i in range(0, k + 1)]},
        {
            "name": "orbit-right",
            "frames": [frame((args.loop - i) % args.loop) for i in range(0, k + 1)],
        },
    ]
    save_json(
        OUT / "sources.json",
        {
            "size": 768,
            "hints": {
                "eyes": [list(map(float, h.split(","))) for h in args.eyes.split(";")],
                "mouth": list(map(float, args.mouth.split(","))),
            },
            "clips": clips,
            "frames_in_video": n,
        },
    )
    print(f"clips: {[c['name'] for c in clips]}, keys/clip: {k + 1}")


if __name__ == "__main__":
    main()
