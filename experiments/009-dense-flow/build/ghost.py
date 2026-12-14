# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["numpy", "opencv-python"]
# ///
"""ビューアの一覧 (capture.py の sheet-viewer-*.jpg) から、線の二重・灰色の汚れの量を測る (束どうしを比べる用)。

線が合わないキーを半々に混ぜると、濃い線が 2 本の薄い線に割れる。細い暗い筋だけを取り出す
black-hat (閉じた絵 − 元の絵、7px) で、筋の濃さを測り
  薄い筋 (濃さ 25〜90) の画素の数 / 濃い筋 (90 より上) の画素の数
を「汚れ率」とする。髪の塗りのような広い暗い所は筋に入らない。線の縁のにじみも薄い筋に入るので値は 0 にならない。
同じ一覧・同じ設定で撮った束どうしの差だけを見る。

    uv run build/ghost.py A/sheet-viewer-walk.jpg B/sheet-viewer-walk.jpg ...
"""

import sys

import cv2
import numpy as np


def ghost(path: str) -> tuple[float, int, int]:
    im = cv2.imread(path)
    v = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
    s = cv2.cvtColor(im, cv2.COLOR_BGR2HSV)[..., 1]
    bh = cv2.morphologyEx(v, cv2.MORPH_BLACKHAT, np.ones((7, 7), np.uint8)).astype(int)
    red = s > 120  # 赤い見出しの文字
    faint = (bh >= 25) & (bh <= 90) & ~red
    strong = (bh > 90) & ~red
    return faint.sum() / max(strong.sum(), 1), int(faint.sum()), int(strong.sum())


if __name__ == "__main__":
    for p in sys.argv[1:]:
        r, g, d = ghost(p)
        print(f"{r:.3f}  faint {g:7d}  strong {d:7d}  {p}")
