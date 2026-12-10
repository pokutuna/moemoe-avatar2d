# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["numpy", "opencv-python"]
# ///
"""シートから切ったキー (out/cells) と、その間をつなぐ動画 (out/videos) を、007 の sources.json の形にまとめる。

007 の layers.py / bundle.py / ビューアをそのまま使う (AVATAR_OUT=../008-grid-keys/out)。

- orbit-left / orbit-right: 007 の sources.json のものをそのまま使う (中段 = 回転動画の実フレーム、yaw ±60° まで)
- grid-<up|down><yaw>: 列ごとに、回転動画のフレーム (seed) → 動画 → ±10° のマス → 動画 → ±20° のマス。
  マスだけが key: true。動画のフレームは対応点と瞳・口をたどるためだけに使う (key: false)。
  動画の先頭と末尾はマスとほぼ同じ絵なので、先頭と末尾のフレームは使わずマスで置き換える
- --hop direct: 動画を使わず、seed → ±10° のマス → ±20° のマスを直接つなぐ (隣のマスへ LK で 1 歩)。
  --hop video でも、つなぐ動画が無い区間は direct にする

例 (リポジトリのルートで):
  uv run experiments/008-grid-keys/build/sources.py
"""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

EXP = Path(__file__).resolve().parent.parent
REPO = EXP.parent.parent
SRC007 = REPO / "experiments/007-face-driven-avatar/out/sources.json"


def rel(p: Path) -> str:
    return str(p.resolve().relative_to(REPO))


def extract(video: Path, dest: Path, size: int) -> list[Path]:
    dest.mkdir(parents=True, exist_ok=True)
    if not any(dest.glob("*.png")):
        subprocess.run(
            ["ffmpeg", "-v", "error", "-i", str(video), "-vf", f"scale={size}:{size}:flags=lanczos",
             "-start_number", "0", str(dest / "%04d.png")],
            check=True,
        )
    return sorted(dest.glob("*.png"))


def video_of(yaw: int, p0: int, p1: int) -> Path | None:
    name = f"br-y{yaw:+03d}-p{p0:+03d}-p{p1:+03d}"
    found = sorted((EXP / "out/videos").glob(f"*-{name}.mp4"))
    return found[-1] if found else None  # 作り直したら新しい方


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--yaws", default="-30,-15,0,15,30")
    ap.add_argument("--pitches", default="10,20", help="上下それぞれのマスの pitch (中段から外へ)")
    ap.add_argument("--every", type=int, default=2, help="動画のフレームをたどる間隔")
    ap.add_argument("--hop", choices=["video", "direct"], default="video", help="隣のマスへのつなぎ方")
    ap.add_argument("--out", default=str(EXP / "out"))
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    src = json.loads(SRC007.read_text())
    orbit = [c for c in src["clips"] if c["name"].startswith("orbit")]
    clips = list(orbit)
    cells = EXP / "out/cells"
    for yaw in [int(v) for v in a.yaws.split(",")]:
        seed = f"orbit/{round(-yaw / 5) % 72:04d}"
        for d, sign in (("up", 1), ("down", -1)):
            name = f"grid-{d}{yaw:+d}"
            frames = []
            prev = 0
            for p in [sign * int(v) for v in a.pitches.split(",")]:
                vid = video_of(yaw, prev, p) if a.hop == "video" else None
                if a.hop == "video" and vid is None:
                    print(f"動画が無いので直接つなぐ: yaw {yaw} pitch {prev} -> {p}")
                fr = extract(vid, EXP / "out/frames" / vid.stem, src["size"]) if vid else []
                for i in range(1, len(fr) - 1, a.every):
                    frames.append({"id": f"{name}/{vid.stem[-14:]}-{i:04d}", "orig": rel(fr[i]),
                                   "pose": [float(yaw), 0.0], "key": False})
                k = f"p{p:+03d}_y{yaw:+03d}"
                frames.append({"id": f"grid/{k}", "orig": rel(cells / "orig" / f"{k}.png"),
                               "ng": rel(cells / "ng" / f"{k}.png"), "pose": [float(yaw), float(p)],
                               "key": True})
                prev = p
            clips.append({"name": name, "seed": seed, "frames": frames})
    data = {**src, "clips": clips}
    (out / "sources.json").write_text(json.dumps(data, ensure_ascii=False, indent=1))
    for c in clips:
        keys = [f["id"] for f in c["frames"] if f.get("key", True)]
        print(f"{c['name']}: {len(c['frames'])} frames, {len(keys)} keys, last {keys[-1]}")


if __name__ == "__main__":
    main()
