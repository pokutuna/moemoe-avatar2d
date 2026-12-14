# /// script
# requires-python = ">=3.12"
# dependencies = ["pillow"]
# ///
"""束の生成物を、キーごとに並べた一覧にする。自動の検査 (layers.py の汚れの数など) が外れたときに、
どの段 (生成・眼鏡を消す・部品を消す) で崩れたかを切り分けるための道具。流れの中で人が合否を決める所ではない。

キーごとに 4 枚を横に並べる: 生成したフレーム / 眼鏡を消した絵 (生成) / 土台 (目・眉・口を消した絵) / 土台 + 眼鏡の層。
顔の周りだけを切り出す。pitch の段ごとに 1 枚の一覧を書く。

    uv run experiments/009-dense-flow/build/review.py \
        --bundle experiments/009-dense-flow/out/orbit-keys-yaw-dist/bundle \
        --sources experiments/009-dense-flow/out/orbit-keys-yaw/sources.json \
        --out experiments/009-dense-flow/out/orbit-keys-yaw-dist/review
"""

import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[3]
FONT = "/System/Library/Fonts/ヒラギノ角ゴシック W3.ttc"
HEADS = [
    "生成したフレーム",
    "眼鏡を消した絵",
    "土台 (目・眉・口を消した)",
    "土台 + 眼鏡の層",
]


def find_paths(sources):
    out = {}
    for clip in sources["clips"]:
        for f in clip["frames"]:
            d = out.setdefault(f["id"], {})
            for k in ("orig", "ng"):
                if f.get(k):
                    d.setdefault(k, f[k])
    return out


def open_or_blank(path, size):
    if path and (ROOT / path).exists():
        return Image.open(ROOT / path).convert("RGB")
    return Image.new("RGB", size, (200, 0, 200))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bundle", required=True)
    ap.add_argument("--sources", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument(
        "--crop", default="80,170,690,640", help="x0,y0,x1,y1 (元の絵の座標)"
    )
    ap.add_argument("--scale", type=float, default=0.5)
    ap.add_argument("--per-row", type=int, default=3, help="1 行に並べるキーの数")
    args = ap.parse_args()

    bundle = Path(args.bundle)
    man = json.loads((bundle / "manifest.json").read_text())
    paths = find_paths(json.loads(Path(args.sources).read_text()))
    box = tuple(int(v) for v in args.crop.split(","))
    tw, th = int((box[2] - box[0]) * args.scale), int((box[3] - box[1]) * args.scale)
    font = ImageFont.truetype(FONT, 22)
    lh = 30
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    rows = {}
    for k in man["keys"]:
        rows.setdefault(round(k["pose"][1]), []).append(k)
    for pitch, keys in sorted(rows.items()):
        keys.sort(key=lambda k: k["pose"][0])
        n = len(keys)
        nr = (n + args.per_row - 1) // args.per_row
        sw = tw * 4
        sheet = Image.new(
            "RGB",
            (sw * args.per_row + 12 * (args.per_row - 1), lh + nr * (th + lh)),
            "white",
        )
        d = ImageDraw.Draw(sheet)
        for c in range(args.per_row):
            for j, h in enumerate(HEADS):
                d.text((c * (sw + 12) + j * tw + 4, 2), h, fill=(0, 0, 0), font=font)
        for i, k in enumerate(keys):
            p = paths.get(k["id"], {})
            s = man.get("size", 768)
            size = (s, s) if isinstance(s, int) else tuple(s)
            orig = open_or_blank(p.get("orig"), size)
            ng = open_or_blank(p.get("ng"), size)
            base = Image.open(bundle / k["base"]).convert("RGBA")
            comp = base.copy()
            g = k.get("glasses")
            if g:
                gi = Image.open(bundle / g["src"]).convert("RGBA")
                comp.alpha_composite(gi, tuple(g["rect"][:2]))
            x0 = (i % args.per_row) * (sw + 12)
            y0 = lh + (i // args.per_row) * (th + lh)
            d.text(
                (x0 + 4, y0 + 2),
                f"{k['id']}  yaw {k['pose'][0]:+.1f} pitch {k['pose'][1]:+.0f}",
                fill=(200, 0, 0),
                font=font,
            )
            for j, im in enumerate(
                [orig, ng, base.convert("RGB"), comp.convert("RGB")]
            ):
                sheet.paste(im.crop(box).resize((tw, th)), (x0 + j * tw, y0 + lh))
        name = out / f"review-p{pitch:+03d}.jpg"
        sheet.save(name, quality=88)
        print(name, len(keys))


if __name__ == "__main__":
    main()
