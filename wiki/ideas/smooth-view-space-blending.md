---
type: Idea
title: 向きの空間の補間と色の重みを続くものにする案
description: 共通の基準メッシュにした後の次の段。形は重心座標 (区分線形で、キーの向きで動きが折れる) の代わりに自然近傍 (Sibson) か RBF で混ぜ、色の重みは時間に依存する切り替えをやめて、向きだけの連続な関数 (ULR 型の k 近傍の重み、または今の γ 乗) にする。ビューアだけの変更で、作り方は変わらない。未検証
tags: [morphing, face-tracking, web-runtime]
timestamp: 2026-12-16T03:00:00+09:00
status: open
---

# 向きの空間の補間と色の重みを続くものにする案

[向きのキーの間をつなぐ方式の比較](../research/view-morphing-approaches.md) の 3 位。[全キーで 1 つの基準メッシュを共有する案](shared-canonical-mesh.md) の後でないと効果が見えない。共有の案は 2026-12-15 に実装した。その後も、線が合わない所で色を取るキーが替わる跳びは、時間の溶かし (`ColorFade`) で抑えている (外すと止めたときに 6.43 回/秒ちらつく)。この案は**未検証**。

## 形: 区分線形の折れを消す

- [PSD (Lewis ら 2000)](https://www.scribblethink.org/Work/PSD/PSD.pdf) によると、形の線形補間では重みの時間変化をなめらかにしても、頂点の動く道は区分的に直線のままで、アニメーターに嫌われる
- 重心座標も同じで、キーの向きをまたぐたびに線の動く向きが折れる (解釈)
- 候補
  - 自然近傍 (Sibson) の重み: ボロノイの面積から作る。キーの位置で元の値に一致し、なめらかで、局所的で、パラメータが要らない ([Wikipedia](https://en.wikipedia.org/wiki/Natural_neighbor_interpolation))。yaw の間隔が不揃いな今のキーにそのまま使える
  - ガウスの RBF (PSD): 重みは連立一次方程式で前もって解く。広がり σ を決める必要がある。全キーに重みが乗る
- 解釈: 形は RBF でもよいが、色は近いキーだけで混ぜたい (二重線を増やさない) ので、局所的な自然近傍の方が形と色で同じ重みを使える

## 色: 時間でなく向きだけで決める

- [ULR (Buehler ら 2001)](https://www.eecs.harvard.edu/~sjg/papers/ulr.pdf) の重み: k 番目に近いキーの角度を閾値に `max(0, 1 − 角度の差 / 閾値)` を取って正規化する。キーが近い k 個から外れる所で重みがちょうど 0 になるので続く
- 今の γ 乗 (`experiments/007-face-driven-avatar/js/main.js` の `sharpen`、`renderer.js` の `inkSharp`・`occSharp`) は重みの連続な関数なので、それ自体は続く
- 続かないのは b1b64b8 の `ColorFade` (遊びを持たせて勝つキーを替え、0.15 秒で溶かす)。共通メッシュで形が続けば外して、γ 乗だけに戻す
- 自然近傍の重みに γ 乗を掛けても続く (解釈)

## 確かめ方

- `experiments/007-face-driven-avatar/build/flicker.py` で、止めたときのちらつきと、ゆっくり回したときの 1 コマあたりの変化量 (跳びが無いこと) を測る
- キーをまたぐときの線の動きの向きの折れは、線の点を追って速度ベクトルの向きの変化を測る (測り方は未作成)
- 重みの計算は 2 次元・101 点なので、1 コマごとに CPU で済む見積もり

## 関連

- [カメラで顔を止めているときの線のちらつき](../findings/tracking-flicker-at-simplex-edges.md)
- [アバターの動かし方と画像変形技術の概観](../research/avatar-deformation-techniques.md)
