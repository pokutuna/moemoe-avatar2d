# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["playwright==1.65.3", "numpy", "opencv-python"]
# ///
"""束どうしを 007 のビューアの実際の描画で比べる (行: 向き、列: 束)。最初の束を基準に、合わない線の画素も数える。

8124 番で experiments/ を配っておく (.claude/launch.json の experiments)。
  uv run experiments/011-shape-keys-drawing-keys/build/view.py out/glasses out/pick out/uniform --out out/view.jpg
"""

from __future__ import annotations

import argparse
import base64
import json

import cv2
import numpy as np
from common import EXP, FAR, REPO, dist, lines
from playwright.sync_api import sync_playwright

JS = """async ([yaw, pitch, wait]) => {
  const s = document.getElementById('source');
  if (s.value !== 'slider') { s.value = 'slider'; s.dispatchEvent(new Event('change')); }
  document.getElementById('yaw').value = yaw; document.getElementById('pitch').value = pitch;
  app.tail.reset();
  await new Promise(r => setTimeout(r, wait));
  return document.getElementById('view').toDataURL('image/png');
}"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dirs", nargs="+", help="束の親。011 からの相対パスか、リポジトリのルートからのパス")
    ap.add_argument("--angles", help="yaw:pitch をカンマ区切り。無ければ最初の束の全キーの向き")
    ap.add_argument("--rows", type=int, default=8, help="一覧に載せる向きの数 (差の大きい順)")
    ap.add_argument("--crop", default="40,120,700,560")
    ap.add_argument("--out", default=str(EXP / "out/view.jpg"))
    ap.add_argument("--url", default="http://localhost:8124/007-face-driven-avatar/")
    a = ap.parse_args()
    where = lambda d: EXP / d if (EXP / d).exists() else REPO / d
    if a.angles:
        angles = [tuple(map(float, s.split(":"))) for s in a.angles.split(",")]
    else:
        angles = [tuple(k["pose"]) for k in json.loads((where(a.dirs[0]) / "bundle/manifest.json").read_text())["keys"]]
    ims = {}
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader"])
        for d in a.dirs:
            pg = b.new_page(viewport={"width": 1200, "height": 900})
            root = where(d)
            pg.goto(f"{a.url}?bundle=../{root.relative_to(REPO / 'experiments').as_posix()}/bundle/manifest.json")
            pg.wait_for_function("window.app && window.app.bundle && window.app.params", timeout=120000)
            for i, (y, p) in enumerate(angles):
                url = pg.evaluate(JS, [y, p, 2500 if i == 0 else 700])
                ims[d, y, p] = cv2.imdecode(np.frombuffer(base64.b64decode(url.split(",")[1]), np.uint8), cv2.IMREAD_COLOR)
            pg.close()
        b.close()
    ref, rec, rows = a.dirs[0], {}, []
    x, y0, w, h = map(int, a.crop.split(","))
    for y, p in angles:
        lt = lines(ims[ref, y, p])
        cells = []
        for d in a.dirs:
            im = ims[d, y, p].copy()
            lp = lines(im)
            miss, extra = lt & (dist(lp) > FAR), lp & (dist(lt) > FAR)
            rec.setdefault(d, {})[f"{y:g}:{p:g}"] = [int(miss.sum()), int(extra.sum())]
            if d != ref:
                im[miss], im[extra] = (0, 0, 255), (255, 0, 0)
            im = im[y0 : y0 + h, x : x + w].copy()
            cv2.putText(im, f"yaw {y:g} pitch {p:g} {d.split('/')[-1]}", (8, 26), 0, 0.8, (0, 0, 200), 2)
            cells.append(im)
        rows.append((max(max(rec[d][f"{y:g}:{p:g}"]) for d in a.dirs[1:]), np.hstack(cells)))
    for d in a.dirs[1:]:
        v = np.array([max(r) for r in rec[d].values()])
        worst = sorted(rec[d].items(), key=lambda t: -max(t[1]))[:5]
        print(f"{d}: {len(v)} 方向、合わない線 平均 {v.mean():.0f} 最大 {v.max()} 300 超 {(v > 300).sum()} 600 超 {(v > 600).sum()}  悪い順 {worst}")
    rows = [r for _, r in sorted(rows, key=lambda t: -t[0])[: a.rows]]
    cv2.imwrite(a.out, cv2.resize(np.vstack(rows), None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA))
    (EXP / "out/view.json").write_text(json.dumps(rec))


if __name__ == "__main__":
    main()
