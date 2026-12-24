# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["numpy", "opencv-python"]
# ///
"""線画の参照画像に、立体の陰影だけを移す。

塗りの無い線画や平らな塗りの絵を回転動画にすると、板を回したように薄くなり横顔ができない。
丸みのある陰影が付いていると立体に回るが、陰影を付けた絵を画像モデルに描かせると線や顔まで変わる。
そこで、陰影を付けた絵 (--shaded) から明るさだけを取り、元の線の絵 (--line) の塗りに掛ける。線は元の絵のまま。

例:
  uv run experiments/007-face-driven-avatar/build/shade_ref.py --line <線の絵> --shaded <陰影の絵> --out imgs/dog-ref-shaded.png
"""

from __future__ import annotations

import argparse

import cv2
import numpy as np

SIZE = 768
LINE = 95  # 陰影の絵で線とみなす暗さ (グレー)
BLUR = 9  # 明るさのぼかし (px)
WHITE = np.array([222, 238, 243], np.float32)  # 陰影の絵の、影の無い毛の色 (BGR)。これを 1 倍とする


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--line", required=True, help="線を残したい絵 (塗りあり、白い背景)")
    ap.add_argument("--shaded", required=True, help="同じ構図で、立体の陰影を付けた絵")
    ap.add_argument("--out", required=True)
    ap.add_argument("--strength", type=float, default=0.6, help="陰影の強さ (0〜1)")
    args = ap.parse_args()

    def load(p: str) -> np.ndarray:
        im = cv2.imread(p)
        if im is None:
            raise SystemExit(f"読めない: {p}")
        if im.shape[:2] != (SIZE, SIZE):
            im = cv2.resize(im, (SIZE, SIZE), interpolation=cv2.INTER_AREA)
        return im

    base, vol = load(args.line), load(args.shaded)
    # 陰影の絵の線を除き、周りの塗りで埋めてぼかす
    line = cv2.dilate((vol.mean(2) < LINE).astype(np.uint8), np.ones((9, 9)))
    light = cv2.inpaint(vol, line, 7, cv2.INPAINT_TELEA).astype(np.float32)
    light = cv2.GaussianBlur(light, (0, 0), BLUR) / WHITE
    # 背景の白 (左上からつながる所) には掛けない
    m = np.zeros((SIZE + 2, SIZE + 2), np.uint8)
    flags = cv2.FLOODFILL_MASK_ONLY | (255 << 8) | 8
    cv2.floodFill(base.copy(), m, (2, 2), (0, 0, 0), (6,) * 3, (6,) * 3, flags)
    inside = (m[1:-1, 1:-1] == 0).astype(np.float32)
    inside = cv2.GaussianBlur(inside, (0, 0), 1)[..., None]
    b = base.astype(np.float32)
    f = 1 + (np.clip(light, 0.35, 1.06) - 1) * args.strength
    out = b * (1 - inside) + np.clip(b * f, 0, 255) * inside
    cv2.imwrite(args.out, out.clip(0, 255).astype(np.uint8))
    print(args.out)


if __name__ == "__main__":
    main()
