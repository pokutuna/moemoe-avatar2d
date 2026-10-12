# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["numpy", "opencv-python"]
# ///
"""out/ から指定した番号の画像を方式ごとに横に並べ、切り抜いて比較画像を作る。
例: uv run sheet.py 42 17 77 --crop 150,150,500,450"""
import argparse
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
ap = argparse.ArgumentParser()
ap.add_argument("idx", nargs="+", type=int)
ap.add_argument("--methods", default="crossfade,dis,raft,grid,sparse")
ap.add_argument("--crop", default="0,0,768,768", help="x,y,w,h")
ap.add_argument("-o", "--out", default=str(HERE / "out" / "compare.png"))
a = ap.parse_args()
x, y, w, h = map(int, a.crop.split(","))
rows = []
for i in a.idx:
    cells = []
    for m in a.methods.split(","):
        img = cv2.imread(str(HERE / "out" / m / f"{i:04d}.jpg"))[y : y + h, x : x + w]
        cv2.putText(img, f"{m} #{i}", (8, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
        cells.append(img)
    rows.append(np.hstack(cells))
cv2.imwrite(a.out, np.vstack(rows))
print(a.out)
