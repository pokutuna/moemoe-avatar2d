---
type: Research
title: 元絵づくりの画像生成モデルと手法 (2026-10 時点、2026-12 追記)
description: 本線で画像生成を使うのは元絵だけ (格子点は H3 の動画から取る)。元絵を作るための画像生成モデルの比較 (Arena のアニメ部門の順位、OpenRouter で使えるモデル、アニメ特化モデルとライセンス)、2026-12 の追記 (GPT Image 2.6, Nano Banana 3, MiniMax H3 Image など新モデルと、部品づくりに効く透過背景・参照枚数・seed の対応表)、ラフの清書・画風の寄せ方、1-2 枚から三面図を作る方法とプロンプト (別案用)、未調査の項目
tags: [image-generation, openrouter, license, prior-art]
timestamp: 2026-12-13T18:00:00+09:00
sources:
  - https://arena.ai/leaderboard/text-to-image/cartoon
  - https://arena.ai/leaderboard/text-to-image
  - https://openrouter.ai/api/v1/models?output_modalities=image
  - https://openrouter.ai/api/v1/images/models
  - https://arena.ai/leaderboard/image-edit
  - https://blog.google/innovation-and-ai/products/gemini-app/nano-banana-3-gemini-app/
  - https://www.minimax.io/blog/minimax-h3-image
  - https://www.androidheadlines.com/2026/09/openai-launches-chatgpt-images-2-5-sketch-editing-tools.html
  - https://arynews.tv/google-launches-nano-banana-2-1-with-improved-image-editing-and-lower-api-costs
  - https://updates.midjourney.com/niji-v7/
  - https://airmore.ai/ai-review/novelai-v5-review
  - https://huggingface.co/circlestone-labs/Anima
  - https://huggingface.co/OnomaAIResearch/Illustrious-XL-v2.0
  - https://github.com/QwenLM/Qwen-Image
  - https://huggingface.co/Qwen/Qwen-Image-2.1
  - https://huggingface.co/fal/Qwen-Image-Edit-2511-Multiple-Angles-LoRA
  - https://nanobananao.com/ja/blog/nanobanana-character-three-view-prompt-share/
  - https://www.ipentec.com/document/ai-image/stable-diffusion-generate-cleaned-up-illustration-image-from-colored-rough-image-with-ip-adapter
---

# 元絵づくりの画像生成モデルと手法 (2026-10 時点)

アバターの元絵を作るための調査。2026-10-12〜13 に実施。
対象は 3 つ: アニメ絵の生成に強いモデル、ラフの清書と画風の寄せ方、1-2 枚から三面図を作る方法。

## 計画の中での位置づけ

`INITIAL_PLAN.md` の本線では、画像生成を使うのは**最初の正面の絵 (元絵) を作るところだけ**。
格子点の絵もまばたきも MiniMax H3 の動画から取る (端点 9 枚を放射 8 方向のクリップから選び、FL2VA で 16 クリップを作り、姿勢推定で 5×5 の格子点に近いフレームを選ぶ)。

| この調査の項目 | 本線での用途 |
| --- | --- |
| アニメ絵に強いモデル | 元絵の生成 |
| ラフの清書・画風の寄せ方 | 元絵の生成 |
| 三面図・角度の指定 | 本線では不要。設定画やキャラの見た目の確認、または別案 ([格子点の絵を画像生成で作る案](../ideas/keyframes-by-image-generation.md)) を試すときに使う |

## 結論 (解釈)

- 構図とキャラの保持は汎用の編集モデル (GPT Image 2.5, Nano Banana 2.1) が強い。どちらも OpenRouter で呼べる
- 萌え絵の細かい絵柄の制御は、アニメ特化モデル (Illustrious 系 + LoRA, NovelAI) のほうが向く見込み。Arena の投票は一般の利用者によるもので、萌え絵としての好みとは一致しない可能性がある (推測)
- 最初の比較は、同じ入力を GPT Image 2.5 と Nano Banana 2.1 に与えるところから始めるのが手軽
  - 2026-12 追記: 後継の GPT Image 2.6 と Nano Banana 3 が出た。ただし Arena のアニメ部門では GPT Image 2.5 Sunburst が今も 1 位 ([2026-12 の更新](#2026-12-の更新))
- 別案について: 格子点 (±15°, ±30°) の細かい角度を画像生成で直接出せるという報告は見つからなかった。角度指定の LoRA も 45° 刻み。別案を試すなら、粗い角度 (正面 / 45° / 横) を画像生成し、その間を動画生成でつなぐ形が現実的に見える (推測、未検証)

## アニメ絵に強いモデル

### Arena の順位

[Arena の Cartoon, Anime & Fantasy 部門](https://arena.ai/leaderboard/text-to-image/cartoon) (2026-10-07 更新) の上位:

| 順位 | モデル | スコア |
| --- | --- | --- |
| 1 | gpt-image-2.5-sunburst | 1446 (暫定) |
| 2 | gpt-image-2.5-flare | 1421 (暫定) |
| 3 | gpt-image-2 (medium) | 1401 |
| 4 | grok-imagine-image-2.0 (canvas) | 1372 (暫定) |
| 5 | mai-image-2.6 | 1351 |
| 6 | gemini-nano-banana-2.1 | 1326 (暫定) |
| 7 | reve-2.1 | 1311 |
| 10 | qwen-image-3.0-pro | 1277 |
| 13 | seedream-5.0-pro | 1267 |

- 上位 15 はすべて重み非公開。重みが公開されたモデルの最上位は 24 位の Cosmos3-Super-Text2Image (Agentic)
- [総合順位](https://arena.ai/leaderboard/text-to-image) も上位の顔ぶれはほぼ同じ

### OpenRouter で使えるモデル

[OpenRouter の models API](https://openrouter.ai/api/v1/models?output_modalities=image) で画像を出力するモデルを 2026-10-12 に取得した。動画生成と同じ経路 ([生成経路: OpenRouter](../references/video-generation-route.md)) に乗せられる。主なもの:

| id | OpenRouter 登録日 | 説明の要点 |
| --- | --- | --- |
| `openai/gpt-image-2.5-sunburst` | 2026-09-09 | GPT Image 2.5 の精度重視版 |
| `openai/gpt-image-2.5-flare` | 2026-09-09 | GPT Image 2.5 の速度重視版 |
| `google/gemini-nano-banana-2.1` | 2026-10-07 | Nano Banana 2 / Pro の後継 (Flash 系) |
| `black-forest-labs/flux-3-image` | 2026-10-02 | 生成と編集。参照画像は最大 10 枚 |
| `tencent/hy-image-v3.5-preview` | 2026-10-06 | 生成と編集。参照画像は最大 20 枚 |
| `bytedance-seed/seedream-5-0-pro` | 2026-08 | 生成と編集 |
| `qwen/qwen-image-3-pro` | 2026-08-05 | 生成と編集 |
| `google/gemini-3-pro-image` | 2026-06-18 | Nano Banana Pro |

登録日は API の `created` を変換したもの。モデル自体の公開日とは限らない。

### 汎用モデルの補足

- **GPT Image 2.5** ([Android Headlines](https://www.androidheadlines.com/2026/09/openai-launches-chatgpt-images-2-5-sketch-editing-tools.html), 2026-09-09)
  - API では Flare (速度) と Sunburst (精度) の 2 種
  - ChatGPT ではラフを描いて入力できる Sketch 機能、画像の一部を指して直させるコメント機能が付いた。Sketch が API で使えるかは記事に書かれていない
  - 複数回の編集で顔・背景・照明を保つとされる
- **Nano Banana 2.1** ([ARY News](https://arynews.tv/google-launches-nano-banana-2-1-with-improved-image-editing-and-lower-api-costs), 2026-10-07)
  - Gemini 3.6 Flash ベース。複数回の編集での一貫性と、部分編集が改善されたと Google は説明
  - 参照画像は最大 14 枚 (人物 4、物体 10)。ただし Google のモデルカード自体が、人物が参照と一致しないことがあると認めている
  - 画像単価は Nano Banana 2 の約半分 (1K で約 3.4 セント)。入力単価は上がったので、参照画像を多く使うと節約幅は小さい
  - Google 自身の評価では Nano Banana Pro を上回る。第三者の評価は公開時点で無い

### アニメ特化モデル

| モデル | 形態 | 要点 | ライセンス |
| --- | --- | --- | --- |
| NovelAI V5 | サービス | V5 Full / Curated。日本語プロンプト対応、背景透過。参照で絵柄を寄せる機能 (Vibe Transfer, Precise Reference) は V5 への対応が追いついていない | 出力の商用利用は可とされる |
| Niji 7 (Midjourney) | サービス | 2026-01-09 公開。アニメの一貫性と `--sref` (画風の参照) の性能が向上 | (未確認) |
| Illustrious XL v2.0 | ローカル (SDXL 系) | Illustrious 系 (NoobAI など) の派生が多い | モデルカードは CreativeML OpenRAIL-M |
| Anima | ローカル (2B) | Cosmos-Predict2-2B ベース。Danbooru タグと自然文の両方を受ける。Base / Aesthetic / Turbo | モデルは非商用。生成画像は商用利用可と明記 |
| Qwen-Image-2.1 | ローカル (7B) | 生成と編集の統合。参照画像は最大 10 枚 | Qwen Research License |

- NovelAI V5: [airmore のレビュー](https://airmore.ai/ai-review/novelai-v5-review) (2026-08-24)。二次資料
- Niji 7: [Midjourney の告知](https://updates.midjourney.com/niji-v7/)。キャラの参照 (`--cref`) が使えないという記述は二次資料の検索結果で見ただけで、未確認
- Illustrious: [モデルカード](https://huggingface.co/OnomaAIResearch/Illustrious-XL-v2.0)。検索結果の記事には「Fair AI Public License で商用可」とあったが、v2.0 のモデルカードの表記とは異なる。使う版のライセンスを個別に確かめる
- Anima: [モデルカード](https://huggingface.co/circlestone-labs/Anima)。画家名タグは `@` を付けないと効きが弱い
- Qwen: [GitHub](https://github.com/QwenLM/Qwen-Image) で Apache 2.0 と書かれているのは 2511 (2025-12-23) までの系列。[2.1 のモデルカード](https://huggingface.co/Qwen/Qwen-Image-2.1) は Research License で、商用条件はカードに書かれていない

配布物 (Inochi2D の puppet) に生成画像を含めるので、モデルのライセンスと出力の扱いは分けて確かめる必要がある。

## 2026-12 の更新

2026-12-10 に追加で調べた。上の「アニメ絵に強いモデル」の内容は 2026-10 時点のものとして残す。

### Arena の順位 (2026-12)

[Cartoon, Anime & Fantasy 部門](https://arena.ai/leaderboard/text-to-image/cartoon) (2026-12-08 更新、89 モデル):

| 順位 | モデル | スコア |
| --- | --- | --- |
| 1 | GPT-Image-2.5 Sunburst | 1,459 |
| 2 | GPT-Image-2.6 Sunburst (Medium) | 1,452 |
| 3 | GPT-Image-2.5 Flare | 1,425 |
| 4 | GPT-Image-2 (Medium) | 1,405 |
| 5 | MAI-Image-2.7 | 1,401 |
| 6 | GPT-Image-2.6 Flare (Medium) | 1,394 |
| 7 | Gemini Nano Banana 3 | 1,372 |
| 8 | Grok Imagine Image 2.0 | 1,352 |
| 10 | Seedream 5.5 | 1,316 |
| 12 | Gemini Nano Banana 2.1 | 1,311 |

[Image Edit 部門](https://arena.ai/leaderboard/image-edit) (2026-12-08 更新) の上位は 1 位 GPT-Image-2.5 Sunburst (1,518)、2 位 GPT-Image-2.5 Flare (1,485)、3 位 GPT-Image-2.6 Sunburst (1,481)、4 位 Nano Banana 3 (1,480)、5 位 MAI-Image-2.7 (1,474)。

- どちらの部門でも、新しい 2.6 より 2.5 Sunburst のほうが上にいる
- 重みが公開されたモデルの最上位は、どちらの部門も Qwen-Image-2.1 (上位 15 の外)

### OpenRouter に増えたモデル

[Image Models API](https://openrouter.ai/api/v1/images/models) を 2026-12-10 に取得した。2026-10-13 以降に登録されたもの:

| id | 登録日 | 参照画像 | 透過背景 | seed | 要点 |
| --- | --- | --- | --- | --- | --- |
| `google/gemini-nano-banana-3` | 2026-12-08 | 14 | (API に項目なし) | 不可 | Nano Banana 2.1 の後継。編集の精度を重視 |
| `black-forest-labs/flux-3-1-image` | 2026-12-03 | 10 | なし | 不可 | 生成と複数参照の編集。1K-4K の 6 段階 |
| `microsoft/mai-image-2.7` / `-flash` | 2026-11-17 | 5 | 可 | 不可 | 2.7 は精度重視、Flash は速度重視 |
| `bytedance-seed/seedream-5-5` | 2026-11-12 | 10 | 可 | 可 | 生成と編集 |
| `minimax/minimax-h3-image` / `-highspeed` | 2026-11-10 | 16 | なし | 不可 | 重みが公開されている (下記) |
| `openai/gpt-image-2.6-sunburst` / `-flare` | 2026-11-04 | 16 | 可 | 不可 | 2.5 の後継。Sunburst は細部、Flare は速度 |
| `sourceful/riverflow-v2.6-pro` | 2026-10-29 | 10 | 可 | 不可 | 推論で手順を組んでから描く方式 |
| `qwen/qwen-image-2.1-pro` / `-turbo` | 2026-10-16 | 10 | なし | 可 | Qwen Image 2.1 の API 版 |
| `krea/k3-edit` | 2026-10-15 | 8 | なし | 可 | 編集専用 |
| `black-forest-labs/flux-3-image-klein` | 2026-10-15 | 10 | なし | 可 | 重みが公開された版 (OpenRouter の説明による) |

- 「透過背景」は API の `background` に `transparent` があるもの。2026-10 からある GPT Image 2.5 と Seedream 5.0 Flash も対応している
- 「seed」は API の `supported_parameters` に `seed` があるもの

### 部品づくりから見た要点 (解釈)

- 目・口・前髪のような部品を描かせるなら、透過背景で出せるモデル (GPT Image 2.5 / 2.6、MAI-Image 2.7、Seedream 5.5) が手間を減らせる見込み。[AI で部品を分ける案](../ideas/ai-part-separation.md) で比べる候補になる
- 同じ指示で作り直すとき、seed を固定できるのは Seedream、Qwen、Krea、FLUX Klein。GPT Image と Nano Banana はできない
- 元絵と同じキャラを保つには参照画像の枚数が効く。GPT Image 2.6 と MiniMax H3 Image が 16 枚で最多

### Nano Banana 3 (Google, 2026-12-08)

出典: [Google の告知](https://blog.google/innovation-and-ai/products/gemini-app/nano-banana-3-gemini-app/)

- 画像の中の物体を 1 つずつ選んで、ほかを保ったまま直せる (物体単位の編集)
- 透過背景をそのまま出せる (ステッカーやアイコン向けと説明)
- 参照画像や色・フォントを「スタイル」として保存し、`@名前` で呼んで使える
- キャラの一貫性が上がったとされるが、詳細は書かれていない
- 出力には SynthID の透かしと C2PA の来歴情報が付く
- 平らな画像を背景・物体・文字のレイヤーに分ける機能があるという報道を検索結果で見たが、Google の告知には書かれておらず未確認。もし API で使えるなら [レイヤー分解](see-through-layer-decomposition.md) の比較対象になる
- OpenRouter の API には `background` の項目が無い。API で透過が出るかは未確認

### MiniMax H3 Image (2026-11-10)

出典: [MiniMax のブログ](https://www.minimax.io/blog/minimax-h3-image) (2026-11-11)

- H3 を基にした画像モデル。生成・参照つき生成・編集に対応し、参照画像は 16 枚まで
- 4K (4096x4096) を 10 秒弱で出せるとされる
- 重みは [Hugging Face](https://huggingface.co/MiniMaxAI/MiniMax-H3-Image) で公開。ブログにライセンスの条件は書かれていない。動画の H3 と同じく、地域を除外する Community License だという報道を検索結果で見たが、モデルカードは未確認

## ラフの清書、参照画像の画風に寄せる

### 編集モデルでの指示の仕方

編集モデル (GPT Image, Nano Banana など) では、画像に番号を振り、それぞれから何を取るかを書く。
以下は調査した記事の書き方をもとに組んだ例で、このプロジェクトではまだ試していない。

ラフの構図を守り、参照画像の画風で仕上げる:

```
Image 1 is my rough sketch. Image 2 is the style reference.
Redraw image 1 as a finished anime illustration in the line art,
coloring and shading style of image 2.
Keep the pose, proportions, camera angle, silhouette and the position
of every element exactly as in image 1. Do not add or remove elements.
```

ラフの味を残し、参照画像のキャラに寄せる (役割を入れ替える):

```
Keep the line quality, brush texture and color mood of image 1.
Change the character's design (face, hair, outfit) to match image 2.
```

- ずれたら、固定したい要素を名指しで足す (例: `keep the background unchanged`)
- 線画 → 色 → 細部と段階を分けると安定する、という記事が検索結果に複数あった (未確認)

### ローカル SDXL での組み合わせ

[ipentec の記事](https://www.ipentec.com/document/ai-image/stable-diffusion-generate-cleaned-up-illustration-image-from-colored-rough-image-with-ip-adapter) (2024-06-05, SD WebUI):

- 色を塗ったラフを入力にし、ControlNet で形を、IP-Adapter で画風と色を寄せる
  - ControlNet: `CN-anytest_v3-50000_fp16` / `CN-anytest_v4-marged` / `dart_v2_sft_img_BlurCN_fp16`
  - IP-Adapter: `ip-adapter_clip_sdxl_plus_vith` + `ip-adapter_sdxl_vit-h`
- 結果
  - IP-Adapter の Weight を下げると細部と立体感が増すが、色がぶれる
  - anytest v4 は補正が強く、ラフの形からずれやすい。v3 は形が入力に沿う
- 記事が古く、Illustrious 系で同じ組み合わせが動くかは未確認

## 1-2 枚から三面図・設定画を作る

本線では使わない。設定画やキャラの見た目の確認、別案を試すときのための記録 ([位置づけ](#計画の中での位置づけ))。

2026-12 追記: 設定画 (三面図・表情差分) の作り方と先行例は [設定画を画像生成で作るノウハウ](character-sheet-generation.md) にまとめた。

### 編集モデルに 1 枚のシートで描かせる

[nanobananao のテンプレート](https://nanobananao.com/ja/blog/nanobanana-character-three-view-prompt-share/) (Nano Banana 向け):

- 16:9、純白背景、左から 4 コマ: 顔のアップ / 正面全身 / 横全身 / 背面全身
- 左の顔のアップが、横顔や背面の食い違いを減らす手がかりになる
- 列の幅が崩れたら「4 列は同じ幅」、全身の高さが崩れたら「立ち高さを揃える」を足す
- 参照画像は照明が均一な全身か七分丈が読み取りやすい

このテンプレートを英文に組んだ例 (未検証):

```
Character design sheet of the character in the reference image.
16:9, pure white background, 4 panels left to right:
[face close-up] [front full body] [side full body] [back full body].
Orthographic, A-pose, same scale and same standing height in all
full-body panels. Same outfit, hairstyle and accessories as the reference.
```

### 角度を指定できる LoRA

[Qwen-Image-Edit-2511-Multiple-Angles-LoRA](https://huggingface.co/fal/Qwen-Image-Edit-2511-Multiple-Angles-LoRA) (Apache 2.0):

- 書式: `<sks> [azimuth] [elevation] [distance]`。例: `<sks> front view eye-level shot medium shot`。`<sks>` は必須
- 水平: 0, 45, 90, ..., 315° の 8 方向 (`front-right quarter view` など)
- 上下: -30, 0, 30, 60°
- 距離: ×0.6 / ×1.0 / ×1.8
- 強さは 0.8-1.0、まず 0.9
- 45° 刻みなので、格子点の ±15° は指定できない

## 確かめること

本線 (元絵):

- 萌え絵の絵柄が汎用モデルで保たれるか。崩れるならアニメ特化モデルとの使い分けを決める
- 採用するモデルのライセンスと出力の扱い (配布物に含めてよいか)

別案 (格子点を画像生成で作る):

- GPT Image 2.5 と Nano Banana 2.1 で、正面の絵から 45° / 横を出したときの顔・髪・服の揃い方
- 15° 刻みの角度を言葉で指示して出るか

## 未調査

優先度の高い順。

1. 元絵に要る条件: 背景 (白か透過)、ポーズ、表情 (目を開け口を閉じる)、照明、構図。H3 の FL2VA の入力や、後のレイヤー分解・モーフィングに向く絵の条件。資料からではなく要件として決めるので、`references/` に置くのがよい見込み
2. 公式のプロンプトガイド (OpenAI, Google) と、モデルごとの書き方 (Illustrious 系の Danbooru タグとネガティブプロンプト、Niji の `--sref` / `--sw`、NovelAI の Vibe Transfer の強さ、img2img の denoising strength の目安)
3. 「ラフの味を残して参照画像に寄せる」向きの資料。いまは例文だけで裏付けが無い
4. 1-2 枚からキャラ専用の LoRA を作って一貫性を保つ方法
5. 三面図の手法の比較 (シートで一度に描かせる / 正面を毎回入力に 1 方向ずつ描かせる)、多視点生成の研究 (CharacterGen など)。別案を試すときだけ要る

## 関連

- [格子点の絵を画像生成で作る案](../ideas/keyframes-by-image-generation.md)
- [生成経路: OpenRouter](../references/video-generation-route.md)
- [OpenRouter で使える動画生成モデル](video-generation-models.md)
- [See-through (レイヤー分解)](see-through-layer-decomposition.md)
- [mesh-avatar-studio](mesh-avatar-studio.md) — 目・口を画像生成で描き分ける先行例
