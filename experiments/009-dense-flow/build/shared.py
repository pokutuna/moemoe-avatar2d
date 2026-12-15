# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["numpy", "opencv-python"]
# ///
"""densify.py の束 (単体ごとに別々の密なメッシュ) から、全キーで 1 つの格子を共有するメッシュを作る。

単体ごとのメッシュは格子点が単体ごとに違うので、辺を共有する 2 つの単体でも、辺の上の形が一致しない。
向きが単体の境を越えた瞬間に形が跳ぶ (wiki/findings/tracking-flicker-at-simplex-edges.md)。
ここでは正面のキーの絵の上に格子を 1 つ置き、格子点ごとに全キーでの位置 X[k, j] を決める。
重心座標の重みで X を混ぜれば、境の上ではその辺の 2 キーだけで形が決まり、どちらの単体から見ても同じになる。

1. 単体のメッシュから、辺 (キー a, b) ごとに「a の絵の画素が b の絵のどこに当たるか」の写像を作る
   (a の位置で三角形を塗り、b の位置を重心座標で引く。辺が 2 つの単体にあれば平均)
2. 正面のキーから辺をたどる木 (手数の少ない順) で写像をつなぎ、正面の画素 → 各キーの画素の写像 D_k を作る
3. 寄せ直し (--refine 回): 各キーを D_k で正面の形に寄せ、辺でつながるキーどうしの残りのずれを DIS で測り、
   双方を半分ずつ動かす (正面のキーは動かさない)。木の別の枝どうしのずれ (ループの食い違い) を減らす
4. 正面の絵に s px おきの格子を置き、X[k] = D_k(格子点)。どれかのキーで裏返る三角形の周りは位置をならす
5. 線が合わない所の印 occ をキーごとに測る (そのキーの線と、辺でつながるキーの線が 3px より離れる所)。
   ビューアは occ = Σ w_k occ_k で使う。重みが連続なので occ も単体の境で跳ばない

出力は densify.py と同じ形の単体ごとのバイナリ (どの単体も同じ点と三角形、occ はキーごと)。manifest の
mesh.occ = "key" で、occ が「キー数 × 点数」の uint8 であることを示す。

例 (リポジトリのルートで):
  uv run experiments/009-dense-flow/build/shared.py \\
      --bundle experiments/009-dense-flow/out/orbit-keys-yaw-dist/bundle \\
      --out experiments/009-dense-flow/out/orbit-keys-yaw-shared6/bundle
"""

from __future__ import annotations

import argparse
import json
import shutil
import time
from collections import deque
from pathlib import Path

import cv2
import numpy as np

from densify import key_gray, make_dis, sample


def load_mesh(bdir: Path, s: dict) -> tuple[np.ndarray, np.ndarray]:
    K, n, nt = len(s["keys"]), s["mesh"]["n"], s["mesh"]["nt"]
    raw = (bdir / s["mesh"]["src"]).read_bytes()
    pos = (
        np.frombuffer(raw, np.int16, K * n * 2).reshape(K, n, 2).astype(np.float32) / 8
    )
    T = (
        np.frombuffer(raw, np.uint16, nt, offset=K * n * 4)
        .reshape(-1, 3)
        .astype(np.int64)
    )
    return pos, T


def fill_holes(m: np.ndarray, hole: np.ndarray, sigma: float = 24) -> np.ndarray:
    """写像の穴を、周りのずれ (写像 - 恒等) の重み付き平均で埋める。"""
    S = m.shape[0]
    ys, xs = np.mgrid[0:S, 0:S].astype(np.float32)
    pix = np.stack([xs, ys], -1)
    d = (m - pix) * (~hole)[..., None]
    w = cv2.GaussianBlur((~hole).astype(np.float32), (0, 0), sigma)
    f = np.stack([cv2.GaussianBlur(d[..., i], (0, 0), sigma) for i in range(2)], -1)
    f /= np.maximum(w, 1e-4)[..., None]
    out = m.copy()
    out[hole] = (pix + f)[hole]
    return out


def pair_map(
    pa: np.ndarray, pb: np.ndarray, T: np.ndarray, S: int
) -> tuple[np.ndarray, np.ndarray]:
    """a の絵の各画素が b の絵のどこに当たるか (a での三角形の中を重心座標で)。戻り値: 写像 (S, S, 2), 穴の印。"""
    a, b, c = pa[T[:, 0]], pa[T[:, 1]], pa[T[:, 2]]
    M = np.stack([b - a, c - a], -1)
    det = np.linalg.det(M)
    ok = det > 1e-3  # 裏返った三角形・潰れた三角形は塗らない (周りから埋まる)
    idx = np.full((S, S), -1, np.int32)
    for i in np.nonzero(ok)[0]:
        cv2.fillConvexPoly(
            idx,
            np.round(pa[T[i]] * 16).astype(np.int32),
            int(i),
            lineType=cv2.LINE_8,
            shift=4,
        )
    Minv = np.zeros_like(M)
    Minv[ok] = np.linalg.inv(M[ok])
    ys, xs = np.mgrid[0:S, 0:S].astype(np.float32)
    pix = np.stack([xs, ys], -1)
    hole = idx < 0
    ti = np.maximum(idx, 0)
    lam = np.einsum("hwij,hwj->hwi", Minv[ti], pix - a[ti])
    A, B, C = pb[T[ti, 0]], pb[T[ti, 1]], pb[T[ti, 2]]
    m = A + lam[..., :1] * (B - A) + lam[..., 1:] * (C - A)
    m[hole] = pix[hole]
    return m.astype(np.float32), hole


def signal(g: np.ndarray, dark: int, clip: float) -> np.ndarray:
    """densify.py の --signal dist と同じ「線からの距離」の絵。"""
    line = (g < dark).astype(np.uint8)
    d = cv2.distanceTransform(1 - line, cv2.DIST_L2, 5)
    return (np.minimum(d, clip) * (255 / clip)).astype(np.uint8)


def warp(img: np.ndarray, D: np.ndarray, border=255) -> np.ndarray:
    return cv2.remap(
        img,
        D[..., 0],
        D[..., 1],
        cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=border,
    )


def line_maps(W: dict[int, np.ndarray], dark: int):
    lines = {k: w < dark for k, w in W.items()}
    dts = {
        k: cv2.distanceTransform((~ln).astype(np.uint8), cv2.DIST_L2, 5)
        for k, ln in lines.items()
    }
    return lines, dts


def offset_of(keys: list[int], lines, dts) -> tuple[float, float]:
    """単体のキーどうしの線のずれ (densify.line_offset と同じ数え方: 10px で頭打ちの平均, 3px より離れた割合)。"""
    ds = [
        np.minimum(dts[j][lines[i]], 10)
        for i in keys
        for j in keys
        if i != j and lines[i].any()
    ]
    if not ds:
        return 0.0, 0.0
    d = np.concatenate(ds)
    return float(d.mean()), float((d > 3).mean())


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument(
        "--bundle", required=True, help="densify.py の束 (単体ごとの密なメッシュ)"
    )
    ap.add_argument("--out", required=True)
    ap.add_argument("--step", type=int, default=6, help="格子の間隔 (px)")
    ap.add_argument(
        "--refine",
        type=int,
        default=6,
        help="寄せ直しの回数 (0 で木の写像をつなぐだけ。1 回で約 40〜50 秒。6 回を越えると線のずれの減りが小さい)",
    )
    ap.add_argument(
        "--rate",
        type=float,
        default=0.5,
        help="寄せ直しで 1 回に動かす割合 (ずれの半分ずつ双方へ = 0.5)",
    )
    ap.add_argument(
        "--smooth", type=float, default=2.0, help="寄せ直しのずれをぼかす σ (px)"
    )
    ap.add_argument("--dark", type=int, default=120)
    ap.add_argument("--dist-clip", type=float, default=16)
    ap.add_argument("--occ-sigma", type=float, default=4)
    ap.add_argument(
        "--repair", type=int, default=200, help="裏返る三角形の周りをならす回数の上限"
    )
    args = ap.parse_args()

    t0 = time.time()
    src, out = Path(args.bundle), Path(args.out)
    m = json.loads((src / "manifest.json").read_text())
    S, keys, simp = m["size"], m["keys"], m["simplices"]
    nk = len(keys)
    root = min(
        range(nk), key=lambda i: abs(keys[i]["pose"][0]) + abs(keys[i]["pose"][1])
    )

    # 辺 → それを含む単体
    edges: dict[tuple[int, int], list[int]] = {}
    for si, s in enumerate(simp):
        ks = s["keys"]
        for i in range(len(ks)):
            for j in range(i + 1, len(ks)):
                edges.setdefault(tuple(sorted((ks[i], ks[j]))), []).append(si)
    nbr: dict[int, list[int]] = {k: [] for k in range(nk)}
    for a, b in edges:
        nbr[a].append(b)
        nbr[b].append(a)

    # 1-2. 木 (手数の少ない順、同じ手数なら向きの近い親) で写像をつなぐ
    def pd(a, b):
        return float(np.hypot(*np.subtract(keys[a]["pose"], keys[b]["pose"])))

    parent, depth, q = {root: None}, {root: 0}, deque([root])
    while q:
        p = q.popleft()
        for c in sorted(nbr[p], key=lambda c: pd(p, c)):
            if c not in parent:
                parent[c], depth[c] = p, depth[p] + 1
                q.append(c)
    assert len(parent) == nk, "辺でつながらないキーがある"
    print(f"root {root} {keys[root]['pose']}, depth max {max(depth.values())}")

    meshes: dict[int, tuple[np.ndarray, np.ndarray]] = {}

    def mesh(si):
        if si not in meshes:
            meshes[si] = load_mesh(src, simp[si])
        return meshes[si]

    def edge_map(a, b):
        acc, cnt = np.zeros((S, S, 2), np.float32), np.zeros((S, S), np.float32)
        for si in edges[tuple(sorted((a, b)))]:
            pos, T = mesh(si)
            ks = simp[si]["keys"]
            mp, hole = pair_map(pos[ks.index(a)], pos[ks.index(b)], T, S)
            acc += mp * (~hole)[..., None]
            cnt += ~hole
        hole = cnt == 0
        return fill_holes(acc / np.maximum(cnt, 1)[..., None], hole)

    ys, xs = np.mgrid[0:S, 0:S].astype(np.float32)
    pix = np.stack([xs, ys], -1)
    D = {root: pix.copy()}
    for c in sorted(parent, key=lambda c: depth[c]):
        p = parent[c]
        if p is None:
            continue
        mp = edge_map(p, c)
        D[c] = np.stack(
            [
                cv2.remap(
                    mp[..., i],
                    D[p][..., 0],
                    D[p][..., 1],
                    cv2.INTER_LINEAR,
                    borderMode=cv2.BORDER_REPLICATE,
                )
                for i in range(2)
            ],
            -1,
        )
    meshes.clear()
    print(f"chained {nk} keys ({time.time() - t0:.0f}s)")

    grays = {k: key_gray(src, keys[k]) for k in range(nk)}
    pairs = sorted(edges)

    def report(tag):
        W = {k: warp(grays[k], D[k]) for k in range(nk)}
        lines, dts = line_maps(W, args.dark)
        offs = [offset_of(s["keys"], lines, dts) for s in simp]
        o = np.array(offs)
        print(
            f"[{tag}] line offset {o[:, 0].mean():.3f}px, >3px {o[:, 1].mean():.2%} ({time.time() - t0:.0f}s)"
        )
        return W, lines, dts, offs

    W, lines, dts, offs = report("chain")
    # 3. 寄せ直し: 辺ごとに正面の形の上で残るずれ f (W_a(x) ≈ W_b(x + f)) を測り、a を -f/2、b を +f/2 動かす
    dis = make_dis("fine")
    for it in range(args.refine):
        sig = {k: signal(W[k], args.dark, args.dist_clip) for k in range(nk)}
        U = {k: np.zeros((S, S, 2), np.float32) for k in range(nk)}
        N = {k: 0 for k in range(nk)}
        for a, b in pairs:
            f = dis.calc(sig[a], sig[b], None)
            f = np.stack(
                [cv2.medianBlur(np.ascontiguousarray(f[..., i]), 5) for i in range(2)],
                -1,
            )
            if args.smooth > 0:
                f = cv2.GaussianBlur(f, (0, 0), args.smooth)
            U[a] -= f
            U[b] += f
            N[a] += 1
            N[b] += 1
        for k in range(nk):
            if k == root:
                continue
            u = U[k] / max(N[k], 1) * args.rate
            D[k] = np.stack(
                [
                    cv2.remap(
                        D[k][..., i],
                        xs + u[..., 0],
                        ys + u[..., 1],
                        cv2.INTER_LINEAR,
                        borderMode=cv2.BORDER_REPLICATE,
                    )
                    for i in range(2)
                ],
                -1,
            )
        W, lines, dts, offs = report(f"refine {it + 1}")

    # 4. 格子
    s_ = args.step
    gx = np.unique(np.r_[np.arange(0, S, s_), S - 1]).astype(np.float32)
    n = len(gx)
    G = np.stack(np.meshgrid(gx, gx), -1).reshape(-1, 2)
    X = np.stack([sample(D[k], G) for k in range(nk)])  # (nk, n*n, 2)
    r, c = np.mgrid[0 : n - 1, 0 : n - 1]
    v00 = (r * n + c).ravel()
    T = np.concatenate(
        [
            np.stack([v00, v00 + 1, v00 + n + 1], 1),
            np.stack([v00, v00 + n + 1, v00 + n], 1),
        ]
    )

    def flipped(X):
        a, b, cc = X[:, T[:, 0]], X[:, T[:, 1]], X[:, T[:, 2]]
        cross = (b[..., 0] - a[..., 0]) * (cc[..., 1] - a[..., 1]) - (
            b[..., 1] - a[..., 1]
        ) * (cc[..., 0] - a[..., 0])
        return cross <= 0.05 * s_ * s_  # (nk, ntri)

    bad = flipped(X)
    print(
        f"flipped before repair: {int(bad.any(0).sum())} tris ({int(bad.sum())} key-tris)"
    )
    for _ in range(args.repair):
        if not bad.any():
            break
        for k in np.nonzero(bad.any(1))[0]:
            mark = np.zeros(n * n, np.uint8)
            mark[T[bad[k]].ravel()] = 1
            mark = cv2.dilate(mark.reshape(n, n), np.ones((3, 3), np.uint8)).ravel() > 0
            P = np.pad(X[k].reshape(n, n, 2), ((1, 1), (1, 1), (0, 0)), mode="edge")
            avg = (
                (P[:-2, 1:-1] + P[2:, 1:-1] + P[1:-1, :-2] + P[1:-1, 2:]) / 4
            ).reshape(-1, 2)
            X[k][mark] = avg[mark]
        bad = flipped(X)
    folded = bad.any(0)
    print(f"flipped after repair: {int(folded.sum())} tris")
    inside = ((X >= -S * 0.25) & (X <= S * 1.25)).all((0, 2))
    keep = inside[T].all(
        1
    )  # 裏返りが残る三角形も、単体ごとに落とすと境で穴が変わるので残す
    T = T[keep]
    used, inv = np.unique(T, return_inverse=True)
    X, T, G = X[:, used], inv.reshape(-1, 3).astype(np.uint16), G[used]
    assert X.shape[1] < 65536

    # 5. キーごとの occ
    occ = np.zeros((nk, len(G)), np.float32)
    for k in range(nk):
        far = np.zeros((S, S), np.float32)
        for j in nbr[k]:
            far[lines[k] & (dts[j] > 3)] = 1
            far[lines[j] & (dts[k] > 3)] = 1
        o = np.clip(cv2.GaussianBlur(far, (0, 0), args.occ_sigma) * 4, 0, 1)
        occ[k] = sample(o[..., None], G)[:, 0]

    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(src, out, ignore=shutil.ignore_patterns("mesh"))
    (out / "mesh").mkdir()
    stats = []
    for si, s in enumerate(simp):
        ks = s["keys"]
        name = f"mesh/s{si:03d}.bin"
        with open(out / name, "wb") as fp:
            fp.write(np.round(X[ks] * 8).astype(np.int16).tobytes())
            fp.write(T.tobytes())
            if T.size % 2:
                fp.write(b"\0\0")
            fp.write(np.round(occ[ks] * 255).astype(np.uint8).tobytes())
        s["mesh"] = {"src": name, "n": int(X.shape[1]), "nt": int(T.size), "occ": "key"}
        s["points"], s["tris"] = [], []
        stats.append({"simplex": si, "offset": offs[si][0], "far": offs[si][1]})
    m["shared_mesh"] = {"root": root, "step": s_, "refine": args.refine}
    (out / "manifest.json").write_text(json.dumps(m, ensure_ascii=False))
    summary = {
        "args": {k: v for k, v in vars(args).items() if k not in ("bundle", "out")},
        "points": int(X.shape[1]),
        "tris": int(len(T)),
        "folded": int(folded[keep].sum()),
        "offset": float(np.mean([x["offset"] for x in stats])),
        "far": float(np.mean([x["far"] for x in stats])),
        "simplices": stats,
    }
    (out.parent / "shared-metrics.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=1)
    )
    print(
        f"{X.shape[1]} points, {len(T)} tris, folded {summary['folded']}, "
        f"line offset {summary['offset']:.3f}px, >3px {summary['far']:.2%} ({time.time() - t0:.0f}s)"
    )
    print(f"-> {out}")


if __name__ == "__main__":
    main()
