# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["numpy", "opencv-python", "scipy"]
# ///
"""layers.json のキーを、ビューアが読む 1 つの束 (out/bundle/) にまとめる。

- キー: 向き (yaw, pitch) ごとの土台・瞳 (左右別)・眼鏡・口の形・おさげ
- 単体 (simplex): 向きの空間で隣り合うキーの組。2 つ (yaw だけ) か 3 つ (yaw と pitch)。
  組ごとに対応点を取り (002 の sparse: 角を LK で往復して追う)、三角形メッシュにする。
  離れたキーへは、素材の続きのフレームを 1 つずつたどって追う (FrameGraph)

向きの空間の分割は、キーの (yaw, pitch) の Delaunay。pitch が全部 0 なら yaw の隣どうしの線分になる。

例:
  uv run experiments/007-face-driven-avatar/build/bundle.py --max-yaw 60
"""

from __future__ import annotations

import argparse
import importlib.util
import shutil

import cv2
import numpy as np
from scipy.spatial import Delaunay

from common import OUT, REPO, crop_rgba, load_json, read, save_json

EDGE_N = 9


def load_ponytail_finder():
    path = REPO / "experiments/005-orbit-ponytail-sway/extract_ponytail.py"
    spec = importlib.util.spec_from_file_location("extract_ponytail", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.find


# ---- 対応点 ----


def track(
    ga: np.ndarray, gb: np.ndarray, pa: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    lk = dict(winSize=(31, 31), maxLevel=4)
    pb, st, _ = cv2.calcOpticalFlowPyrLK(ga, gb, pa, None, **lk)
    pa2, st2, _ = cv2.calcOpticalFlowPyrLK(gb, ga, pb, None, **lk)
    good = (
        (st[:, 0] == 1)
        & (st2[:, 0] == 1)
        & (np.linalg.norm(pa - pa2, axis=2)[:, 0] < 1.0)
    )
    return pb, good


class FrameGraph:
    """素材のフレームを、続きのフレームどうしでつないだグラフ。

    離れたキー (例: 回転の yaw 15° と、上を向く動画の yaw 30°) を直接 LK で追うと外れる。
    回転動画の隣のフレーム、上下の動画の続きのフレーム、上下の動画の先頭とその元の回転のフレーム (seed) をつなぎ、
    キーからキーへは最短の道に沿って 1 つずつ追う。
    """

    def __init__(self, src: dict):
        self.path_of = {f["id"]: f["orig"] for c in src["clips"] for f in c["frames"]}
        self.adj: dict[str, set[str]] = {k: set() for k in self.path_of}
        for c in src["clips"]:
            ids = [f["id"] for f in c["frames"]]
            if c.get("seed"):
                ids = [c["seed"], *ids]
            for a, b in zip(ids, ids[1:]):
                self.adj[a].add(b)
                self.adj[b].add(a)
        # 動画でつながっていないフレームどうしを直接つなぐ辺 (任意。例: 別の回転動画の同じ yaw のフレーム)
        for a, b in src.get("links", []):
            self.adj[a].add(b)
            self.adj[b].add(a)
        self._gray: dict[str, np.ndarray] = {}

    def gray(self, fid: str) -> np.ndarray:
        if fid not in self._gray:
            self._gray[fid] = cv2.cvtColor(read(self.path_of[fid]), cv2.COLOR_BGR2GRAY)
        return self._gray[fid]

    def path(self, a: str, b: str) -> list[str]:
        prev, todo = {a: None}, [a]
        while todo:
            nxt = []
            for u in todo:
                for v in sorted(self.adj[u]):
                    if v not in prev:
                        prev[v] = u
                        nxt.append(v)
            todo = nxt
        if b not in prev:
            raise ValueError(f"{a} と {b} をつなぐフレームの道が無い")
        out = [b]
        while out[-1] != a:
            out.append(prev[out[-1]])
        return out[::-1]


def spread_corners(
    g: np.ndarray, n: int, cell: int = 48, per_cell: int = 2
) -> np.ndarray:
    """角を画面全体に散らして取る。強い順に n 個だと眼鏡の枠に集まり、頭の輪郭に点が乗らない。

    マス (cell px) ごとに強い順で per_cell 個までにし、マスを跨いで強い順に n 個まで取る。
    """
    pa = cv2.goodFeaturesToTrack(g, maxCorners=4000, qualityLevel=0.01, minDistance=12)
    count: dict[tuple[int, int], int] = {}
    keep = []
    for i, (x, y) in enumerate(pa[:, 0]):
        c = (int(x) // cell, int(y) // cell)
        if count.get(c, 0) < per_cell:
            count[c] = count.get(c, 0) + 1
            keep.append(i)
            if len(keep) >= n:
                break
    return pa[keep]


def correspond(graph: FrameGraph, ids: list[str], max_pts: int = 600) -> np.ndarray:
    """各キーの角を、ほかのキーへフレームの道に沿って追い、全部を合わせる。戻り値は (キー数, 点数, 2)。

    1 つのキーの角だけだと、道が長い (向きが離れた) 組で輪郭の点が途中で消え、輪郭がメッシュに乗らない。
    どのキーからも角を取ると、そのキーの輪郭の点が残りやすい。画面の縁の点は固定で足す。
    """
    groups = []
    for j, src in enumerate(ids):
        pa = spread_corners(graph.gray(src), max_pts // len(ids))
        good = np.ones(len(pa), bool)
        pts = []
        for dst in ids:
            if dst == src:
                pts.append(pa)
                continue
            route = graph.path(src, dst)
            p = pa
            for u, v in zip(route, route[1:]):
                p, ok = track(graph.gray(u), graph.gray(v), p)
                good &= ok
            pts.append(p)
        groups.append(np.stack([p[good, 0] for p in pts]))
    P = np.concatenate(groups, 1)
    # 近すぎる点 (別のキーから同じ角を取ったもの) は 1 つにする
    keep, taken = [], []
    for i, q in enumerate(P[0]):
        if all(np.hypot(*(q - t)) >= 6 for t in taken):
            keep.append(i)
            taken.append(q)
    P = P[:, keep]
    h, w = graph.gray(ids[0]).shape
    edge = [(x, y) for x in np.linspace(0, w - 1, EDGE_N) for y in (0, h - 1)]
    edge += [(x, y) for y in np.linspace(0, h - 1, EDGE_N)[1:-1] for x in (0, w - 1)]
    E = np.repeat(np.array(edge, np.float32)[None], len(ids), 0)
    return np.concatenate([P, E], 1)


def triangulate(P: np.ndarray) -> np.ndarray:
    """キーの平均位置で三角形を切る。どのキーでも裏返る三角形は捨てる (隙間は周りが埋める)。"""
    tri = Delaunay(P.mean(0)).simplices
    keep = np.ones(len(tri), bool)
    sign0 = None
    for k in range(P.shape[0]):
        a, b, c = P[k][tri[:, 0]], P[k][tri[:, 1]], P[k][tri[:, 2]]
        cross = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (
            c[:, 0] - a[:, 0]
        )
        s = np.sign(cross)
        if sign0 is None:
            sign0 = s
        keep &= s == sign0
    return tri[keep]


# ---- 向きの空間 ----


def measure_yaw(recs: list[dict]) -> dict[str, float]:
    """キーの絵から yaw (度) を見積もる。動画のフレーム番号から付けた yaw は、動画の回る速さが
    一定でない (回り始めが遅い、段ごとに速さが違う) とずれるので、絵に描かれた向きで付け直す。

    - 段 (同じ pitch) ごとに、yaw 0 のキーからの口の中央の横のずれ dx を測り、yaw = asin(dx / R)
    - R (口の、回転の軸からの距離) は全段で 1 つ。両目の間隔 d から cos(yaw) = d / d0 で測った
      yaw (15〜50° のもの。正面近くは acos が鈍い) に sin を合わせて決める
    口が無いキーと、段に yaw 0 のキーが無い段は、元の yaw のまま
    """
    rows: dict[float, list[dict]] = {}
    for r in recs:
        rows.setdefault(r["pose"][1], []).append(r)
    samples, dxs = [], {}
    for rs in rows.values():
        z = next((r for r in rs if r["pose"][0] == 0 and r.get("mouth")), None)
        if z is None:
            continue
        c = z["mouth"]["mid"][0]
        ez = [e for e in z["eyes"] if e]
        d0 = abs(ez[1]["center"][0] - ez[0]["center"][0]) if len(ez) == 2 else None
        for r in rs:
            if not r.get("mouth"):
                continue
            dx = r["mouth"]["mid"][0] - c
            dxs[r["id"]] = dx
            es = [e for e in r["eyes"] if e]
            if d0 and len(es) == 2:
                d = abs(es[1]["center"][0] - es[0]["center"][0])
                t = np.degrees(np.arccos(min(1.0, d / d0)))
                if 15 < t < 50:
                    samples.append((abs(dx), np.sin(np.radians(t))))
    if len(samples) < 5:
        raise SystemExit("yaw を測れない: 両目と口のあるキーが足りない")
    A = np.array(samples)
    R = float(A[:, 0] @ A[:, 1] / (A[:, 1] @ A[:, 1]))
    print(f"measure_yaw: R={R:.1f}px ({len(A)} keys)")
    return {
        k: round(float(np.degrees(np.arcsin(np.clip(dx / R, -1, 1)))), 2)
        for k, dx in dxs.items()
    }


def pick_measured(
    recs: list[dict], measured: dict[str, float], max_yaw: float, step: float
) -> list[dict]:
    """測った yaw でキーを選ぶ。回る速さが一定でない動画 (回り始めが遅いなど) では、フレーム番号の
    yaw で選ぶと、測った yaw が正面の近くに固まり (同じ向きのキーが並ぶ)、端の向きが足りなくなる。

    段 (同じ pitch) ごとに、yaw 0 のキーから左右へ測った yaw の順にたどり、前に選んだキーから
    step / 2 以上離れたキーだけを、|yaw| が max_yaw + step / 2 以下の範囲で選ぶ。測れなかったキーは元の yaw で選ぶ
    """
    yaw = lambda r: measured.get(r["id"], r["pose"][0])  # noqa: E731
    rows: dict[float, list[dict]] = {}
    for r in recs:
        rows.setdefault(r["pose"][1], []).append(r)
    out = []
    for rs in rows.values():
        zero = next((r for r in rs if r["pose"][0] == 0), None)
        if zero is None:
            out += [r for r in rs if abs(yaw(r)) <= max_yaw + 1e-6]
            continue
        out.append(zero)
        for side in (-1, 1):
            last = yaw(zero)
            # フレームの順 (元の yaw の順) にたどる。測った yaw が戻るキー (測り違い) は飛ばす
            for r in sorted(
                (r for r in rs if r["pose"][0] * side > 0),
                key=lambda r: abs(r["pose"][0]),
            ):
                y = yaw(r)
                if abs(y) > max_yaw + step / 2:
                    break
                if (y - last) * side >= step / 2:
                    out.append(r)
                    last = y
    return out


def pose_simplices(poses: np.ndarray) -> list[list[int]]:
    if np.ptp(poses[:, 1]) < 1e-6:
        order = np.argsort(poses[:, 0])
        return [[int(order[i]), int(order[i + 1])] for i in range(len(order) - 1)]
    return [sorted(map(int, s)) for s in Delaunay(poses).simplices]


# ---- main ----


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--max-yaw", type=float, default=60)
    ap.add_argument("--step", type=float, default=5, help="yaw のキーの間隔 (度)")
    ap.add_argument(
        "--measure-yaw",
        action="store_true",
        help="キーの yaw を、フレーム番号から付けた値でなく絵の口と目の位置から測った値にする",
    )
    args = ap.parse_args()

    L = load_json(OUT / "layers.json")
    src = load_json(OUT / "sources.json")
    origs = {f["id"]: f["orig"] for c in src["clips"] for f in c["frames"]}
    on_step = [
        r
        for r in L["frames"].values()
        if abs(r["pose"][0] / args.step - round(r["pose"][0] / args.step)) < 1e-6
    ]
    if args.measure_yaw:
        measured = measure_yaw(on_step)
        recs = pick_measured(on_step, measured, args.max_yaw, args.step)
    else:
        measured = {}
        recs = [r for r in on_step if abs(r["pose"][0]) <= args.max_yaw + 1e-6]
    recs.sort(key=lambda r: (r["pose"][1], r["pose"][0]))
    dest = OUT / "bundle"
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    find_ponytail = load_ponytail_finder()

    keys = []
    for i, r in enumerate(recs):
        lay = OUT / "layers" / r["id"].replace("/", "_")
        kd = dest / f"k{i:02d}"
        kd.mkdir()
        shutil.copy(lay / "base.jpg", kd / "base.jpg")
        key = {"id": r["id"], "pose": r["pose"], "base": f"k{i:02d}/base.jpg"}
        if (
            lay / "face.jpg"
        ).exists():  # 010: 部品つきの元の絵 (眉を測る元。土台には眉が無い)
            shutil.copy(lay / "face.jpg", kd / "face.jpg")
            key["face"] = f"k{i:02d}/face.jpg"
        if r["id"] in measured:
            # label: 素材で付けた向き (フレーム番号からの値)。pose は測った値
            key["label"] = r["pose"]
            key["pose"] = [measured[r["id"]], r["pose"][1]]

        # 瞳: 左右を別の画像にする (まばたきを片目ずつ)
        eyes = []
        if "pupils" in r:
            pim = cv2.imread(str(lay / "pupils.png"), cv2.IMREAD_UNCHANGED)
            px, py, _, _ = r["pupils"]["rect"]
            full = np.zeros((L["size"], L["size"], 4), np.uint8)
            full[py : py + pim.shape[0], px : px + pim.shape[1]] = pim
            for e, eye in enumerate(r["eyes"]):
                if eye is None:
                    eyes.append(None)
                    continue
                x, y, w, h = eye["rect"]
                m = np.zeros(full.shape[:2], np.uint8)
                m[max(y - 6, 0) : y + h + 6, max(x - 6, 0) : x + w + 6] = 1
                cr = crop_rgba(full[..., :3], full[..., 3] * m)
                name = f"k{i:02d}/eye{e}.png"
                cv2.imwrite(str(dest / name), cr[0])
                eyes.append(
                    {
                        "src": name,
                        "rect": cr[1],
                        "center": eye["center"],
                        "w": eye["w"],
                        "h": eye["h"],
                    }
                )
        key["eyes"] = eyes
        if "glasses" in r:
            shutil.copy(lay / "glasses.png", kd / "glasses.png")
            key["glasses"] = {
                "src": f"k{i:02d}/glasses.png",
                "rect": r["glasses"]["rect"],
            }
        key["mouth"] = r["mouth"]

        # 線の色: 元の絵の暗い画素の中央値。閉じた目・口を描くのに使う
        o = read(origs[r["id"]])
        dark = o[cv2.cvtColor(o, cv2.COLOR_BGR2GRAY) < 60]
        b, g, rr = np.median(dark, 0) if len(dark) else (40, 30, 30)
        key["line_color"] = [int(rr), int(g), int(b)]

        # おさげ: 005 と同じ見つけ方。マスクは σ12 でぼけているので 1/4 で持つ
        base = cv2.imread(str(kd / "base.jpg"))
        pt, mask = find_ponytail(base)
        if pt:
            small = cv2.resize(
                mask, None, fx=0.25, fy=0.25, interpolation=cv2.INTER_AREA
            )
            cv2.imwrite(str(kd / "ponytail.png"), small)
            key["ponytail"] = {**pt, "mask": f"k{i:02d}/ponytail.png"}
        keys.append(key)

    poses = np.array([k["pose"] for k in keys], np.float64)
    graph = FrameGraph(src)
    simplices = []
    for s in pose_simplices(poses):
        # 対応点は眼鏡・瞳のある元の絵で取る (角が多い)
        P = correspond(graph, [keys[k]["id"] for k in s])
        tris = triangulate(P)
        simplices.append(
            {
                "keys": s,
                "points": [np.round(p, 1).flatten().tolist() for p in P],
                "tris": tris.flatten().tolist(),
            }
        )
        print(
            f"simplex {[keys[k]['pose'] for k in s]}: {P.shape[1]} points, {len(tris)} tris"
        )

    save_json(
        dest / "manifest.json",
        {
            "version": 1,
            "size": L["size"],
            "keys": keys,
            "simplices": simplices,
        },
        indent=None,
    )
    print(f"{len(keys)} keys, {len(simplices)} simplices -> {dest}")


if __name__ == "__main__":
    main()
