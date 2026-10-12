---
type: Idea
title: See-through を Hugging Face Space で試す
description: See-through の公式デモ (ZeroGPU) を PRO の枠 (1 日 40 分) で短時間試す手順と確かめる項目。正面の絵 1 枚で層の質を見て、次に隣り合う角度の 2 枚で層の分け方が揃うかを見る。出力 PSD は Anime2.5DRig か Inochi Creator に入れて動かしてみる
tags: [segmentation, prior-art]
timestamp: 2026-10-13T05:00:00+09:00
resource: https://huggingface.co/spaces/24yearsold/see-through-demo
status: open
---

# See-through を Hugging Face Space で試す

[See-through](../research/see-through-layer-decomposition.md) が、このプロジェクトの絵でどこまで使えるかを短時間で確かめる。
ローカルは NVIDIA の GPU が要るので、公式の Hugging Face Space (ZeroGPU) を PRO アカウントで使う。

## 状況 (2026-10-13)

- 手順 1 (正面の絵 1 枚) まで実施し、いったん保留にした。結果は [試した記録](../notes/20261013-try-see-through.md)、分かったことは [デフォルメ絵での See-through の挙動](../findings/see-through-on-deformed-art.md)
- 手順 2 (隣り合う角度で層が揃うか) は、角度違いの絵ができてから行う

## 前提 (調査済み)

- Space: https://huggingface.co/spaces/24yearsold/see-through-demo
- PRO の ZeroGPU の枠は 1 日 40 分。最初に使ってから 24 時間で戻る
- 1 回は GPU 最大 120 秒。README の目安は 1280 px で 2〜3 分 (待ち時間込みと思われる)
- 見積もり (推測): 1 回 2〜3 分として、1 日 10 数回は回せる。768 px ならもっと
- 設定は解像度 (768〜1280)、seed、左右分割 (腕・目・耳) の 3 つ
- 混んでいる・失敗が続くときは、Space を自分のアカウントに複製する (PRO は ZeroGPU Space を 10 個まで持てる) か、ModelScope のデモを使う

## 入力の用意

- 背景を透過か単色にした、キャラ 1 人の絵。正方形にしておく (正方形でないと余白が足される)
- 正面〜やや斜め。顔の前に手や小物を置かない。口は少し開いている方が口の層を取りやすいという報告がある
- 1280×1280 程度

## 手順と確かめる項目

### 1. 正面の絵 1 枚 (2〜4 回)

- 1280 px、seed 42 固定。左右分割なし → ありの 2 回
- 確かめる:
  - 前髪・後ろ髪・顔が分かれるか。髪が顔の前後を回り込む所 (もみあげ、横の髪) がどちらの層に入るか
  - 顔の 7 部位 (face, eyebrow, eyelash, eyewhite, irides, mouth, nose) が取れるか
  - 目・口を消した顔の下地の補完が自然か (まばたき・口パクの下地にできるか)
  - 後ろ髪の、顔や首に隠れていた所の補完
  - ツインテール・ポニーテールなど、分類に無い髪がどこに入るか
- 余裕があれば 768 px でも 1 回回し、質の差を見る

### 2. 隣り合う角度の 2〜3 枚 (2〜3 回)

- 生成した角度違いの絵 (例: 正面と yaw 15°) を同じ設定・同じ seed で分解する
- 確かめる:
  - 同じ部位が同じ層に入るか (層の分け方が角度で揃うか)
  - 補完された中身 (後ろ髪の隠れていた所など) が絵ごとに大きく変わらないか
- ここが揃わないと、25 枚それぞれを分解して層ごとに混ぜる構成は取りにくい

### 3. 出力 PSD を動かしてみる (GPU の枠は使わない)

- [Anime2.5DRig](https://852wa.github.io/Anime2.5DRig/): PSD をブラウザに入れるだけで、まばたき・口パク・視差の首振りが付く。「1 枚の絵の視差だけで、どこまで見られるか」の比較の下限になる
- Inochi Creator に PSD を読み込み、パーツ分けの手作業がどこまで減るかを見る

## 結果の残し方

- 出力 PSD は 1 枚 8 MB 前後になる ([試用記事](https://lilting.ch/articles/see-through-anime-layer-decomposition))。コミットするかは別に決める
- 観測は `wiki/notes/yyyymmdd-try-see-through.md`、分かったことは `wiki/findings/` に書き、このページの `status` を更新する

## 関連

- [試した記録 (2026-10-13)](../notes/20261013-try-see-through.md)
- [See-through (層分解)](../research/see-through-layer-decomposition.md)
- [2.5D カートゥーンモデル](../research/2.5d-cartoon-models.md)
- [格子点の絵を画像生成で作る案](keyframes-by-image-generation.md)
- [Inochi2D](../research/inochi2d.md)
