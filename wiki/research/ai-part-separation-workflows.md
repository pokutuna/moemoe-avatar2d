---
type: Research
title: AI でパーツを切り出すワークフロー
description: 2D アバター用のパーツ分けに AI をどう使っているかの調査。個人制作では画像編集モデルに「消して、他は変えない」と頼んで下の層 (顔の土台・耳・胴) を作り、見える部品は元の絵から人が切る使い方が実用になっていて、一発でパーツシートを出させる試みは失敗している。研究では Bunraku (2026) が Qwen-Image-Layered を Live2D データで学習し、層 → alpha からの Delaunay メッシュ → キーポーズごとの頂点のずれ、という構成を取る。動画を 1 フレームの編集に合わせて変える API (Luma Modify など) もある
tags: [segmentation, image-generation, video-generation, live2d, inochi2d, prior-art]
timestamp: 2026-10-13T16:00:00+09:00
sources:
  - https://note.com/eruthiana/n/na64564ecdada
  - https://zenn.dev/riti0208/articles/db69f68eaab5d1
  - https://karamaru-alpha.com/posts/init-vtuber/
  - https://arxiv.org/html/2607.27348v1
  - https://github.com/QwenLM/Qwen-Image-Layered
  - https://docs.lumalabs.ai/docs/modify-video
---

# AI でパーツを切り出すワークフロー

2026-10-13 の調査。このプロジェクトでは See-through のような一発の層分解は使わない方針 ([See-through をデフォルメ絵で試した](../findings/see-through-on-deformed-art.md))。代わりに、AI の得意な所だけを組み合わせる方法を探した。

## 個人制作での使われ方

### 画像編集で「下の層」を作り、見える部品は人が切る

[エルティアナ氏の制作記](https://note.com/eruthiana/n/na64564ecdada) (Live2D 用 PSD を約 2 日で準備)。

- 顔の土台: Nano Banana2 に「前髪、横髪、目、眉毛、鼻、口を消してください。その他の部分には一切変更を加えないでください」と頼み、のっぺらぼうの顔を作った
- 耳: 前髪・横髪・もみあげを消させて、隠れていた耳を出した。出力をそのまま部品にした
- 胴: 胸のリボン・首から上・ツインテールを消させた。4K で出して、そのまま使える大きさにした
- ツインテール: 元の絵を参照させて、髪の束だけを取り出させた。赤みがかったので色を補正した
- 前髪・腕・スカートなど見える部品は、元の絵から手で切った
- 失敗: 細かい装飾 (リボンの紋章) が崩れる。色がずれる。対策は 2 倍に拡大した元の絵から手で切る、色補正

[riti0208 氏の記事](https://zenn.dev/riti0208/articles/db69f68eaab5d1) (nano-banana で作った絵を Krita で層に分け、Inochi Creator で動かす)。

- 隠れている部分を指定して nano-banana に描かせる方法が「かなり有効」で、パーツ分けの作業のほぼすべてだった
- 左右を向いた絵を先に nano-banana で作っておき、それに合わせて組むとよい
- Inochi Creator は Krita の KRA を層ごと読める

[からまる氏の記事](https://karamaru-alpha.com/posts/init-vtuber/) (2024 年頃、AI 以前の手作業)。

- Photoshop で約 20 層に手で分け、髪の後ろの肌などを手で描き足して 12 時間以上
- 色だけで層を分ける layerdivider は、部品として分けられないので使わなかった

### 一発でパーツシートを出させる試みは失敗

検索結果の要約で見ただけ (未読): nano-banana に Live2D 用のパーツシート (透過背景・隠れた部分の補完つき) を出させた投稿では、本人が「それっぽい出力」にとどまると書いている。別の検証記事も完全自動化は難しいとしている。

## 研究: Bunraku (2026)

[Bunraku](https://arxiv.org/html/2607.27348v1): 1 枚の絵から、編集できる Live2D のデータ (順序つき RGBA の層、層ごとの三角形メッシュ、パラメータのキーポーズごとの頂点のずれ) を作る。

- 層分け: [Qwen-Image-Layered](https://github.com/QwenLM/Qwen-Image-Layered) から始めて、約 1 万体の Live2D モデルで追加学習。Live2D 向けの 8 分類 32 小分類。隠れた部分も補完する
- メッシュ: 学習なし。層の alpha が 4 を超える所を中身とし、3px 太らせて境界と内部の点を取り、Delaunay で三角形にする
- 動き: 全層の頂点を 1 つの列にした transformer (約 5.1M パラメータ) で、パラメータとキーポーズの値ごとに頂点のずれを予測する。実行時は前後のキーポーズを線形に混ぜ、パラメータどうしは足し算
- 角度の動きは動画生成ではなく、絵描きが組んだ約 1,443 体のリグから学習している。動画生成モデル (ToonCrafter, Wan2.2 など) は比較対象
- 著者が挙げる限界
  - 層の質が上限を決める。袖の途中で切れた層や、隠れた部分の補完が下手な層は、ずれの予測が正確でも破綻する
  - 小さい動きは大きめ、大きい振り向きは小さめに出る (1 点の回帰で平均化されるため、と著者)
  - パラメータの組み合わせは足し算だけ
- コード・重みの公開は本文では確認できなかった

### Qwen-Image-Layered

[GitHub](https://github.com/QwenLM/Qwen-Image-Layered): 画像を任意の枚数の RGBA の層に分ける (例は 3, 4, 8 層。層をさらに分けることもできる)。Apache-2.0。

- diffusers の `QwenImageLayeredPipeline`。推奨解像度 640
- プロンプトは画像全体 (隠れている物も含む) を説明するもので、各層の中身は指定できない
- 層を Qwen-Image-Edit で編集して重ね直すツールが付く
- 載っている例は写真・実写風で、イラスト・アニメでの性能は書かれていない

## 動画をまとめて編集する

[Luma の Modify Video](https://docs.lumalabs.ai/docs/modify-video): 元の動画とプロンプトに加え、先頭フレームの画像 (`first_frame`、任意だが推奨) を渡すと、動画をそれに合わせて作り直す。

- 元の動画への忠実さを adhere / flex / reimagine の 3 段階 (各 1〜3) で選ぶ。物を消すだけなら adhere が近いと思われる (推測)
- ドキュメントの表: ray-2 は最長 10 秒、ray-flash-2 は 15 秒。料金は 100 万画素あたり ray-2 $0.01582、ray-flash-2 $0.00544 (例: 720p 5 秒で $1.75 / $0.60)

検索結果の要約で見ただけ (未読、使う前に確認する):

- Runway Aleph 2.0: 1 フレームを編集すると、残りを合わせて変える。最長 30 秒、1080p、API は 1 秒 $0.28 とされる
- Kling O1: テキスト指示で動画を編集する (追加・削除を含む)
- Wan VACE はマスクで指定して消す方式。単体では消し残しや余計な物が出やすいので、先頭フレームを別のモデル (ObjectClear) で消してから VACE に渡す工夫がある (arXiv 2512.17650)
- 物を消す専用モデル: MiniMax-Remover (消す範囲のマスク動画を別に要る)、Netflix の VOID
- これらがアニメ・線画で検証された記録は見つからなかった

## 切り出し (セグメンテーション) と差分

検索結果の要約で見ただけ (未読):

- SAM 2/3 をアニメ・線画で測った報告は見つからなかった。一般的なセグメンテーションはアニメ絵が苦手という指摘はある
- 部品を消した絵を背景の基準 (clean plate) にして、元の絵との差を透明度にする difference matting は合成ソフトの定番。2 枚が画素単位でそろっていることが前提

## このプロジェクトへの示唆 (推測)

- AI に任せるのは「指定した物を消して、下を描く」こと。部品そのものは元の絵の画素から取る方が線がぶれない。実践者の使い方もこの分担になっている
- 画像編集モデルは他の所を微妙に変える (色・線) ことがある。差分で部品のマスクを作り、編集後の絵はマスクの内側だけ使えば、ずれが土台に入らない
- 角度ごとの一貫性は画像編集だけでは保証されない。正面 1 枚を編集して動画編集 (Modify など) で全フレームに広げる案がある (未検証)
- Bunraku の「層 → alpha からのメッシュ → キーポーズの頂点のずれ → 線形に混ぜる」は、[固定メッシュ + キーごとの頂点位置](avatar-deformation-techniques.md) の路線と同じ形。ずれを学習で出すか、回転動画の対応から出すかが違う
- 試した結果は [AI でパーツを切り出す実験](../ideas/ai-part-separation.md) に書く

## 関連

- [See-through](see-through-layer-decomposition.md)
- [See-through をデフォルメ絵で試した](../findings/see-through-on-deformed-art.md)
- [画像生成モデル](image-generation-models.md)
- [あいびぃ氏の事例](2d-avatar-ivy432hz.md)
- [目を描いた部品にする](../findings/eyes-as-drawn-part.md)
- [目・口の部品と重ね順](../ideas/face-parts-layering.md)
