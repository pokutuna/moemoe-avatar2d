---
type: Research
title: 設定画 (三面図・表情差分) を画像生成で作るノウハウ (2026-12)
description: キャラの設定画を画像生成で作り、以後の生成の参照画像にするための調査。先行例として DeepSeekちゃん (2 頭身の鯨のメイド、ファンの二次創作) を見た。コミュニティの資産庫に白背景の三面図 + 細部のシートがあり、動画・スタンプ・アニメのスプライトはその参照から作られている。スプライトの例では、まず承認済みの 1 枚 (canonical) を作り、毎回同じ外見の文を貼って状態ごとに生成していた。一般のノウハウ (正面を先に固める、段階を分ける、白背景・平らな照明、変えない範囲を書く、眉と口で表情を作る) と、このプロジェクトのキャラへの当てはめ (推測) をまとめた
tags: [image-generation, prior-art, license]
timestamp: 2026-12-13T22:30:00+09:00
sources:
  - https://genderswapai.com/ai-gijinka/deepseek/chibi
  - https://aigengtu.com/whale-chan
  - https://help.apiyi.com/en/deepseek-dafeiyu-whale-girl-ai-product-culture-en.html
  - https://github.com/MichaelfromSBS/deepseek-chan-pet
  - https://github.com/MichaelfromSBS/deepseek-chan-pet/blob/main/source/prompts.json
  - https://github.com/MichaelfromSBS/deepseek-chan-pet/blob/main/docs/ATTRIBUTION.md
  - https://aristotto.ai/blog/gpt-image-2-character-sheets
  - https://www.pixelsham.com/2026/04/18/creating-a-character-sheet-for-ai-videos-using-nano-banana/
  - https://blog.copainter.ai/expression-variation-guide/
  - https://zenn.dev/xei/articles/ai-manga-character-consistency
  - https://y-kitaro.hatenablog.com/entry/2026/03/02/221825
---

# 設定画 (三面図・表情差分) を画像生成で作るノウハウ (2026-12)

2026-12-13 に調査。目的は、表情差分を付ける前に、このプロジェクトのキャラ (`imgs/yokko-gen.png`) の設定画を作り、以後の生成で参照画像として使うこと。
モデルの比較は [元絵づくりの画像生成モデルと手法](image-generation-models.md) にあり、ここでは設定画の作り方に絞る。

## 結論 (解釈)

- 設定画は「一度作って承認し、以後すべての生成でそれを参照する」ためのもの。先行例 (DeepSeekちゃん) も一般の解説も、同じ流れをとっている
- 作る順は、正面 1 枚を固める → 三面図 → 表情 → 細部。1 回のプロンプトで全部を描かせない
- 参照画像は白背景、平らな照明、各コマの間を空けて切り出しやすくする
- 表情差分は「変えない範囲」を書き、眉と口で作る。顔の輪郭・髪・体は固定する
- 外見を 1 つの文に固定し、毎回そのまま貼る。変えるのはポーズ・表情・場面の指示だけ

## 先行例: DeepSeekちゃん (大肥鱼)

### キャラの成り立ち

- DeepSeek の公式マスコットではなく、コミュニティの二次創作。鯨の耳ひれ・尾、青のグラデーションの髪、紺と白のメイド服 ([aigengtu](https://aigengtu.com/whale-chan))
- 系譜 ([aigengtu](https://aigengtu.com/whale-chan)、[APIYI のブログ](https://help.apiyi.com/en/deepseek-dafeiyu-whale-girl-ai-product-culture-en.html), 2026-10-29)
  - 2025-06: 上善无形 が AI を使ってオリジナルの鯨娘「溟月」を作る
  - 2026-04: ZipZipPipe が DeepSeek の要素とメイド服を足す。三易生活の報道として、この段階の絵は GPT Image 2 で作られたという (APIYI のブログ経由の二次情報)
  - 2026-07-10 頃: 这个刀子真甜 が 2 頭身のデフォルメ版のアニメを出す。以後、スタンプやショート動画が大量に作られた
- 動画の生成モデル: 这个刀子真甜 の Bilibili の動画に `seedance2.0` のタグがあると検索結果の要約に出たが、動画ページは読んでいない (未確認)。aigengtu には「Updream で作った」とあるが、何のツールかは確かめていない

### 参照用のシート

[genderswapai のまとめ](https://genderswapai.com/ai-gijinka/deepseek/chibi) が、コミュニティの資産庫 (鲸鱼娘开源资产库) のシートを載せている。

- 1448×1086 の PNG、白背景。正面・横・背面の全身と、髪・小物・服の拡大を 1 枚に並べる
- 同じシートから正面・横・背面を切り出した PNG も配っている。場面の角度に合う 1 枚を参照に使う
- 冬服の版も同じ三面図の形で作られている (服だけ違う設定画)
- 使い方の手順
  1. 服・尾・角度が大事なら全体のシート、正面を向く場面なら正面の切り出しを参照に渡す
  2. 動き・表情・場面を書き、小さな体と見分けの手がかりを保つよう頼む
  3. 出力を見て、両耳のひれ・エプロンの鯨・尾が残っているか確かめる。崩れたら同じ参照で直す
- 書き出しのプロンプト例 (要約): 「参照画像の 2 頭身の鯨娘と同じキャラとして」と書き、見分けの手がかりを列挙し (体の頭身、丸顔、髪色、耳ひれ、リボン、メイド服、エプロンの鯨、尾)、場面を 1 文書き、「参照のデザインと色を保つ」で締める

### スプライトを作った例 (deepseek-chan-pet)

[deepseek-chan-pet](https://github.com/MichaelfromSBS/deepseek-chan-pet) は、Codex のペット (9 状態・57 コマのスプライト) を OpenAI の画像生成で作ったもの。使ったプロンプトが [`source/prompts.json`](https://github.com/MichaelfromSBS/deepseek-chan-pet/blob/main/source/prompts.json) に残っている。

- まず全身の基準画像 1 枚 (`source/canonical.png`、承認した 3 版目) を作り、以後の生成はすべてこれを参照する
- 各状態のプロンプトは同じ形
  - 「添付の canonical で同一性を、添付のレイアウトの下絵でコマ数・間隔・余白だけを決める。下絵は描かない」
  - 横 1 列に N コマ、平らな `#00FF00` の背景 (後で色抜きするため)。コマは見えない等幅の枠に 1 体ずつ中央に置く
  - 外見の文 (Identity) を毎回そのまま貼る。例: 大きな頭、短い体、くすんだ青紫の髪と毛先の色、アホ毛、青い目、紺のメイド服、金の縁、鯨のエプロン、ひれの髪飾り、鯨の尾
  - 画風の注意: 「2D アニメの絵、控えめなセル塗り、くすんだ青の配色と頭身を保つ」。崩れた点を名指しで足している (「髪は決して cyan にしない」「座っても頭を大きくせず、姿勢を低くする」)
  - 動きの規則: コマの間で大きさと足元の高さを保つ、ループの最初と最後を近くする、など
- 採用しなかった版を描き直した記録がある (高く跳ぶ動きを、低く静かな跳ねに直した)
- 生成は毎回結果が変わるので、選んだプロンプトだけを残している (`notes` の記述)
- [ATTRIBUTION.md](https://github.com/MichaelfromSBS/deepseek-chan-pet/blob/main/docs/ATTRIBUTION.md) は、元のキャラのデザインについて権利を主張しない、商用の許可にはならない、と書いている

### 権利

- 溟月 は 2026-08-02 に上善无形 が CC BY-NC-SA 4.0 で二次創作に開放した。ZipZipPipe はメイド版の商用利用を認めていない ([aigengtu](https://aigengtu.com/whale-chan))
- このプロジェクトでは手法の参考にするだけで、絵や設定は使わない

## 設定画の作り方 (一般の解説)

主に [Aristotto のガイド](https://aristotto.ai/blog/gpt-image-2-character-sheets) (2026-08-22) と [pixelsham のまとめ](https://www.pixelsham.com/2026/04/18/creating-a-character-sheet-for-ai-videos-using-nano-banana/) (2026-04-18) から。どちらも宣伝を含むブログで、検証の数字は無い。

### 何を載せるか

- 最低限: 正面・横・背面の全身。同じ頭身・同じ服・同じ細部
- 足すもの: 3/4 の角度、表情 3-4 種、服の部品・小物・素材の拡大
- 角度の数は 3-5 で足りることが多い。8 方向はゲームのスプライトや 3D の参照のときだけ
- 例 (pixelsham): 白背景、左に全身の正面・横・背面、右上に頭の 6 角度、右下に細部の拡大 6 つ。作ったシートを Seedance 2.0 の参照画像に渡す

### 作る順

- 先に正面 1 枚で頭身・輪郭・見分けの手がかりを決め、それを承認してから他の角度を作る。三面図を作った後で設計を変えると全部作り直しになる
- 段階を分ける: 三面図 → (承認) → 表情シート → 細部。1 回で全部を描かせると崩れやすい
- 角度を別々に作るなら正面から。背面は正面の頭身を写せる。3/4 は短縮があって最も難しいので最後にし、作り直しを見込む

### 書式

- 複数の角度は横長の画像に同じ大きさで並べる。1 体だけなら縦長 (2:3 くらい)
- 後でコマを切り出して参照に使うので、コマの間を空ける
- リグや 3D に使うなら A ポーズ (腕を 45° ほど下げる)。照明は平ら、背景は無地。影は輪郭を隠す
- 1 枚のシートに違う種類のポーズ (A ポーズと自然な立ち姿) を混ぜない
- 参照画像の背景色は出力に移る。暗い背景の立ち絵を渡すと出力も暗くなったので、白背景に直して渡すとよい ([Zenn の比較](https://zenn.dev/xei/articles/ai-manga-character-consistency), 2026-02-15)

### 使い方

- 以後の生成には、シート (または切り出した 1 コマ) と、短い外見の 1 文を毎回渡す。この 1 文は場面や角度が変わっても同一性をつなぎとめる錨になる
- 画像編集型のモデルでは「Change the pose: ...」「Change the scene: ...」のように、今の画像を変える形で書く。普通の生成の文で書くと別人が出た ([Zenn の比較](https://zenn.dev/xei/articles/ai-manga-character-consistency))
- 同じ比較で、汎用のマルチ参照モデル (FLUX.2 Pro) は猫耳を消すなどアニメ特有の部品を現実寄りに直してしまった。モデルは 2026-02 時点のもので、今のモデルにそのまま当てはまるかは不明

## 表情差分の作り方

主に [copainter の解説](https://blog.copainter.ai/expression-variation-guide/) (2026-08-18、2026-09 更新) から。自社ツールの宣伝を含む。

- 表情差分は、同じキャラ・同じ構図のまま、眉・目・口だけを替えた絵の組
- 感情は主に眉と口で決まる。目は最後に整える程度
  - 例: 笑顔は眉をややハの字・口角を上げる、怒りは眉の内側を下げる・への字、驚きは眉を上げる・口を丸く開く、照れは小さな口 + 頬の赤み
- 別人に見える原因の多くは、輪郭や目の位置まで動かしたこと。輪郭・髪・体は固定する
- 数の目安: 最小 4 種 (通常・笑顔・困り・怒り)、標準 6-8 種 (驚き・照れ・泣き・真顔を足す)。VTuber 向けは表情に加えて目パチ・口パクの部品が別に要る
- AI で作るときのプロンプト例: 「この画像の表情だけを笑顔に変更してください。輪郭・髪型・服・ポーズ・画風は一切変更しないでください」。**変えない範囲を必ず書く**
- 生成物は 1 枚絵なので、部品に分けるなら後でレイヤー分けが要る

顔だけを確実に変える方法として、SAM3 で顔の領域のマスクを作り、その中だけを SDXL で描き直す例がある ([kitaro の記事](https://y-kitaro.hatenablog.com/entry/2026/03/02/221825), 2026-03-02)。全体を i2i すると服のフリルや髪飾りが変わるが、マスクで顔の外を守ると保てた。

## このプロジェクトへの当てはめ (推測、未検証)

対象のキャラ (`imgs/yokko-gen.png`) は、黒く太い線、平らな塗り、バストアップ、眼鏡、茶髪、右肩に垂れるおさげ、ピンクの服。

- モデル: Nano Banana 3 は、このキャラの 5x5 のシートで絵柄をそろえられた実績がある ([向きのキーを 1 枚のシートで生成する](../findings/keyframe-sheet-generation.md))。比較の相手は、Arena のアニメ部門 1 位の GPT Image 2.5 Sunburst。DeepSeekちゃん の元の絵も GPT Image 系で作られたという
- 設定画の案 (2 枚に分ける)
  1. ~~三面図: 白背景、横長。元の絵と同じバストアップの正面 / 3/4 / 横 / 背面と、眼鏡・おさげの髪留めの拡大。全身にするかは決めていない (今のアバターはバストアップしか使わない)~~
     2026-12-13 に試した結果、三面図は画像生成で描かせず、360° 回転動画から切り出すことにした。描かせた三面図は線と顔の形が元の絵からずれた ([三面図は回転動画から切り出す](../findings/character-sheet-from-orbit.md))
  2. 表情シート: 元の絵と同じ構図・同じ大きさの正面の顔を 3x3 などに並べる。眉と目の形を替え、口は閉じた口のままにする
     Codex の内蔵画像生成と Nano Banana 3 で試し、ユーザーは Codex の版を選んだ (ジト目だけ Nano Banana 3) ([表情シートを画像生成で作る](../findings/expression-sheet-generation.md))
- 口は 007 で描いているので、表情シートで替えるのは眉・目・頬の赤み・汗など。表情ごとの差を部品として取り出せるよう、構図と大きさを元の絵と揃えることが大事
- 眼鏡の有る版と無い版の両方を作るか、眼鏡を別の部品にする ([部品の分け方](../ideas/part-split-for-distribution.md))
- 外見の 1 文を決めて、`experiments/007-face-driven-avatar/RUNBOOK.md` の手順 1 のプロンプトと共通にする

## 未調査

- 这个刀子真甜 の動画の作り方 (どの画像から、どのモデルで動画にしたか)。Bilibili の動画説明を読んでいない
- 鲸鱼娘开源资产库 の本体 (シートの作者、作り方)
- Nano Banana 3 / GPT Image 2.6 の公式のプロンプトガイドにある、キャラの一貫性の書き方

## 関連

- [元絵づくりの画像生成モデルと手法](image-generation-models.md) — モデルの比較、三面図のテンプレート
- [向きのキーを 1 枚のシートで生成する](../findings/keyframe-sheet-generation.md)
- [口を描いた部品にする](../findings/mouth-as-drawn-part.md)
- [目を描いた部品にする](../findings/eyes-as-drawn-part.md)
- [三面図は回転動画から切り出す](../findings/character-sheet-from-orbit.md)
- [表情シートを画像生成で作る](../findings/expression-sheet-generation.md)
- [部品の分け方](../ideas/part-split-for-distribution.md)
- [AI で部品を分ける案](../ideas/ai-part-separation.md)
