---
type: Reference
title: 動画生成の経路 (OpenRouter)
description: MiniMax H3 はローカルではなく OpenRouter の API で呼ぶ前提。この前提で計画から外れる手段 (参照動画の Ref2VA、seed 固定など) と費用の目安をまとめる
tags: [video-generation, minimax-h3, openrouter]
timestamp: 2026-12-11T02:40:00+09:00
sources:
  - https://openrouter.ai/minimax/hailuo-3/llms.txt
  - https://openrouter.ai/api/v1/videos/models
  - https://openrouter.ai/docs/guides/overview/multimodal/video-generation
  - https://openrouter.ai/openapi.json
  - https://openrouter.ai/api/v1/models/minimax/hailuo-3/endpoints
  - https://platform.minimax.io/docs/api-reference/video-generation-v2-create
---

# 動画生成の経路 (OpenRouter)

## 方針

- MiniMax H3 の呼び出しは、ローカル (ComfyUI, SGLang など) や HF Space ではなく **OpenRouter の Video API** で行う (2026-10-12 決定)
- モデル id は `minimax/hailuo-3`。安い `minimax/hailuo-3-max` (768p / 480p) も比較の候補にする
- 呼び出し方・パラメータの詳細は [MiniMax H3 の調査](../research/minimax-h3.md#openrouter-経由の呼び出し)

`INITIAL_PLAN.md` の「環境」節にある Space → ComfyUI / RunPod の流れは、この方針で置き換える。

例外: 回転動画を作る [360° Orbit LoRA](../research/minimax-h3-360-orbit-lora.md) は、LoRA を OpenRouter に載せられないため、HF Space (`pablodawson/minimax-h3-360-orbit`) を使っている。007 の回転動画 (`imgs/yokko-orbit.mp4`) と、009 の上下の段の回転動画 4 本 (2026-12-11, `experiments/009-dense-flow/build/gen_orbit.py`)。GPU は呼び出した HF アカウントの ZeroGPU の割り当てから使われ、絵はプロンプトの埋め込みを作る別の Space (`multimodalart/qwen3vl-conditioner`) にも送られる。方針そのもの (H3 本体は OpenRouter) は変えていない

## この前提で計画に効くこと

- 先頭・末尾の固定 (`frame_images` の `first_frame` / `last_frame`) は使える。計画の本線 (FL2VA で端点を固定) はそのまま
- 参照動画も使える見込み。`minimax/hailuo-3` の入力モダリティは text / image / video / audio で、`input_references` に `video_url` を入れられる。上流 (MiniMax 本体) も参照動画を受け付ける ([詳細](../research/minimax-h3.md#openrouter-経由の呼び出し))。`INITIAL_PLAN.md` の代案「参照動画を Ref2VA に入れる」は OpenRouter のまま試せる。実際に反映されるかは最初の 1 本で確かめる
  - `minimax/hailuo-3-max` は OpenRouter では text / image だけで、参照動画は使えない
- 端点固定と参照 (画像・動画・音声) は 1 回の生成で併用できない。上流の API で排他になっている。OpenRouter では両方送ると `frame_images` が優先される
- 端点固定の生成では、比率は入力画像で決まる (上流の仕様)。キーフレーム画像の比率をそろえておく
- `seed` を指定できない。同じ入力でも作り直すと結果が変わるので、採用したクリップは必ず保存する
- ControlNet 版 (深度などの制御動画) は使えない (ComfyUI のテンプレートにしかない)
- `hailuo-3` は 2K しか選べない。MiniMax 直なら 768P ($0.08/秒) と 4 秒が選べるので、費用が効いてきたら直接呼ぶことも検討する

## 費用の目安

2026-10-12 時点の料金 ([Video Models API](https://openrouter.ai/api/v1/videos/models)) からの計算。MiniMax 直の料金は [調査ページ](../research/minimax-h3.md#料金-minimax-直)。

| モデル | 単価 | 5 秒 × 1 本 | 5 秒 × 16 本 (M3 の 1 セット) |
| --- | --- | --- | --- |
| `minimax/hailuo-3` (2K) | $0.13/秒 | $0.65 | $10.4 |
| `minimax/hailuo-3-max` (768p) | $0.08/秒 | $0.40 | $6.4 |
| `minimax/hailuo-3-max` (480p) | $0.05/秒 | $0.25 | $4.0 |

- 最短 5 秒。失敗した生成は課金されない
- 参照動画を使う場合、上流では入力動画の秒数にも出力単価がかかる (2K なら $0.13/秒)。OpenRouter での課金は未確認
- 作り直し・まばたき用クリップ (格子点 25 か 9 本) で数倍になる

## 準備

- API キーは環境変数 `OPENROUTER_API_KEY` で渡す。リポジトリに置かない
- ライセンス上、Hosted Services 経由の出力も Community License の対象に読める ([ライセンスの要約](../research/minimax-h3.md#ライセンス-minimax-h3-community-license))

## 関連

- [MiniMax H3 の調査](../research/minimax-h3.md)
- [OpenRouter で使える動画生成モデル](../research/video-generation-models.md) — H3 以外の候補 (Seedance 2.5, Wan 3.0 / HappyWan, Gemini Omni) との比較 (2026-12)
