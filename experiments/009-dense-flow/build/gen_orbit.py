# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["gradio_client"]
# ///
"""1 枚の絵から 360° 回る動画を作る (MiniMax H3 + 360° Orbit LoRA の Hugging Face Space)。

007 の回転動画 (imgs/yokko-orbit.mp4) と同じ作り方を、008 の上下の段のマス (yaw 0) から回す。
LoRA は OpenRouter では使えないので、Space (pablodawson/minimax-h3-360-orbit) を gradio_client で呼ぶ。
GPU は呼び出した HF アカウントの ZeroGPU の割り当てから使われる (~/.cache/huggingface/token)。

例 (リポジトリのルートで):
  uv run experiments/009-dense-flow/build/gen_orbit.py experiments/008-grid-keys/out/cells/orig/p+10_y+00.png \\
      --name orbit-p+10
"""

from __future__ import annotations

import argparse
import json
import shutil
import time
from datetime import datetime
from pathlib import Path

from gradio_client import Client, handle_file

EXP = Path(__file__).resolve().parent.parent
SPACE = "pablodawson/minimax-h3-360-orbit"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("image")
    ap.add_argument("--name", required=True)
    ap.add_argument("--seed", type=int, default=904231)  # Space の既定
    ap.add_argument("--steps", type=int, default=28)
    ap.add_argument("--duration", type=float, default=3)  # 73 フレーム
    ap.add_argument("-o", "--out-dir", default=str(EXP / "out/videos"))
    a = ap.parse_args()

    out = Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    stem = f"{datetime.now():%Y%m%d-%H%M%S}-{a.name}"
    params = {
        "canvas": "768x768 · 1:1 full",
        "steps": a.steps,
        "seed": a.seed,
        "lora_scale": 1.0,
        "duration": a.duration,
    }
    t = time.time()
    video, info = Client(SPACE).predict(
        handle_file(a.image), **params, api_name="/orbit"
    )
    path = video["video"] if isinstance(video, dict) else video
    dest = out / f"{stem}.mp4"
    shutil.copy(path, dest)
    (out / f"{stem}.json").write_text(
        json.dumps(
            {"space": SPACE, "image": a.image, **params, "info": info},
            ensure_ascii=False,
            indent=1,
        )
    )
    print(dest, f"({time.time() - t:.0f}s)")
    print(info)


if __name__ == "__main__":
    main()
