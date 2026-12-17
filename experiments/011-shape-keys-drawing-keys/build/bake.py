# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["numpy", "opencv-python", "scipy"]
# ///
"""減らしたキー・描き直した眼鏡を、007 のビューアでそのまま見られる束に焼く。

- 形 (メッシュ) は全キー分を残す。絵を残さないキーの土台は、同じ段の両隣の残したキーから、そのキーの形へ寄せて作る
- 焼いた束のファイルは減らない。「絵をこれだけにしたら見た目がどうなるか」を今のビューアで比べるためのもの

  uv run experiments/011-shape-keys-drawing-keys/build/bake.py --out out/glasses --glasses
  uv run experiments/011-shape-keys-drawing-keys/build/bake.py --out out/pick --glasses --keep pick
  uv run experiments/011-shape-keys-drawing-keys/build/bake.py --out out/uniform --glasses --keep uniform
  uv run experiments/011-shape-keys-drawing-keys/build/bake.py --out out/rims --rims
  uv run experiments/011-shape-keys-drawing-keys/build/bake.py --out out/pick-rims --rims --keep pick
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2
import numpy as np
from common import EXP, SRC, Bundle, Target, mix
from glasses import BRIDGE, HALF, dark, draw


def one(args):
    src, out, row, kept, j = args
    cv2.setNumThreads(1)
    B = Bundle(Path(src))
    yaw = lambda k: B.keys[k]["pose"][0]
    i = row.index(j)
    a = max((k for k in kept if row.index(k) < i), key=row.index)
    b = min((k for k in kept if row.index(k) > i), key=row.index)
    t = (yaw(j) - yaw(a)) / (yaw(b) - yaw(a))
    tj = Target(B.X[j], B.T, B.S)
    occ = (1 - t) * tj.field(B.occ[a]) + t * tj.field(B.occ[b])
    for name in ("base", "base_brow"):
        ims = [tj.pull(cv2.imread(str(B.path / B.keys[k][name])).astype(np.float32), B.X[k], (255, 255, 255)) for k in (a, b)]
        im = np.clip(mix(ims, [1 - t, t], occ), 0, 255).astype(np.uint8)
        cv2.imwrite(str(out / B.keys[j][name]), im, [cv2.IMWRITE_JPEG_QUALITY, 92])
    return j, a, b


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bundle", default=str(SRC))
    ap.add_argument("--out", required=True, help="011 からの相対パス。この下に bundle/ を作る")
    ap.add_argument("--glasses", action="store_true", help="眼鏡を --values の値から描き直す")
    ap.add_argument("--values", default=str(EXP / "out/glasses.json"), help="glasses.py の出力")
    ap.add_argument("--rims", action="store_true",
                    help="枠とブリッジを値のまま manifest に書き、眼鏡の層はつる (手前と、値にあれば奥) だけにする (ビューアが値から描く)")
    ap.add_argument("--keep", choices=["pick", "uniform"], help="絵を残すキー。pick は --select の組、uniform は同じ枚数を等間隔に")
    ap.add_argument("--select", default=str(EXP / "out/select-base.json"), help="pick_keys.py の出力")
    a = ap.parse_args()
    B = Bundle(Path(a.bundle))
    out = EXP / a.out / "bundle"
    if out.exists():
        raise SystemExit(f"{out} がもうある。別の名前にするか、どけてから")
    out.parent.mkdir(parents=True, exist_ok=True)
    if subprocess.run(["cp", "-cR", a.bundle, str(out)], capture_output=True).returncode:  # APFS の複製
        shutil.copytree(a.bundle, out)
    m = json.loads((out / "manifest.json").read_text())
    rows = B.rows()
    if a.keep:
        sel = json.loads(Path(a.select).read_text())["rows"]
        jobs, total = [], 0
        for p, row in rows.items():
            pick = sel[str(p)]["drawing"]["pick"]["keys"]
            if a.keep == "uniform":
                pick = [row[i] for i in np.unique(np.round(np.linspace(0, len(row) - 1, len(pick))).astype(int))]
            total += len(pick)
            jobs += [(a.bundle, out, row, pick, j) for j in row if j not in pick]
            print(p, "残す絵 yaw", [round(B.keys[k]["label"][0]) for k in pick])
        with ProcessPoolExecutor(6) as ex:
            list(ex.map(one, jobs))
        print(f"絵 {total} 枚を残し、{len(jobs)} 枚を寄せて作った")
    if a.glasses or a.rims:
        g = json.loads(Path(a.values).read_text())["rows"]
        for p, r in g.items():
            for i, k in enumerate(r["keys"]):
                im = draw(dark(B.glasses(k)), r["rims"][0][i], r["rims"][1][i], r["bridge"][i], r["yaw"][i], B.S,
                          B.keys[k]["line_color"][::-1], rims=not a.rims)
                if a.rims:
                    # rims: 左右の枠の [中心 x, y, 半径 x, y, 傾き (rad), 角ばり]。bridge: 中心の高さの平均から線までの y
                    m["keys"][k]["rims"] = dict(v=[r["rims"][s][i] for s in (0, 1)], bridge=r["bridge"][i])
                x, y, w, h = cv2.boundingRect((im[..., 3] > 0).astype(np.uint8))
                if not w:
                    m["keys"][k].pop("glasses", None)
                    continue
                cv2.imwrite(str(out / f"k{k:02d}/glasses.png"), im[y : y + h, x : x + w])
                m["keys"][k]["glasses"] = dict(src=f"k{k:02d}/glasses.png", rect=[x, y, w, h])
    if a.rims:
        m["rims"] = dict(width=2 * HALF, bridge_width=BRIDGE)
    (out / "manifest.json").write_text(json.dumps(m, ensure_ascii=False))
    print("->", out)


if __name__ == "__main__":
    main()
