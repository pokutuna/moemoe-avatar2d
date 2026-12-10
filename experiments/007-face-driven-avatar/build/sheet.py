# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["numpy", "opencv-python"]
# ///
"""layers の確認用の一覧画像。各行: 元 / 土台 / 土台+瞳+眼鏡 / 土台+眼鏡 (瞳なし) / 眼鏡だけ。"""
import sys
import cv2
import numpy as np
from common import OUT, load_json, read

def over(dst, d, layer):
    if layer is None:
        return dst
    img = cv2.imread(str(d / layer["src"]), cv2.IMREAD_UNCHANGED)
    x, y, w, h = layer["rect"]
    a = img[..., 3:4].astype(np.float32) / 255
    roi = dst[y:y+h, x:x+w].astype(np.float32)
    dst[y:y+h, x:x+w] = (roi * (1 - a) + img[..., :3] * a).astype(np.uint8)
    return dst

L = load_json(OUT / "layers.json")["frames"]
src = load_json(OUT / "sources.json")
orig = {f["id"]: f["orig"] for c in src["clips"] for f in c["frames"]}
ids = sys.argv[1].split(",") if len(sys.argv) > 1 else ["orbit/0000", "orbit/0006", "orbit/0012", "orbit/0066", "orbit/0060"]
crop = (slice(250, 600), slice(150, 620))
rows = []
for fid in ids:
    r = L[fid]; d = OUT / "layers" / fid.replace("/", "_")
    o = read(orig[fid]); b = cv2.imread(str(d / "base.jpg"))
    full = over(over(b.copy(), d, r.get("pupils")), d, r.get("glasses"))
    closed = over(b.copy(), d, r.get("glasses"))
    gl = over(np.full_like(b, 255), d, r.get("glasses"))
    rows.append(np.hstack([x[crop] for x in [o, b, full, closed, gl]]))
out = np.vstack(rows)
cv2.imwrite(str(OUT / "sheet-layers.jpg"), cv2.resize(out, None, fx=0.6, fy=0.6))
