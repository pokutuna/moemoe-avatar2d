"""OpenRouter の Image API で画像を作り、出力の横に生成条件の JSON を残す。

例:
  uv run tools/gen_image.py -i imgs/yokko-gen.png -p "Turn her head 30 degrees to her left ..." --name yaw30
  uv run tools/gen_image.py -m openai/gpt-image-2.5-flare -i a.png -i b.png --prompt-file prompt.txt
"""

from __future__ import annotations

import argparse
import base64
import json
import mimetypes
import sys
import time
from pathlib import Path

import genlib

DEFAULT_MODEL = "google/gemini-nano-banana-2.1"


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("-p", "--prompt")
    ap.add_argument("--prompt-file")
    ap.add_argument(
        "-i",
        "--input",
        action="append",
        default=[],
        help="参照画像 (複数可、渡した順に送る)",
    )
    ap.add_argument("-m", "--model", default=DEFAULT_MODEL)
    ap.add_argument("--aspect-ratio", default="1:1")
    ap.add_argument("--resolution", help="1K / 2K / 4K など。モデルが対応するものだけ")
    ap.add_argument("--seed", type=int, help="対応するモデルだけ")
    ap.add_argument("--name", default="img", help="出力ファイル名に付ける短い名前")
    ap.add_argument("-o", "--out-dir", help="既定: outputs/images")
    ap.add_argument(
        "--dry-run", action="store_true", help="送らずにリクエストを表示する"
    )
    args = ap.parse_args()

    prompt = genlib.read_prompt(args.prompt, args.prompt_file)
    inputs = [Path(p) for p in args.input]
    for p in inputs:
        if not p.is_file():
            sys.exit(f"入力が見つかりません: {p}")

    body: dict = {
        "model": args.model,
        "prompt": prompt,
        "aspect_ratio": args.aspect_ratio,
    }
    if args.resolution:
        body["resolution"] = args.resolution
    if args.seed is not None:
        body["seed"] = args.seed
    if inputs:
        body["input_references"] = [
            {"type": "image_url", "image_url": {"url": genlib.data_url(p)}}
            for p in inputs
        ]

    if args.dry_run:
        shown = (
            {**body, "input_references": [genlib.rel(p) for p in inputs]}
            if inputs
            else body
        )
        print(json.dumps(shown, ensure_ascii=False, indent=2))
        return

    started = time.time()
    res = genlib.request("POST", "/images", body)
    elapsed = round(time.time() - started, 1)

    out = genlib.out_dir("images", args.out_dir)
    base = f"{genlib.stamp()}-{args.name}"
    files = []
    for i, item in enumerate(res.get("data", [])):
        ext = mimetypes.guess_extension(item.get("media_type") or "image/png") or ".png"
        path = out / (f"{base}{ext}" if i == 0 else f"{base}-{i}{ext}")
        path.write_bytes(base64.b64decode(item["b64_json"]))
        files.append(genlib.rel(path))
    if not files:
        sys.exit(f"画像が返りませんでした: {json.dumps(res)[:1000]}")

    usage = res.get("usage") or {}
    record = {
        "kind": "image",
        "created": genlib.stamp(),
        "model": args.model,
        "prompt": prompt,
        "params": {
            k: v
            for k, v in body.items()
            if k not in ("model", "prompt", "input_references")
        },
        "inputs": [genlib.describe_input(p) for p in inputs],
        "outputs": files,
        "cost_usd": usage.get("cost"),
        "usage": usage,
        "elapsed_sec": elapsed,
    }
    genlib.write_record(out / f"{base}.json", record)
    for f in files:
        print(f)
    print(f"cost: ${usage.get('cost')}  ({elapsed}s)")


if __name__ == "__main__":
    main()
