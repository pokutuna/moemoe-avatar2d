# /// script
# requires-python = ">=3.11"
# dependencies = ["pillow"]
# ///
"""回転動画の実フレームを中段に並べ、上下の段を空けた入力シートを作る。

    uv run build/make_canvas.py --yaws=-30,0,30 --rows 3 -o out/canvas-3x3.png   # 値が - で始まるので = でつなぐ

yaw は 007 の回転動画のフレーム (5° 刻み、yaw = -i*5) から取る。
"""

import argparse
from pathlib import Path

from PIL import Image, ImageDraw

REPO = Path(__file__).resolve().parents[3]
ORBIT = REPO / "experiments/007-face-driven-avatar/out/frames/orbit"


def frame_of(yaw: float, loop: int = 72) -> Path:
    i = round(-yaw / 5) % loop
    return ORBIT / f"{i:04d}.png"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--yaws", default="-30,0,30")
    ap.add_argument("--rows", type=int, default=3, help="奇数。中段が pitch 0")
    ap.add_argument("--cell", type=int, default=768)
    ap.add_argument("--lines", action="store_true", help="マスの境に細い灰色の線を引く")
    ap.add_argument("-o", "--out", required=True)
    a = ap.parse_args()
    yaws = [float(v) for v in a.yaws.split(",")]
    C = a.cell
    sheet = Image.new("RGB", (C * len(yaws), C * a.rows), "white")
    mid = a.rows // 2
    for k, y in enumerate(yaws):
        im = Image.open(frame_of(y)).convert("RGB").resize((C, C), Image.LANCZOS)
        sheet.paste(im, (k * C, mid * C))
    if a.lines:
        d = ImageDraw.Draw(sheet)
        for k in range(1, len(yaws)):
            d.line([(k * C, 0), (k * C, sheet.height)], fill=(200, 200, 200), width=3)
        for r in range(1, a.rows):
            d.line([(0, r * C), (sheet.width, r * C)], fill=(200, 200, 200), width=3)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    print(out, sheet.size)


if __name__ == "__main__":
    main()
