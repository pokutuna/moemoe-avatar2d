# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["numpy", "opencv-python", "pillow", "torch", "torchvision", "transformers>=4.57"]
# ///
"""瞳 (虹彩) のマスクを SAM 2 で作り、回転動画の各フレームへ追う。layers.py が瞳の層に使う。

layers.py の瞳の取り方 (線より太い黒のかたまり) は、黒く塗った瞳を前提にしている。虹彩に色がつき、
上が暗く下が明るいグラデーションの絵では、暗い上半分とまつげしか取れず、明るい下半分が土台に残る。
SAM 2 は、点を 1 つ指定すると、虹彩の輪郭どおりのマスクを返す。

1. クリップの先頭のフレーム (正面) で、sources.json のヒントの瞳の位置を点として指定する。
   SAM 2 は候補を 3 つ返す (虹彩だけ、まつげまで、顔全体など)。面積が IRIS_AREA の範囲に入る候補のうち、
   いちばん凸な (凸包に対する面積の割合が大きい) ものを虹彩とする。まつげまで含む候補は凹む。
   ヒントが瞳の中の模様に当たると模様だけの候補になるので、ヒントの上下左右 10px にも点を置き、
   ヒントの位置を含む候補すべてから選ぶ (凸の度合いが同じなら面積の大きい方)
2. そのマスクを SAM 2 の動画モードの最初のフレームに与え、クリップのフレーム順に追う
   (各フレームを点で別々に指定すると、どの候補が虹彩になるかがフレームごとに変わる)
3. seed のあるクリップ (上下のキー) は、seed のフレームで見つけたマスクを先頭に置いて追う

入力は layers.py と同じく、眼鏡を消した絵 (ng) を元の絵に平行移動で合わせたもの。
出力は OUT/eye-masks.npz (フレーム id → (2, H, W) の bool。目が隠れたフレームはその目が全部 False)。
OUT/eye-masks.jpg に、いくつかのフレームでマスクを重ねた確認用の絵を書く。

例 (リポジトリのルートで):
  AVATAR_OUT=out/whale uv run experiments/007-face-driven-avatar/build/eyes_sam.py
"""

from __future__ import annotations

import time

import cv2
import numpy as np
import torch
from PIL import Image
from transformers import Sam2Model, Sam2Processor, Sam2VideoModel, Sam2VideoProcessor

from common import OUT, align_to, load_json, read

MODEL = "facebook/sam2.1-hiera-large"
IRIS_AREA = (
    1000,
    20000,
)  # 虹彩とみなす面積 (768px 四方の絵で。いまの 2 人の虹彩は 4000〜5000)
PROBES = [(0, 0), (0, -10), (0, 10), (-10, 0), (10, 0)]  # ヒントからずらして点を置く位置 (px)
MIN_AREA = 50  # 追った先のマスクがこれより小さければ、その目は隠れている


def solidity(m: np.ndarray) -> float:
    ys, xs = np.nonzero(m)
    hull = cv2.convexHull(np.stack([xs, ys], 1).astype(np.int32))
    return float(m.sum()) / max(cv2.contourArea(hull), 1.0)


def clean(m: np.ndarray) -> np.ndarray | None:
    """いちばん大きいかたまりだけ残し、穴 (瞳のハイライトなど) を埋める。"""
    n, lab, st, _ = cv2.connectedComponentsWithStats(m.astype(np.uint8), 8)
    if n < 2:
        return None
    k = 1 + int(np.argmax(st[1:, 4]))
    if st[k, 4] < MIN_AREA:
        return None
    one = (lab == k).astype(np.uint8)
    cs, _ = cv2.findContours(one, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    out = np.zeros_like(one)
    cv2.drawContours(out, cs, -1, 1, cv2.FILLED)
    return out.astype(bool)


def main() -> None:
    dev = "mps" if torch.backends.mps.is_available() else "cpu"
    src = load_json(OUT / "sources.json")
    imgs = {}
    for c in src["clips"]:
        for f in c["frames"]:
            if f["id"] in imgs:
                continue
            o = read(f["orig"])
            imgs[f["id"]] = align_to(o, read(f["ng"]))[0] if f.get("ng") else o
    rgb = lambda fid: Image.fromarray(cv2.cvtColor(imgs[fid], cv2.COLOR_BGR2RGB))  # noqa: E731
    size = imgs[next(iter(imgs))].shape[:2]

    ip = Sam2Processor.from_pretrained(MODEL)
    im = Sam2Model.from_pretrained(MODEL).to(dev)
    vp = Sam2VideoProcessor.from_pretrained(MODEL)
    vm = Sam2VideoModel.from_pretrained(MODEL).to(dev)

    def first_masks(fid: str) -> list[np.ndarray]:
        out = []
        for hx, hy in src["hints"]["eyes"]:
            cand = []
            for dx, dy in PROBES:  # ヒントが瞳の中の模様 (縦長の暗い所など) に当たると、そこだけの候補になる
                inp = ip(
                    images=rgb(fid),
                    input_points=[[[[hx + dx, hy + dy]]]],
                    input_labels=[[[1]]],
                    return_tensors="pt",
                ).to(dev)
                with torch.no_grad():
                    o = im(**inp, multimask_output=True)
                ms = ip.post_process_masks(o.pred_masks.cpu(), inp["original_sizes"])
                for m in ms[0][0].numpy().astype(bool):
                    if IRIS_AREA[0] <= m.sum() <= IRIS_AREA[1] and m[int(hy), int(hx)]:
                        cand.append((solidity(m), int(m.sum()), m))
            if not cand:
                raise SystemExit(f"{fid} の瞳 ({hx},{hy}) で虹彩らしい候補が無い")
            s, area, m = max(cand, key=lambda c: (round(c[0], 2), c[1]))
            print(f"{fid} eye ({hx},{hy}): area {area}, solidity {s:.2f}")
            out.append(m)
        return out

    found: dict[str, np.ndarray] = {}
    for c in src["clips"]:
        ids = [f["id"] for f in c["frames"]]
        if ids[0] in found:  # 正面は両方のクリップの先頭にある
            init = list(found[ids[0]])
        elif c.get("seed") and c["seed"] in found:
            ids = [c["seed"]] + ids
            init = list(found[c["seed"]])
        else:
            init = first_masks(ids[0])
        t = time.time()
        sess = vp.init_video_session(
            video=[rgb(i) for i in ids], inference_device=dev, dtype=torch.float32
        )
        vp.add_inputs_to_inference_session(
            inference_session=sess,
            frame_idx=0,
            obj_ids=list(range(1, len(init) + 1)),
            input_masks=[m.astype(np.float32) for m in init],
        )
        vm(inference_session=sess, frame_idx=0)
        for o in vm.propagate_in_video_iterator(sess, start_frame_idx=0):
            ms = (
                vp.post_process_masks(
                    [o.pred_masks], original_sizes=[list(size)], binarize=True
                )[0][:, 0]
                .cpu()
                .numpy()
            )
            fid = ids[o.frame_idx]
            if fid in found:  # 正面は両方のクリップに入る。先に追った方を使う
                continue
            eyes = [clean(m) for m in ms]
            found[fid] = np.stack(
                [e if e is not None else np.zeros(size, bool) for e in eyes]
            )
        hidden = sum(int(not m.any()) for i in ids for m in found[i])
        print(
            f"{c['name']}: {len(ids)} frames, hidden eyes {hidden} ({time.time() - t:.0f}s)"
        )

    np.savez_compressed(OUT / "eye-masks.npz", **found)

    # 確認用: 各クリップの先頭・中ほど・最後のフレームに重ねる
    rows = []
    for c in src["clips"]:
        fs = [f["id"] for f in c["frames"]]
        for fid in [fs[0], fs[len(fs) // 2], fs[-1]]:
            v = imgs[fid].copy()
            for m, col in zip(found[fid], [(0, 0, 255), (255, 0, 0)]):
                v[m] = (0.5 * v[m] + np.array(col) * 0.5).astype(np.uint8)
            rows.append(np.hstack([imgs[fid], v]))
    sheet = np.vstack(rows)
    cv2.imwrite(
        str(OUT / "eye-masks.jpg"),
        cv2.resize(sheet, None, fx=0.25, fy=0.25, interpolation=cv2.INTER_AREA),
    )
    print(f"{len(found)} frames -> {OUT / 'eye-masks.npz'}")


if __name__ == "__main__":
    main()
