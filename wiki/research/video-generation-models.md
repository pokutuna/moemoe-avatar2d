---
type: Research
title: OpenRouter で使える動画生成モデル (2026-12 時点)
description: OpenRouter の Video API で呼べる動画モデル 33 件 (2026-12-10 取得) を、角度ごとのキーフレーム作りに要る条件 (先頭・末尾の固定、1:1、seed、単価、長さ) で比べる。Arena の image-to-video 順位では H3 は 3 位で、重みが公開されたモデルの中では今も最上位。比べる候補は Seedance 2.5、Wan 3.0 / HappyWan、Gemini Omni 1.2 Flash
tags: [video-generation, openrouter, minimax-h3]
timestamp: 2026-12-10T21:30:00+09:00
sources:
  - https://openrouter.ai/api/v1/videos/models
  - https://openrouter.ai/alibaba/happywan/llms.txt
  - https://openrouter.ai/blog/insights/seedance-2-5-review/
  - https://arena.ai/leaderboard/video/image-to-video
  - https://technode.com/2026/12/08/alibaba-unveils-happywan-ai-video-model-with-up-to-45-seconds-of-video-generation-in-a-single-run/
  - https://www.androidauthority.com/google-gemini-omni-1-2-flash-announced-3732209/
---

# OpenRouter で使える動画生成モデル (2026-12 時点)

これまでの回転動画は MiniMax H3 で作ってきた。この調査では、OpenRouter で呼べる他のモデルを、同じ用途 (1 枚の絵から角度ごとの絵を出す) に使えるかで比べる。
調査日は 2026-12-10。H3 そのものの仕様は [MiniMax H3](minimax-h3.md)、呼び出しの経路は [生成経路: OpenRouter](../references/video-generation-route.md) にある。

## 前提: これまでの回転動画の作り方

- `imgs/yokko-orbit.mp4` (実験 001-005 の素材) は、H3 の FL2VA に [360° Orbit LoRA](minimax-h3-360-orbit-lora.md) を足して作った ([記録](../notes/20261013-orbit-experiments.md))。実行したのは HF Space で、OpenRouter ではない
- OpenRouter の Video API には LoRA を渡す項目が無い (取得した API の一覧を見た限り)。OpenRouter に乗っているモデルで回転動画を作るなら、LoRA を使わず、プロンプトと端点の固定だけで回す必要がある
- LoRA を足せるのは重みが公開されたモデルだけ。今回の一覧の中で重みが公開されているのは H3 (H3-Base) だけ ([Arena](https://arena.ai/leaderboard/video/image-to-video) の表記 "Best open model: MiniMax H3" による)

## 結論 (解釈)

- H3 は今も上位にいる。[Arena の image-to-video](https://arena.ai/leaderboard/video/image-to-video) (2026-12-01 更新) で 3 位 (1,495)。1 位の Gemini Omni 1.2 Flash (1,510) との差は 15 点。重みが公開されたモデルでは最上位で、LoRA で回転を覚えさせられるのも H3 だけ
- 回転動画づくり (LoRA を使う形) は、引き続き H3 が本線になる
- LoRA を使わず、プロンプトと端点の固定で角度を出すなら、OpenRouter で次の 3 系統を比べる価値がある (どれも未検証)
  - **Seedance 2.5** (`bytedance/seedance-2.5`): Arena では H3 と同点の 4 位。先頭・末尾の固定、1:1、seed 指定ができる。30 秒まで出せる
  - **Wan 3.0 / HappyWan** (`alibaba/wan-3.0`, `alibaba/happywan`): 480p なら $0.05/秒 で H3 Max の 480p と同じ単価。先頭・末尾の固定、1:1、seed 指定ができる。Wan 3.0 は Arena 6 位
  - **Gemini Omni 1.2 Flash** (`google/gemini-omni-1.2-flash`): Arena 1 位。720p で約 $0.07/秒 と安い。ただし比率は 16:9 / 9:16 だけで、正方形の絵は余白を足して 16:9 にする必要がある (推測)
- 同じ入力から作り直せる (seed) かどうかの差は大きい。H3 は seed を指定できないので、気に入ったクリップは必ず保存する運用になっている。上の 3 系統はどれも seed を受け付ける (OpenRouter のドキュメントは、どの提供元でも結果が同じになるとは限らないとしている)
- Arena 2 位の Kling 4.0 は OpenRouter に無い

## Arena の順位

[Arena の Image-to-Video](https://arena.ai/leaderboard/video/image-to-video) (2026-12-01 更新、51 モデル)。カッコ内は Arena が示す 1 本あたりの費用。

| 順位 | モデル | スコア | OpenRouter の id |
| --- | --- | --- | --- |
| 1 | Gemini Omni 1.2 Flash | 1,510 ($0.70) | `google/gemini-omni-1.2-flash` |
| 2 | kling-4.0 | 1,498 ($1.54) | なし |
| 3 | MiniMax H3 | 1,495 ($1.30) | `minimax/hailuo-3` |
| 4 | Dreamina Seedance 2.5 (720p) | 1,495 ($2.31) | `bytedance/seedance-2.5` |
| 5 | Gemini Omni 1.1 Flash | 1,488 ($1.00) | `google/gemini-omni-1.1-flash` |
| 6 | Wan 3.0 | 1,483 ($2.00) | `alibaba/wan-3.0` |
| 7 | Dreamina Seedance 2.0 (720p) | 1,479 ($1.51) | `bytedance/seedance-2.0` |
| 8 | SkyReels V4 | 1,477 ($1.20) | なし |
| 10 | HiDream-O1-Video-1.0 | 1,457 ($0.97) | なし |
| 11 | Grok Imagine Video 1.5 (720p) | 1,453 ($1.12) | `x-ai/grok-imagine-video-1.5` |
| 12 | FLUX 3 Video | 1,451 ($0.85) | `black-forest-labs/flux-3-video` |
| 13 | HappyHorse 1.0 | 1,443 ($1.40) | `alibaba/happyhorse-1.0` |

- Arena の投票は一般の利用者によるもので、実写・映画的な映像が多いと考えられる。アニメ絵を首だけ回す用途での良し悪しとは一致しない可能性がある (推測)
- HappyWan (2026-12-07) と FLUX 3.1 Video (2026-12-09) は新しく、この表にはまだ載っていない

## OpenRouter のモデル一覧

[Video Models API](https://openrouter.ai/api/v1/videos/models) を 2026-12-10 に取得した値。全 33 件から、目的に合わないもの (HeyGen の口パク専用、アップスケール、編集専用) を除いた。
「端点」は `frame_images` で固定できるフレーム、「F+L」は先頭と末尾の両方。登録日は `created` を変換したもので、モデル自体の公開日とは限らない。

### 先頭と末尾を両方固定できるモデル

首振りの端点を固定する FL2VA の使い方ができる。

| id | 登録日 | 解像度 | 長さ | 1:1 | seed | 単価 (出力 1 秒) |
| --- | --- | --- | --- | --- | --- | --- |
| `minimax/hailuo-3` | 2026-07-29 | 2K | 5-15 秒 | 可 | 不可 | $0.13 |
| `minimax/hailuo-3-max` | 2026-09-02 | 480p, 768p | 5-15 秒 | 可 | 不可 | 480p $0.05 / 768p $0.08 |
| `alibaba/happywan` | 2026-12-07 | 480p-1080p | 2-45 秒 | 可 | 可 | 480p $0.05 / 720p $0.10 / 1080p $0.20 |
| `alibaba/happywan-prime` | 2026-12-07 | 480p-1080p | 2-45 秒 | 可 | 可 | 480p $0.068 / 720p $0.14 / 1080p $0.28 |
| `alibaba/wan-3.0` | 2026-08-24 | 480p-1080p | 2-30 秒 | 可 | 可 | 480p $0.05 / 720p $0.10 / 1080p $0.20 |
| `alibaba/wan-3.0-prime` | 2026-08-27 | 480p-1080p | 2-30 秒 | 可 | 可 | 480p $0.068 / 720p $0.14 / 1080p $0.28 |
| `bytedance/seedance-2.5` | 2026-08-07 | 480p-1080p | 最大 30 秒 | 可 | 可 | トークン課金。480p 約 $0.10 / 720p 約 $0.23 ([review](https://openrouter.ai/blog/insights/seedance-2-5-review/)、2026-09 時点) |
| `bytedance/seedance-2.5-flash` | 2026-11-17 | 480p, 720p | 最大 30 秒 | 可 | 可 | トークン課金 (単価は 2.5 の約 2/3) |
| `bytedance/seedance-2.0` | 2026-04-15 | 480p-4K | 4-15 秒 | 可 | 可 | トークン課金 |
| `bytedance/seedance-2.0-fast` / `-mini` | 2026-04 / 08 | 480p, 720p | 4-15 秒 | 可 | 可 | トークン課金 |
| `google/gemini-omni-1.2-flash` | 2026-11-05 | 360p-4K | 3-15 秒 | **不可** (16:9, 9:16) | 可 | 360p $0.023 / 720p $0.070 / 1080p $0.104 (音声込み) |
| `google/gemini-omni-1.1-flash` | 2026-11-04 | 360p-4K | 3-10 秒 | **不可** | 可 | 1.2 と同じ |
| `google/veo-3.1` | 2026-03-23 | 720p-4K | 4-8 秒 | **不可** | 可 | 音声なし $0.20 |
| `google/veo-3.1-fast` | 2026-04-24 | 720p-4K | 4-8 秒 | **不可** | 可 | 音声なし 720p $0.08 |
| `google/veo-3.1-lite` | 2026-04-23 | 720p, 1080p | 4-8 秒 | **不可** | 可 | 音声なし 720p $0.03 |
| `black-forest-labs/flux-3-video` | 2026-08-04 | 720p-4K | 5-20 秒 | 可 | 不可 | 720p $0.17 |
| `x-ai/grok-imagine-video-1.5` | 2026-07-20 | 480p-1080p | 1-15 秒 | 可 | 不可 | 480p $0.08 / 720p $0.14 |

- Seedance の「トークン課金」は、解像度と秒数から計算したトークン数に単価 (`video_tokens`) を掛ける方式。2.5 Flash の単価 ($0.000007) は 2.5 ($0.0000107) の約 2/3
- Seedance 2.5 は、`frame_images` と参照 (`input_references`) を両方送ると `frame_images` が優先され、参照は効かない ([review](https://openrouter.ai/blog/insights/seedance-2-5-review/))。H3 と同じ扱い
- HappyWan の OpenRouter での `input_references` は画像だけと書かれている ([llms.txt](https://openrouter.ai/alibaba/happywan/llms.txt))。API の入力モダリティには video と audio もある

### 先頭だけ固定できるモデル

端点を 2 つ決められないので、首振りの角度を揃える用途には向かない。参考に挙げる。

| id | 登録日 | 要点 |
| --- | --- | --- |
| `black-forest-labs/flux-3-1-video` | 2026-12-09 | 画像・動画・音声の参照を合わせて 8 個まで。キャラの細部を保つことを売りにしている。720p $0.10-0.12/秒 |
| `alibaba/happyhorse-1.0` / `1.1` | 2026-06-24 | 720p 約 $0.10/秒 |
| `x-ai/grok-imagine-video-1.5-lite` | 2026-10-06 | 480p $0.02/秒 と安い |
| `heygen/heygen-video-1` | 2026-09-30 | 480p $0.02/秒 |
| `runway/gen-4.5` | 2026-07-29 | 16:9 / 9:16 のみ |

### 編集・その他

- `black-forest-labs/flux-video-edit`: 動画と指示文から編集した動画を返す。$0.03/秒。`tools/gen_video.py` の既定モデル
- `runway/aleph-2`: 動画の編集。passthrough に `keyframes` がある
- `heygen/heygen-avatar-6` / `-turbo`, `heygen/avatar-iv`: 写真 1 枚と音声から口パクの話す動画を作る。角度づくりとは別系統だが、まばたき・口の動きのクリップを取る用途の候補にはなる (推測)

## 新しいモデルの補足

### HappyWan (Alibaba, 2026-12-07)

出典: [TechNode](https://technode.com/2026/12/08/alibaba-unveils-happywan-ai-video-model-with-up-to-45-seconds-of-video-generation-in-a-single-run/) (2026-12-08)

- Wan と HappyHorse を基にした後継。1 回で 45 秒まで生成でき、1 本の中でショットを組める
- 参照は 1 回に 70 個まで (画像 50、動画 10、音声 10)
- 時刻を指定して、一部だけを作り直す編集ができる
- Alibaba 自身が、ショット間の空間の一貫性とキャラの位置には改善の余地があるとしている
- 記事には、重みが公開されるかどうかは書かれていない

### Gemini Omni 1.2 Flash (Google, 2026-11-05)

出典: [Android Authority](https://www.androidauthority.com/google-gemini-omni-1-2-flash-announced-3732209/) (2026-11-05)

- 1 回の生成が 10 秒から 15 秒に伸びた (3-15 秒を 1 秒刻みで選べる)
- 参照への忠実さと見た目の一貫性が上がったとされる。先頭と末尾のキーフレームの間を補う使い方と、クリップの延長に対応する
- 変えたくない部分を保ったまま、会話の形で何度も編集できる
- カメラの指示 (FPV、ズームアウトなど) が増えた

### Seedance 2.5 (ByteDance)

出典: [OpenRouter の review](https://openrouter.ai/blog/insights/seedance-2-5-review/) (2026-09-09、2026-09-24 更新)

- 長い 1 カット (4-30 秒) と、参照動画を使った既存映像の編集・延長が得意
- OpenRouter では 480p と 720p だけ (review の時点。いまの一覧では 2.5 に 1080p もある)
- seed は受け付けるが、結果が同じになる保証は無い
- アニメ絵についての記述は無い

## 確かめること

- 同じ元絵と同じ端点の組で、H3 (Max 480p) と Seedance 2.5 / Wan 3.0 / HappyWan の 480p を比べる。見るのは、端点の守られ方、首だけ回るか (体ごと回らないか)、線画のちらつき、アニメ絵の崩れ方
- LoRA を使わずに、プロンプトと端点の固定だけで 360° 回転 (同じ絵を先頭と末尾に置く) が出るか
- seed を固定して作り直したとき、どこまで同じ結果になるか
- Gemini Omni で、正方形の絵に余白を付けて 16:9 にしたときの扱い

## 関連

- [MiniMax H3](minimax-h3.md)
- [360° Orbit LoRA](minimax-h3-360-orbit-lora.md)
- [生成経路: OpenRouter](../references/video-generation-route.md)
- [元絵づくりの画像生成モデル](image-generation-models.md)
- [回転動画の実験記録](../notes/20261013-orbit-experiments.md)
