---
type: Research
title: MiniMax H3 (動画生成モデル)
description: MiniMax H3 の構成、FL2VA / Ref2VA の入力と制約、プロンプトの書式、MiniMax 公式 API と OpenRouter の呼び出し方・料金、ライセンス条文をまとめる
tags: [video-generation, minimax-h3, openrouter, license]
timestamp: 2026-10-12T15:45:00+09:00
resource: https://github.com/MiniMax-AI/MiniMax-H3
sources:
  - https://huggingface.co/MiniMaxAI/MiniMax-H3
  - https://huggingface.co/MiniMaxAI/MiniMax-H3/blob/main/LICENSE
  - https://github.com/MiniMax-AI/MiniMax-H3
  - https://github.com/MiniMax-AI/MiniMax-H3/blob/main/skills/h3-prompt-writing/SKILL.md
  - https://github.com/MiniMax-AI/MiniMax-H3/blob/main/skills/h3-prompt-writing/references/base-en.txt
  - https://docs.comfy.org/tutorials/video/minimax/minimax-h3
  - https://openrouter.ai/minimax/hailuo-3
  - https://openrouter.ai/minimax/hailuo-3/llms.txt
  - https://openrouter.ai/api/v1/videos/models
  - https://openrouter.ai/docs/guides/overview/multimodal/video-generation
  - https://openrouter.ai/openapi.json
  - https://openrouter.ai/docs/api/api-reference/video-generation/submit-a-video-generation-request
  - https://openrouter.ai/api/v1/models/minimax/hailuo-3/endpoints
  - https://platform.minimax.io/docs/api-reference/video-generation-v2-create
  - https://platform.minimax.io/docs/guides/video-generation
  - https://platform.minimax.io/docs/guides/pricing-paygo
---

# MiniMax H3 (動画生成モデル)

MiniMax のオープンウェイトの動画生成モデル。テキスト・画像・動画・音声を入力に取り、ステレオ音声付きの動画を出す。
このプロジェクトでは角度ごとのキーフレームを作るのに使う。呼び出しは OpenRouter 経由の想定
([生成経路](../references/video-generation-route.md))。

調査日: 2026-10-12

## 概要

出典: [Hugging Face のモデルカード](https://huggingface.co/MiniMaxAI/MiniMax-H3)、[GitHub の README](https://github.com/MiniMax-AI/MiniMax-H3)

| 項目 | 値 |
| --- | --- |
| 長さ | 4〜15 秒 |
| フレームレート | 24 fps |
| 解像度 | 短辺 768px (オープンウェイトの H3-Base)。2K は H3-Regenerate-2K (未公開、ホスト型のみ) |
| アスペクト比 | 21:9, 16:9, 4:3, 1:1, 3:4, 9:16 |
| 音声 | 32kHz ステレオを同時生成 |
| パラメータ | 33B の dense Transformer (うち約 13B は AdaLN 系の分岐で、推論時は事前計算できる)。BF16 |
| テキストエンコーダ | Qwen3-VL-32B の 50 層目の隠れ状態 |
| VAE | 空間 16 倍・時間 4 倍の圧縮、24ch。時間方向に因果的 |

パイプラインは 3 段で、オープンなのは中段だけ。

- H3-Context-IR: 複雑なマルチモーダル指示を構造化した文脈に変換する前処理。ホスト型のみ
- H3-Base: 768p の生成器。オープンウェイト
- H3-Regenerate-2K: 768p の結果を文脈付きで 2K に作り直す。ホスト型のみ

## モード (チェックポイント)

チェックポイントは 2 つに分かれる。

| チェックポイント | モード | 入力 |
| --- | --- | --- |
| H3-Base-FL2VA | T2VA (テキストのみ)、I2VA (先頭フレーム)、FL2VA (先頭 + 末尾)、L2VA (末尾のみ) | 画像 0〜2 枚 + テキスト |
| H3-Base-Ref2VA | Ref2VA (参照) | 画像 9 枚まで、動画 3 本まで (各 2〜15 秒、合計 15 秒以内)、音声 3 本まで (同条件)、合計 12 ファイルまで |

- 先頭・末尾フレームの固定と参照入力は別のチェックポイントなので、1 回の生成では併用できない
- ComfyUI のテンプレートには ControlNet 版 (Canny, Depth, HED, MLSD, Pose, inpainting) もある ([ComfyUI ガイド](https://docs.comfy.org/tutorials/video/minimax/minimax-h3))

## プロンプトの書式

公式の skill [h3-prompt-writing](https://github.com/MiniMax-AI/MiniMax-H3/blob/main/skills/h3-prompt-writing/SKILL.md) に書式がある。
`npx skills add https://github.com/MiniMax-AI/MiniMax-H3 --skill h3-prompt-writing` で入れられる。

- 本文は英語で、3 つのフィールドをこの順に書く ([base-en.txt](https://github.com/MiniMax-AI/MiniMax-H3/blob/main/skills/h3-prompt-writing/references/base-en.txt))
  - `integrated_multimodal_description`: 時間軸に沿った映像・動作・カメラ・台詞・現場音。`[Shot 1] 2D-animated, ...` のように先頭でスタイルと構図を述べる
  - `overall_soundscape`: 環境音などのまとめ
  - `non_diegetic_music`: BGM
- FL2VA は 1 行目に整列の指示を置き、空行を挟んで本文を続ける

  ```text
  How the reference pictures align with the target video — Picture 1 (from Shot 1) aligns with the 0.00-second mark of the target video; Picture 2 (from Shot N) aligns with the S.SS-second mark of the target video.
  ```

  `S.SS` は動画の長さを小数 2 桁で書く
- FL2VA は単一ショットが向く。推奨の流れは「先頭の状態 → 観察できる中間の変化 → 差が縮まる → 末尾の状態」
- カメラは `Static Shot` などの語彙で指定できる。振幅 (`with small amplitude`) と速度 (`at slow speed`) も付けられる
- 抽象語 (cinematic, beautiful) より具体的な描写を優先する。説明の長さを指定秒数に合わせる
- Ref2VA は別の 6 節構成 (`subject_definitions`, `summary`, `retention_analysis`, ...) で、参照は `<Picture 1>` `<Video 1>` のラベルで指す

## ローカル実行 (参考)

本線は OpenRouter だが、比較のため記録する。

- 公式の例は SGLang で `--num-gpus 4 --ulysses-degree 4`。VRAM の必要量は公式に記載がない
- ComfyUI 版 ([ガイド](https://docs.comfy.org/tutorials/video/minimax/minimax-h3)): pruned int8 / bf16 / fp8 のチェックポイント、Turbo LoRA (8 または 4 ステップ)。既定 20 ステップ、サンプラは `res_multistep` + `simple`。16:9 は 1344x768
- ComfyUI ガイドには、ローカルでの商用利用には MiniMax の商用ライセンスが要るとある (下記ライセンス条文の §IV との関係は未確認)

## MiniMax 公式 API (OpenRouter の上流)

OpenRouter の `minimax/hailuo-3` は、提供元が MiniMax 本体の 1 つだけ (後述)。OpenRouter が何を中継できるかの上限は、この API で決まる。

出典: [Create Video Generation Task](https://platform.minimax.io/docs/api-reference/video-generation-v2-create)、[Video Generation ガイド](https://platform.minimax.io/docs/guides/video-generation)、[Pay as You Go 料金](https://platform.minimax.io/docs/guides/pricing-paygo) (2026-10-12 取得)

### エンドポイント

- 作成: `POST https://api.minimax.io/v2/video_generation` → `task_id`
- 照会: `GET https://api.minimax.io/v2/query/video_generation/{task_id}` → 成功時 `task.content.url` に動画 URL。照会は直近 7 日分
- 別に H3-Context-IR (プロンプトの構造化だけを返す) と Regeneration (768P → 2K の作り直し) のエンドポイントがある

### リクエスト

入力はすべて `content` 配列に入れ、各要素を `type` と `role` で区別する。

| type | role | 用途 |
| --- | --- | --- |
| `text` | — | プロンプト。**必須** (空だと 400)。最大 7000 文字 |
| `image_url` | `first_frame` / `last_frame` | 先頭・末尾の固定 (画像 1 枚で role 省略時は `first_frame`) |
| `image_url` | `reference_image` | 参照画像 (9 枚まで) |
| `video_url` | `reference_video` | 参照動画 (3 本まで、各 2〜15 秒、合計 15 秒以内) |
| `audio_url` | `reference_audio` | 参照音声 (3 本まで、同条件) |

- **フレーム固定と参照は排他**。`reference_*` が 1 つでもあれば `first_frame` / `last_frame` は入れられない (逆も同じ)
- `model`: `MiniMax-H3` (768P / 2K、4〜15 秒) か `MiniMax-H3-Max` (480P / 768P、5〜15 秒)。Max も参照動画を受け付ける
- `resolution`, `duration` は必須
- `ratio`: 既定 `adaptive`。**先頭・末尾フレームを渡すと比率は入力画像で決まり、他の値は無視される**。T2V だけは明示が必須
- `extra.prompt_expansion_mode` (`disabled` / `balanced` / `quality`): H3 Max だけのプロンプト自動拡張の設定
- seed のパラメータは無い
- URL は公開 URL、`mm_file://{file_id}`、data URI のいずれか。リクエスト本体は 64MB まで

入力メディアの制限:

| 種類 | 形式 | 1 ファイル | その他 |
| --- | --- | --- | --- |
| 画像 | JPG, PNG, WEBP, HEIC, HEIF | 30MB | 辺 256〜5760px、縦横比 0.4〜2.5 |
| 動画 | MP4, MOV (H.264 / H.265、音声 AAC / MP3) | 50MB | 辺 256〜5760px、縦横比 0.4〜2.5、23.976〜60fps |
| 音声 | WAV, MP3 | 15MB | |

### 料金 (MiniMax 直)

| 項目 | MiniMax-H3 | MiniMax-H3-Max |
| --- | --- | --- |
| 出力 | 768P $0.08/秒、2K $0.13/秒 | 480P $0.05/秒、768P $0.08/秒 |
| 参照画像 | 5 枚まで無料、以降 $0.04/枚 | 2 枚まで無料、以降 $0.074/枚 |
| 参照動画 | 入力の秒数 × (2K $0.13 / 768P $0.08) | 入力の秒数 × (480P $0.0553 / 768P $0.143) |
| 参照音声 | 無料 | 無料 |

Regeneration (768P → 2K) は出力 $0.05/秒。

## OpenRouter 経由の呼び出し

出典: [モデルページ](https://openrouter.ai/minimax/hailuo-3)、[llms.txt](https://openrouter.ai/minimax/hailuo-3/llms.txt)、[API リファレンス: Submit a video generation request](https://openrouter.ai/docs/api/api-reference/video-generation/submit-a-video-generation-request)、[OpenAPI 仕様](https://openrouter.ai/openapi.json)、[Video Models API](https://openrouter.ai/api/v1/videos/models)、[Endpoints API](https://openrouter.ai/api/v1/models/minimax/hailuo-3/endpoints)、[動画生成ガイド](https://openrouter.ai/docs/guides/overview/multimodal/video-generation) (いずれも 2026-10-12 取得)

### モデル

[Video Models API](https://openrouter.ai/api/v1/videos/models) と [Endpoints API](https://openrouter.ai/api/v1/models/minimax/hailuo-3/endpoints) の値。

| id | 提供元 | 入力モダリティ | 解像度 | 長さ | フレーム指定 | 音声出力 | 料金 SKU |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `minimax/hailuo-3` | Minimax のみ | text, image, **video, audio** | `2K` のみ | 5〜15 秒 | `first_frame`, `last_frame` | あり | $0.13/秒、`reference_images` $0.04 |
| `minimax/hailuo-3-max` | Minimax のみ | text, image | `768p`, `480p` | 5〜15 秒 | `first_frame`, `last_frame` | なし | 768p $0.08/秒、480p $0.05/秒 |

- `hailuo-3` は入力モダリティに video と audio を持つ。参照動画・参照音声を受け付けることを示している
- `hailuo-3-max` は text と image だけ。MiniMax 直なら Max も参照動画を受けるが、OpenRouter では出していない
- MiniMax 直と比べて欠けているもの: `hailuo-3` の 768P ($0.08/秒)、4 秒、Regeneration、Context-IR、Max の `prompt_expansion_mode`
- 両方とも passthrough パラメータ `aigc_watermark` を受け付ける (既定値は未確認)
- 料金 SKU に参照動画の項目は無い。参照動画の課金のされ方は未確認

### 流れ

非同期で、投入 → ポーリング → ダウンロードの 3 段。

1. `POST https://openrouter.ai/api/v1/videos` (ヘッダ `Authorization: Bearer $OPENROUTER_API_KEY`)。`202` で `id` (`gen-vid-...`), `polling_url`, `status: "pending"` が返る
2. `GET https://openrouter.ai/api/v1/videos/{id}` を `completed` / `failed` / `cancelled` / `expired` になるまで叩く。代わりに `callback_url` (https) で webhook を受けてもよい
3. `GET https://openrouter.ai/api/v1/videos/{id}/content?index=0` で動画を取る。`unsigned_urls` は署名なしなので取得にも API キーが要る。OpenRouter 側の保存期限は応答の `expires_at` (Unix 秒)

完了時の `usage.cost` が USD の請求額。失敗した生成は課金されない。

### リクエストのフィールド

[API リファレンス](https://openrouter.ai/docs/api/api-reference/video-generation/submit-a-video-generation-request) の `VideoGenerationRequest` から、H3 に関係するもの。

| フィールド | 内容 |
| --- | --- |
| `model` | 必須。`minimax/hailuo-3` |
| `prompt` | 画像入力だけで生成できるモデルでは省略可。MiniMax 直は text 必須なので、H3 では常に入れる前提にする |
| `duration` | 整数秒 |
| `resolution` / `aspect_ratio` / `size` | `size` (`WIDTHxHEIGHT`) は `resolution` + `aspect_ratio` の代わり |
| `frame_images` | `{ "type": "image_url", "image_url": { "url": ... }, "frame_type": "first_frame" \| "last_frame" }` の配列 |
| `input_references` | `image_url` / `audio_url` / `video_url` の配列 (下記) |
| `generate_audio` | 既定はモデルの `generate_audio` フラグ (`hailuo-3` は true) |
| `seed` | スキーマにはあるが、`hailuo-3` の capability は `seed: false`。上流の MiniMax API にも seed は無い |
| `previous_job_id` | 完了したジョブの続き・編集。「継続に対応するモデルだけ」。H3 が対応するかは未確認 |
| `callback_url` | webhook の送り先 (https) |
| `provider.options.minimax` | 提供元ごとの追加パラメータ。許可されるのは `allowed_passthrough_parameters` (H3 は `aigc_watermark`) |

`input_references` の要素 (`InputReference`) は `type` で区別する 3 種:

```json
{ "type": "image_url", "image_url": { "url": "https://.../ref.png" } }
{ "type": "video_url", "video_url": { "url": "https://.../clip.mp4" } }
{ "type": "audio_url", "audio_url": { "url": "https://.../voice.mp3" } }
```

- リファレンスの説明: 画像の参照は全提供元が対応。音声・動画の参照は対応する提供元だけが反映し、それ以外は画像だけ使って残りを無視する
- `frame_images` と `input_references` を両方送ると `frame_images` が優先され、image-to-video になる。上流の「フレーム固定と参照は排他」に対応する

### 例: 端点固定 (FL2VA)

```json
{
  "model": "minimax/hailuo-3",
  "prompt": "How the reference pictures align with ... \n\nintegrated_multimodal_description: [Shot 1] ...",
  "duration": 5,
  "frame_images": [
    { "type": "image_url", "image_url": { "url": "data:image/png;base64,..." }, "frame_type": "first_frame" },
    { "type": "image_url", "image_url": { "url": "data:image/png;base64,..." }, "frame_type": "last_frame" }
  ],
  "generate_audio": false
}
```

- 上流の仕様では、フレーム指定時の比率は入力画像で決まる。`aspect_ratio` は送っても効かないと考えられる (推測)

### 例: 参照動画で動きを転写 (Ref2VA)

```json
{
  "model": "minimax/hailuo-3",
  "prompt": "The character in reference image 1 turns their head following the motion in reference video 1 ...",
  "duration": 5,
  "aspect_ratio": "1:1",
  "input_references": [
    { "type": "image_url", "image_url": { "url": "https://.../character.png" } },
    { "type": "video_url", "video_url": { "url": "https://.../head-turn.mp4" } }
  ]
}
```

- 上流の制限 (動画 MP4 / MOV、50MB、2〜15 秒、辺 256px 以上) がそのまま効くと考えられる (推測)
- 動画を data URI で送れるかは OpenRouter 側に記載がない。公開 URL で渡すのが無難

### 未検証の点

この節はドキュメントと capability からの整理で、まだ実際にリクエストを送っていない。

- `video_url` の参照が実際に上流へ渡り、動きが反映されるか。入力モダリティに video があるので渡る見込みは高い
- 参照動画の課金 (上流では入力秒数 × 出力解像度の単価)
- 端点固定の生成での `aspect_ratio` の扱いと、2K の実ピクセル数

### 訂正の経緯

- 2026-10-12 初版: モデルページと llms.txt だけを見て「`input_references` は画像のみで、参照動画は使えない」と書いた
- 同日、API リファレンス、OpenAPI 仕様、Endpoints API の入力モダリティ、上流の MiniMax API を確認して改めた

## ライセンス (MiniMax H3 Community License)

出典: [LICENSE](https://huggingface.co/MiniMaxAI/MiniMax-H3/blob/main/LICENSE)。以下は条文の要約で、法的な解釈ではない。

- 対象地域 (§I.3, §I.5, §II): 全世界から EU・英国・韓国・米国を除いた地域。除外地域の利用者は MiniMax に別途ライセンスを相談する。モデルカードでは「申請フォームが必要」と書かれている
- 除外地域での扱い (§V.4): MiniMax H3 Works とその Outputs を除外地域で使用・複製・配布・表示してはならない、という趣旨の条項がある
- 出力 (§I.12, §VI.4): Output は Hosted Services 経由の結果も含む。MiniMax は Outputs に権利を主張せず、利用の責任は利用者にある
- Hosted Services (§I.8): API・Web など遠隔で提供される形態を指し、ライセンスの対象に含まれる
- 表示 (§IV.2): 商用の製品・サービスでは UI に「MiniMax H3」を目立つように表示する
- 商用の閾値 (§IV.1): 売上が 2,000 万米ドルを超える場合は事前の書面許可が要る
- 他モデルの改善への利用禁止 (§V.3)

### 解釈 (推測)

- `INITIAL_PLAN.md` は「ホスト型経由の生成は別の規約」と書いていたが、条文の定義上 Hosted Services 経由の出力にもこのライセンスが及ぶように読める。OpenRouter / MiniMax API 側の利用規約が別途重なるかは未確認
- §V.4 により、配布したアバターを除外地域の人が使う・表示することが問題になりうる。配布範囲の判断は M1 で詰める

## 未確認・次に調べること

- OpenRouter の `hailuo-3` で `video_url` の参照が反映されるか、どう課金されるか
- OpenRouter の `hailuo-3` で `aspect_ratio: "1:1"` の 2K が実際に何ピクセルか
- `hailuo-3` と `hailuo-3-max` で、首だけ回す FL2VA の端点の守られ方に差があるか
- OpenRouter / MiniMax API の利用規約と、Community License の関係
- `aigc_watermark` の既定値と、出力に透かしが入るか

## 関連

- [生成経路: OpenRouter](../references/video-generation-route.md)
- [あいびぃ氏の事例](2d-avatar-ivy432hz.md)
- [360° Orbit LoRA](minimax-h3-360-orbit-lora.md) — FL2VA 用のコミュニティ LoRA。1 枚から yaw の周回動画
- [OpenRouter で使える動画生成モデル](video-generation-models.md) — 他モデルとの比較 (2026-12)
