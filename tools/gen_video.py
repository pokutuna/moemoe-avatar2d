"""OpenRouter の Video API で動画を作る / 編集し、出力の横に生成条件の JSON を残す。

ジョブを投げて、終わるまで待ってから動画を取る。入力の動画・画像は data URL で送る。

例:
  uv run tools/gen_video.py -m black-forest-labs/flux-video-edit -v https://.../orbit.mp4 \\
      --prompt-file prompt.txt --name no-glasses
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import genlib

DEFAULT_MODEL = "black-forest-labs/flux-video-edit"
DONE = ("completed", "failed", "cancelled", "expired")


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("-p", "--prompt")
    ap.add_argument("--prompt-file")
    ap.add_argument(
        "-v", "--video", action="append", default=[], help="入力動画 (複数可)"
    )
    ap.add_argument(
        "-i", "--image", action="append", default=[], help="参照画像 (複数可)"
    )
    ap.add_argument("--first-frame", help="先頭フレームに固定する画像 (frame_images)")
    ap.add_argument("--last-frame", help="末尾フレームに固定する画像 (frame_images)")
    ap.add_argument(
        "--no-audio", action="store_true", help="generate_audio: false を送る"
    )
    ap.add_argument("-m", "--model", default=DEFAULT_MODEL)
    ap.add_argument("--aspect-ratio")
    ap.add_argument("--resolution")
    ap.add_argument("--duration", type=int)
    ap.add_argument("--seed", type=int, help="対応するモデルだけ")
    ap.add_argument("--name", default="vid", help="出力ファイル名に付ける短い名前")
    ap.add_argument("-o", "--out-dir", help="既定: outputs/videos")
    ap.add_argument("--poll", type=float, default=10, help="状態を見る間隔 (秒)")
    ap.add_argument(
        "--dry-run", action="store_true", help="送らずにリクエストを表示する"
    )
    args = ap.parse_args()

    prompt = genlib.read_prompt(args.prompt, args.prompt_file)
    urls = [v for v in args.video if v.startswith("https://")]
    videos = [Path(p) for p in args.video if not p.startswith("https://")]
    images = [Path(p) for p in args.image]
    frames = [
        (Path(p), kind)
        for p, kind in ((args.first_frame, "first_frame"), (args.last_frame, "last_frame"))
        if p
    ]
    for p in videos + images + [f for f, _ in frames]:
        if not p.is_file():
            sys.exit(f"入力が見つかりません: {p}")

    body: dict = {"model": args.model, "prompt": prompt}
    for k in ("aspect_ratio", "resolution", "duration", "seed"):
        if getattr(args, k) is not None:
            body[k] = getattr(args, k)
    refs = [{"type": "video_url", "video_url": {"url": u}} for u in urls] + [
        {"type": "video_url", "video_url": {"url": genlib.data_url(p)}} for p in videos
    ] + [
        {"type": "image_url", "image_url": {"url": genlib.data_url(p)}} for p in images
    ]
    if refs:
        body["input_references"] = refs
    if frames:
        body["frame_images"] = [
            {"type": "image_url", "image_url": {"url": genlib.data_url(p)}, "frame_type": k}
            for p, k in frames
        ]
    if args.no_audio:
        body["generate_audio"] = False

    if args.dry_run:
        shown = {
            **body,
            "input_references": urls + [genlib.rel(p) for p in videos + images],
            "frame_images": [f"{k}: {genlib.rel(p)}" for p, k in frames],
        }
        print(json.dumps(shown, ensure_ascii=False, indent=2))
        return

    started = time.time()
    job = genlib.request("POST", "/videos", body)
    print(f"job {job.get('id')} {job.get('status')}", flush=True)
    while job.get("status") not in DONE:
        time.sleep(args.poll)
        job = genlib.request("GET", f"/videos/{job['id']}")
        print(f"  {round(time.time() - started)}s {job.get('status')}", flush=True)
    elapsed = round(time.time() - started, 1)

    out = genlib.out_dir("videos", args.out_dir)
    base = f"{genlib.stamp()}-{args.name}"
    files = []
    if job["status"] == "completed":
        for i in range(max(len(job.get("unsigned_urls") or []), 1)):
            path = out / (f"{base}.mp4" if i == 0 else f"{base}-{i}.mp4")
            genlib.download(f"/videos/{job['id']}/content?index={i}", path)
            files.append(genlib.rel(path))

    usage = job.get("usage") or {}
    record = {
        "kind": "video",
        "created": genlib.stamp(),
        "model": args.model,
        "prompt": prompt,
        "params": {
            k: v
            for k, v in body.items()
            if k not in ("model", "prompt", "input_references", "frame_images")
        },
        "inputs": [{"url": u} for u in urls]
        + [genlib.describe_input(p) for p in videos + images]
        + [{**genlib.describe_input(p), "frame_type": k} for p, k in frames],
        "outputs": files,
        "status": job["status"],
        "error": job.get("error"),
        "job_id": job.get("id"),
        "cost_usd": usage.get("cost"),
        "usage": usage,
        "elapsed_sec": elapsed,
    }
    genlib.write_record(out / f"{base}.json", record)
    if job["status"] != "completed":
        sys.exit(f"{job['status']}: {job.get('error')}")
    for f in files:
        print(f)
    print(f"cost: ${usage.get('cost')}  ({elapsed}s)")


if __name__ == "__main__":
    main()
