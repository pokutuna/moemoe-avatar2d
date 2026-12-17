# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["numpy"]
# ///
"""measure.json から、段ごとに残すキーを選ぶ (両端は必ず残す)。

「間にある抜いたキーの誤差の最大」を一番小さくする組を、残す数 N ごとに動的計画法で求め、等間隔に残した場合と比べる。
形 (線の上のずれの p95, px) と 絵 (合わない線の画素数) は別々に選ぶ。

  uv run experiments/011-shape-keys-drawing-keys/build/pick_keys.py [--shape-tol 4] [--drawing-tol 900]
出力: out/select.json
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

EXP = Path(__file__).resolve().parents[1]


def err(p: dict, kind: str) -> float:
    if kind == "shape":
        return p["shape_p95"]
    miss, extra = p["far"]
    return max(sum(miss), sum(extra))


def table(row, keys, kind):
    """E[a][b]: a と b だけを残したとき、間のキーの誤差の最大 (間が無ければ 0)。"""
    n = len(row)
    E = np.zeros((n, n))
    for j in row:
        for p in keys[str(j)]["pairs"]:
            a, b = row.index(p["a"]), row.index(p["b"])
            E[a, b] = max(E[a, b], err(p, kind))
    return E


def minimax(E, N):
    n = len(E)
    best = np.full((N, n), np.inf)
    prev = np.zeros((N, n), int)
    best[0, 0] = 0
    for c in range(1, N):
        for b in range(1, n):
            v = [max(best[c - 1, a], E[a, b]) for a in range(b)]
            prev[c, b] = int(np.argmin(v))
            best[c, b] = v[prev[c, b]]
    path, b = [n - 1], n - 1
    for c in range(N - 1, 0, -1):
        b = prev[c, b]
        path.append(int(b))
    return float(best[N - 1, n - 1]), path[::-1]


def uniform(E, N):
    ix = sorted(set(np.round(np.linspace(0, len(E) - 1, N)).astype(int).tolist()))
    return max(E[a, b] for a, b in zip(ix, ix[1:])), ix


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--measure", default=str(EXP / "out/measure.json"))
    ap.add_argument("--shape-tol", type=float, default=4, help="形のずれの上限 (p95, px)")
    ap.add_argument("--drawing-tol", type=float, default=900, help="合わない線の上限 (画素)")
    ap.add_argument("--out", default=str(EXP / "out/select.json"))
    a = ap.parse_args()
    m = json.loads(Path(a.measure).read_text())
    out = {"tol": dict(shape=a.shape_tol, drawing=a.drawing_tol), "rows": {}}
    for p, row in m["rows"].items():
        out["rows"][p] = {}
        for kind, tol in (("shape", a.shape_tol), ("drawing", a.drawing_tol)):
            E, n = table(row, m["keys"], kind), len(row)
            lab = lambda ix: [round(m["label"][row[i]][0]) for i in ix]
            curve = []
            for N in range(2, n + 1):
                (e, ix), (u, _) = minimax(E, N), uniform(E, N)
                curve.append(dict(n=N, best=round(e, 2), uniform=round(float(u), 2), keys=[row[i] for i in ix], label=lab(ix)))
            pick = next(c for c in curve if c["best"] <= tol)
            un = next(c["n"] for c in curve if c["uniform"] <= tol)
            out["rows"][p][kind] = dict(pick=pick, uniform_n=un, curve=curve)
            print(f"pitch {p:>3} {kind:8} {n} -> {pick['n']} (等間隔なら {un}) 誤差 {pick['best']} {pick['label']}")
            print("    N: " + " ".join(f"{c['n']}:{c['best']:.0f}/{c['uniform']:.0f}" if kind == "drawing" else f"{c['n']}:{c['best']:.1f}/{c['uniform']:.1f}" for c in curve[:12]))
    Path(a.out).write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
