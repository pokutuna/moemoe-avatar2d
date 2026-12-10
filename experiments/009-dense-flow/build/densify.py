# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["numpy", "opencv-python"]
# ///
"""007 の形の束の、単体ごとのまばらなメッシュ (角の対応点 約 300 個) を、密な格子のメッシュに置き換える。

1. まばらなメッシュで、単体の各キーを平均の形 (M) に寄せる (区分アフィン)
2. 寄せた絵どうしに残るずれを DIS のフローで測る (単体の 1 つめのキーを基準に、ほかのキーへ)
3. M の上に s px おきの格子を置き、格子点ごとに各キーでの位置を「まばらなメッシュの写像 + 残りのずれ」で決める
4. どれかのキーで裏返る三角形の周りは、フローを近くの平均へ寄せつつ縮める (まばらな写像は裏返らない)

ビューアはそのまま使える (単体の points / tris の形は同じ。点が多いので points と tris は別のバイナリに置く)。
キーの絵・瞳・眼鏡などは元の束のものをそのまま写す。

例 (リポジトリのルートで):
  uv run experiments/009-dense-flow/build/densify.py \\
      --bundle experiments/008-grid-keys/out/bundle --out experiments/009-dense-flow/out/bundle
"""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

import cv2
import numpy as np


def key_gray(bdir: Path, k: dict) -> np.ndarray:
    """下地に眼鏡を重ねた灰色の絵 (瞳と口は別に描くので入れない)。"""
    img = cv2.imread(str(bdir / k["base"])).astype(np.float32)
    if k.get("glasses"):
        g = cv2.imread(str(bdir / k["glasses"]["src"]), cv2.IMREAD_UNCHANGED).astype(
            np.float32
        )
        x, y = k["glasses"]["rect"][:2]
        h, w = g.shape[:2]
        a = g[..., 3:4] / 255
        roi = img[y : y + h, x : x + w]
        img[y : y + h, x : x + w] = roi * (1 - a) + g[..., :3] * a
    return cv2.cvtColor(img.astype(np.uint8), cv2.COLOR_BGR2GRAY)


def tri_maps(P: np.ndarray, tris: np.ndarray, S: int) -> tuple[np.ndarray, np.ndarray]:
    """平均の形 M の各画素が、各キーのどこに当たるか (区分アフィン)。

    戻り値: maps (キー数, S, S, 2) と、三角形の無い画素 (穴) の印 (S, S)。穴の写像は恒等にする
    """
    M = P.mean(0)
    idx = np.full((S, S), -1, np.int32)
    for i, t in enumerate(tris):
        cv2.fillConvexPoly(
            idx, np.round(M[t] * 16).astype(np.int32), i, lineType=cv2.LINE_8, shift=4
        )
    a, b, c = M[tris[:, 0]], M[tris[:, 1]], M[tris[:, 2]]
    T = np.stack([b - a, c - a], -1)  # (m, 2, 2) 列が辺
    ok = np.abs(np.linalg.det(T)) > 1e-6
    Tinv = np.zeros_like(T)
    Tinv[ok] = np.linalg.inv(T[ok])
    ys, xs = np.mgrid[0:S, 0:S].astype(np.float32)
    pix = np.stack([xs, ys], -1)
    hole = (idx < 0) | ~ok[np.maximum(idx, 0)]
    ti = np.maximum(idx, 0)
    lam = np.einsum("hwij,hwj->hwi", Tinv[ti], pix - a[ti])  # (S, S, 2)
    maps = []
    for k in range(P.shape[0]):
        Pa, Pb, Pc = P[k][tris[ti, 0]], P[k][tris[ti, 1]], P[k][tris[ti, 2]]
        m = Pa + lam[..., :1] * (Pb - Pa) + lam[..., 1:] * (Pc - Pa)
        m[hole] = pix[hole]
        maps.append(m.astype(np.float32))
    return np.stack(maps), hole


def make_dis(kind: str):
    d = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
    if kind == "fine":  # いちばん細かい段 (等倍) まで解き、細かい当て方とならしを多めに
        d.setFinestScale(0)
        d.setPatchSize(12)
        d.setPatchStride(4)
        d.setGradientDescentIterations(25)
        d.setVariationalRefinementIterations(10)
    return d


def residual_flow(
    w0: np.ndarray, wk: np.ndarray, valid: np.ndarray, args
) -> tuple[np.ndarray, float]:
    """w0 の各画素が wk のどこへずれているか。

    --trust lines のときは、往復で戻らない所と線の無い所のフローを捨て、周りから埋める。
    --trust all (既定) は DIS の結果をそのまま使う。線画ではこちらの方が線がそろった (README)
    """
    dis = make_dis(args.dis)
    f = dis.calc(w0, wk, None)
    S = w0.shape[0]
    ys, xs = np.mgrid[0:S, 0:S].astype(np.float32)
    b = dis.calc(wk, w0, None)
    bx = cv2.remap(b, xs + f[..., 0], ys + f[..., 1], cv2.INTER_LINEAR)
    err = np.hypot(f[..., 0] + bx[..., 0], f[..., 1] + bx[..., 1])
    dark = ((w0 < args.dark) | (wk < args.dark)).astype(np.uint8)
    near = cv2.dilate(dark, np.ones((7, 7), np.uint8)) > 0
    conf = (
        near
        & valid
        & (err < args.fb)
        & (np.hypot(*f.transpose(2, 0, 1)) < args.max_flow)
    ).astype(np.float32)
    if args.trust == "all":
        if args.smooth > 0:  # 細かいゆらぎで格子が折れないよう、外れ値を中央値で落としてからぼかす
            f = np.stack([cv2.medianBlur(np.ascontiguousarray(f[..., i]), 5) for i in range(2)], -1)
            f = cv2.GaussianBlur(f, (0, 0), args.smooth)
        return f.astype(np.float32), float(conf[valid].mean())
    sig = args.fill_sigma
    den = cv2.GaussianBlur(conf, (0, 0), sig)
    fill = (
        np.stack(
            [cv2.GaussianBlur(f[..., i] * conf, (0, 0), sig) for i in range(2)], -1
        )
        / np.maximum(den, 1e-3)[..., None]
    )
    fill *= np.clip(den / 0.05, 0, 1)[..., None]  # 遠くまで信用できる点が無ければ 0 へ
    c = cv2.GaussianBlur(conf, (0, 0), 1.5)[..., None]
    return (c * f + (1 - c) * fill).astype(np.float32), float(conf[valid].mean())


def sample(arr: np.ndarray, q: np.ndarray) -> np.ndarray:
    """arr (S, S, C) を点 q (n, 2) で双線形に引く。"""
    out = cv2.remap(
        arr,
        q[:, 0].reshape(1, -1).astype(np.float32),
        q[:, 1].reshape(1, -1).astype(np.float32),
        cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_REPLICATE,
    )
    return out.reshape(len(q), -1)


def densify(
    P: np.ndarray, tris: np.ndarray, grays: list[np.ndarray], S: int, args
) -> tuple[np.ndarray, np.ndarray, list[float]]:
    maps, hole = tri_maps(P, tris, S)
    K = len(grays)
    warped = [
        cv2.remap(
            g, maps[k][..., 0], maps[k][..., 1], cv2.INTER_LINEAR, borderValue=255
        )
        for k, g in enumerate(grays)
    ]
    valid = ~hole
    flows, confs = [np.zeros((S, S, 2), np.float32)], [1.0]
    for k in range(1, K):
        if args.no_flow:
            flows.append(np.zeros((S, S, 2), np.float32))
            confs.append(0.0)
            continue
        f, c = residual_flow(warped[0], warped[k], valid, args)
        flows.append(f)
        confs.append(c)
    s = args.step
    gx = np.unique(np.r_[np.arange(0, S, s), S - 1]).astype(np.float32)
    G = np.stack(np.meshgrid(gx, gx), -1).reshape(-1, 2)  # 行ごと (y が外側)
    n = len(gx)
    gi = np.clip(np.round(G).astype(int), 0, S - 1)
    ok0 = valid[gi[:, 1], gi[:, 0]]
    U = np.stack([sample(flows[k], G) for k in range(K)]).reshape(K, n, n, 2)
    # 格子のマスを 2 つの三角形に
    r, c = np.mgrid[0 : n - 1, 0 : n - 1]
    v00 = (r * n + c).ravel()
    v01, v10, v11 = v00 + 1, v00 + n, v00 + n + 1
    T = np.concatenate([np.stack([v00, v01, v11], 1), np.stack([v00, v11, v10], 1)])

    def place(U):
        ok = ok0.copy()
        pos = []
        for k in range(K):
            q = G + U[k].reshape(-1, 2)
            qi = np.clip(np.round(q).astype(int), 0, S - 1)
            ok &= valid[qi[:, 1], qi[:, 0]]
            pos.append(sample(maps[k], q))
        pos = np.stack(pos)  # (K, n*n, 2)
        bad = np.zeros(len(T), bool)
        for k in range(K):
            a, b, cc = pos[k][T[:, 0]], pos[k][T[:, 1]], pos[k][T[:, 2]]
            cross = (b[:, 0] - a[:, 0]) * (cc[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (
                cc[:, 0] - a[:, 0]
            )
            bad |= cross <= 0.05 * s * s
        return pos, ok, bad

    # 裏返る三角形の周りだけ、フローを近くの格子点の平均へ寄せる (穴を作らないため)。
    # フローが 0 になればまばらなメッシュの写像に戻り、そちらは裏返らない
    pos, ok, bad = place(U)
    for _ in range(args.repair):
        tb = bad & ok[T].all(1)
        if not tb.any():
            break
        mark = np.zeros(n * n, np.uint8)
        mark[T[tb].ravel()] = 1
        mark = cv2.dilate(mark.reshape(n, n), np.ones((3, 3), np.uint8)) > 0
        P_ = np.pad(U, ((0, 0), (1, 1), (1, 1), (0, 0)), mode="edge")
        avg = (P_[:, :-2, 1:-1] + P_[:, 2:, 1:-1] + P_[:, 1:-1, :-2] + P_[:, 1:-1, 2:]) / 4
        U = np.where(mark[None, ..., None], avg * args.decay, U)
        pos, ok, bad = place(U)
    keep = ok[T].all(1) & (~bad | args.keep_folded)
    bad &= ok[T].all(1)
    folded = int(bad.sum())
    T = T[keep]
    used, inv = np.unique(T, return_inverse=True)
    return pos[:, used], inv.reshape(-1, 3).astype(np.uint16), confs[1:], folded


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument(
        "--bundle", required=True, help="元の束 (manifest.json のあるディレクトリ)"
    )
    ap.add_argument("--out", required=True)
    ap.add_argument("--step", type=int, default=6, help="格子の間隔 (px)")
    ap.add_argument(
        "--dark", type=int, default=120, help="これより暗い画素を線とみなす"
    )
    ap.add_argument(
        "--fb",
        type=float,
        default=1.0,
        help="往復の誤差がこれ未満のフローだけ信用する (px)",
    )
    ap.add_argument(
        "--dis", choices=["fine", "medium"], default="fine", help="DIS の設定"
    )
    ap.add_argument(
        "--trust",
        choices=["all", "lines"],
        default="all",
        help="どのフローを使うか (residual_flow の説明)",
    )
    ap.add_argument("--smooth", type=float, default=0, help="フローをぼかす σ (px)。0 でそのまま")
    ap.add_argument(
        "--repair", type=int, default=300, help="裏返る所のフローをならす回数の上限 (0 で捨てるだけ)"
    )
    ap.add_argument(
        "--decay", type=float, default=0.95, help="ならすたびにフローを縮める率 (ならしで解けない折れを 0 へ寄せて解く)"
    )
    ap.add_argument(
        "--keep-folded", action="store_true", help="ならしても裏返る三角形を捨てずに残す"
    )
    ap.add_argument("--max-flow", type=float, default=20)
    ap.add_argument("--fill-sigma", type=float, default=12)
    ap.add_argument(
        "--no-flow", action="store_true", help="フローで直さず格子にだけする (比べる用)"
    )
    ap.add_argument("--only", type=int, nargs="*", help="この番号の単体だけ (試す用)")
    args = ap.parse_args()

    src, out = Path(args.bundle), Path(args.out)
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(src, out)
    m = json.loads((src / "manifest.json").read_text())
    S = m["size"]
    grays = {}
    for si, s in enumerate(m["simplices"]):
        if args.only and si not in args.only:
            continue
        K = len(s["keys"])
        P = np.array(s["points"], np.float32).reshape(K, -1, 2)
        tris = np.array(s["tris"], np.int64).reshape(-1, 3)
        for k in s["keys"]:
            if k not in grays:
                grays[k] = key_gray(src, m["keys"][k])
        pos, T, confs, folded = densify(P, tris, [grays[k] for k in s["keys"]], S, args)
        name = f"mesh/s{si:03d}.bin"
        (out / "mesh").mkdir(exist_ok=True)
        # 点は 1/8 px の int16 (キー数 × 点数 × 2)、続けて三角形の頂点番号 uint16
        with open(out / name, "wb") as fp:
            fp.write(np.round(pos * 8).astype(np.int16).tobytes())
            fp.write(T.tobytes())
        s["mesh"] = {"src": name, "n": int(pos.shape[1]), "nt": int(T.size)}
        s["points"], s["tris"] = [], []
        poses = [m["keys"][k]["pose"] for k in s["keys"]]
        print(
            f"simplex {si} {poses}: {pos.shape[1]} points, {len(T)} tris, {folded} folded, flow conf {[round(c, 2) for c in confs]}"
        )
    (out / "manifest.json").write_text(json.dumps(m, ensure_ascii=False))
    print(f"-> {out}")


if __name__ == "__main__":
    main()
