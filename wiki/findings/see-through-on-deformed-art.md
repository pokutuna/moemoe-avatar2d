---
type: Finding
title: デフォルメ絵での See-through の挙動
description: 太い主線のデフォルメ絵で See-through を 2 回試して分かったこと。頭が画面の大半を占め背景が白のままだと顔のパーツの分解が崩れ、前髪が消える。背景を抜いて頭を小さくすると前髪・目・メガネは取れるが、後ろ髪が face に吸収され、ポニーテールは tail と判定される。この絵柄では叩き台を作り手で直す使い方になる
tags: [segmentation]
timestamp: 2026-10-13T05:00:00+09:00
sources:
  - wiki/notes/20261013-try-see-through.md
---

# デフォルメ絵での See-through の挙動

[See-through](../research/see-through-layer-decomposition.md) を、太い主線のゆるいデフォルメ絵 (`imgs/yokko-gen.png`) で 2 回試した結果から。
根拠は [試した記録](../notes/20261013-try-see-through.md)。試したのは 1 キャラ・解像度 768 だけで、一般化はしていない。

## 分かったこと

- **入力の準備が結果を大きく左右する**。背景が白のままで、頭が画面の大半を占める絵だと、顔のパーツの分解が崩れた (6 層だけ。前髪が消えて後ろ髪の補完で塗りつぶされ、顔全体が `mouth` に入った)
- **背景を抜き、1280 のキャンバスに長辺 70 % で置くと大きく改善した**。前髪・白目・瞳・眉・メガネが正しく取れ、顔の下地の補完も自然だった
  - 構図と背景のどちらが効いたかは切り分けていない
- **それでも崩れる所**:
  - 後ろ髪が別の層にならず、`face` に吸収された
  - ポニーテールは分類に無いので `tail` (尻尾) と判定され、付け根とヘアゴムは `front hair` に混ざった。試用記事のサイドポニーと同じ失敗
  - 層の外の薄いノイズが多い
- **元の絵に描かれていない部位 (鼻・耳・まつ毛) は出ない**。デフォルメ絵では層の数がもともと少ない

## このプロジェクトへの示唆 (解釈)

- 入力は「背景透過・正方形・頭を小さめに置く」を前処理の決まりにする
- この絵柄では、See-through は叩き台を作り、手で直す (層の改名、混ざった線の消去) 使い方になる。完全に自動で層を作る前提は置かない
- 後ろ髪が分かれないと、[2.5D の層分け](../research/2.5d-cartoon-models.md) (後ろ髪・顔・前髪の 3 層) をこの絵柄で自動化するのは難しい
- Anime2.5DRig に入れるなら `tail` を `back hair` に改名する必要がある (尻尾は体に付く部品として扱われるため。[Anime2.5DRig](../research/anime-2.5d-rig.md))
- 隣り合う角度の絵で層の分け方が揃うかは未確認 ([See-through を試す](../ideas/try-see-through.md) の手順 2)

## 関連

- [試した記録 (2026-10-13)](../notes/20261013-try-see-through.md)
- [See-through を試す](../ideas/try-see-through.md)
- [See-through (層分解)](../research/see-through-layer-decomposition.md)
- [Anime2.5DRig](../research/anime-2.5d-rig.md)
