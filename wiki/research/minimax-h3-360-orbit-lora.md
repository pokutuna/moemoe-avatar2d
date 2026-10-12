---
type: Research
title: MiniMax H3 360° Orbit LoRA
description: 1 枚の写真から、被写体を止めたままカメラが 360° 回る動画を作る H3 FL2VA 用の LoRA。学習データ・推奨設定・実行環境と、角度ごとのキーフレーム作りに使えるかの見立て (yaw のみ、体ごと回る、実写人物でしか試されていない)
tags: [video-generation, minimax-h3, prior-art, license]
timestamp: 2026-10-12T21:00:00+09:00
resource: https://huggingface.co/pablodawson/MiniMax-H3-360-Orbit-LoRA
sources:
  - https://huggingface.co/pablodawson/MiniMax-H3-360-Orbit-LoRA
  - https://huggingface.co/spaces/pablodawson/minimax-h3-360-orbit
  - https://huggingface.co/api/spaces/pablodawson/minimax-h3-360-orbit
  - https://huggingface.co/pablodawson/MiniMax-H3-360-Orbit-LoRA/discussions/5
  - https://huggingface.co/pablodawson/MiniMax-H3-360-Orbit-LoRA/resolve/main/media/girl2_lora.mp4
---

# MiniMax H3 360° Orbit LoRA

Pablo Dawson 氏が公開した [MiniMax H3](minimax-h3.md) の FL2VA 用 LoRA。同じ写真を先頭と末尾のフレームに与えると、
被写体を止めたままカメラが周りを 1 周し、最初のフレームに戻る動画を作る。
デモは HF Space [pablodawson/minimax-h3-360-orbit](https://huggingface.co/spaces/pablodawson/minimax-h3-360-orbit) にある。

調査日: 2026-10-12。モデルの公開は 2026-09-27、Space は 2026-09-28。

## 何をするか

出典: [モデルカード](https://huggingface.co/pablodawson/MiniMax-H3-360-Orbit-LoRA)

- 素の H3 FL2VA に同じ画像を先頭・末尾として与えると、静止画と解釈してほとんど動かない。先頭だけ与えるとカメラは動くが元の視点に戻らない
- この LoRA を足すと、カメラが 1 周して先頭のフレームに戻る。シーンは止まったまま
- 作者は Ref2VA との違いとして、参照入力は見た目の手がかり程度にしか扱われず、既知のフレームで終わらないことを挙げている
- 制限 (カード記載): 学習データは人物中心の正方形 73 フレームの 28 本だけで、他の被写体・比率・長さは試されていない。まばたきなどの小さな動きが残ることがある

## 学習

| 項目 | 値 |
| --- | --- |
| データ | ネットで集めた人物の Gaussian Splat 28 体の周回レンダリング。静的な 3D なので全フレームが幾何的に整合する |
| クリップ | 768×768, 73 フレーム, 24fps, 音声なし |
| キャプション | 全クリップで同じ 1 文 (下記)。dropout 0.05 |
| LoRA | rank 16 / alpha 16。`adaln_proj` 以外の全線形層 (208 モジュール) |
| 学習 | [ostris/ai-toolkit](https://github.com/ostris/ai-toolkit) の `minimax_h3`、partition `fl2va_pruned`。3000 ステップ、A100 80GB で約 10.4 時間 |
| ベース | H3 FL2VA の pruned 版 int8 ConvRot (Comfy-Org の repack)。キー名は ComfyUI 形式 (`diffusion_model.*`) |

## 推奨設定とプロンプト

| 項目 | 値 |
| --- | --- |
| キーフレーム | 同じ画像を先頭と末尾の両方に |
| 解像度 | 768×768 |
| フレーム数 | 73 (約 3 秒)。チェックポイントの制約で `17n + 5` に丸められる |
| ステップ | 28 |
| ガイダンス | なし (H3 はガイダンス蒸留済みで、CFG もネガティブプロンプトもない) |
| LoRA 強度 | 1.0 |
| 音声 | オフ |

プロンプトは学習時のキャプションをそのまま使う。

```text
One frozen instant. Only the camera moves. In a continuous 360 orbit. Preserve every person and object in exactly the same world position, orientation, shape and pose throughout the shot. Airborne objects remain suspended at the captured height and angle: no wobbling, shaking, spinning, drifting, falling or continued action. Keep faces, hands, clothing, liquids and the background motionless while retaining their natural appearance. Camera parallax is the only source of apparent movement. No cuts, zoom, morphing or added objects.
```

## 実行環境

出典: [Space の README](https://huggingface.co/spaces/pablodawson/minimax-h3-360-orbit)

- Space は ZeroGPU (A10G 枠, `xlarge` 割り当て)。H3 は bf16 で 195.9GiB あり Space の容量上限を超えるため、2 つに分けている
  - この Space: 枝刈り済み transformer (40.24GB) と VAE 2 つでノイズ除去
  - 別 Space [multimodalart/qwen3vl-conditioner](https://huggingface.co/spaces/multimodalart/qwen3vl-conditioner): Qwen3-VL (62.14GiB) でプロンプトの埋め込みを作り、gradio API で受け渡す
- 両方の GPU 使用は、ブラウザから使った利用者の ZeroGPU 割り当てに課金される。スクリプトから呼ぶと Space 側の少ない共有枠になる
- 実測 (README): 768×768, 73 フレーム, 28 ステップで約 107〜139 秒
- diffusers は H3 未対応のため、WIP の PR [huggingface/diffusers#14371](https://github.com/huggingface/diffusers/pull/14371) を固定コミットで入れている
- 入力画像は人物写真が前提で、NCII (非同意の性的画像) の分類器を通してから生成する
- 先頭と末尾の一致は README で測られている (先頭と末尾の平均絶対差 2.48、先頭と周回途中の差 82.95)
- Gaussian Splat を作るツールで、この LoRA の動画を入力にした例がある ([Discussion #5](https://huggingface.co/pablodawson/MiniMax-H3-360-Orbit-LoRA/discussions/5))

## 回転の進み方 (サンプルからの観察)

カードに付いた [girl2_lora.mp4](https://huggingface.co/pablodawson/MiniMax-H3-360-Orbit-LoRA/resolve/main/media/girl2_lora.mp4) (768×768, 73 フレーム) を 6 フレームおきに並べて見た。

- 1 周 73 フレームで、6 フレームでおよそ 30° 進む。1 フレームあたり約 5° で、目で見た範囲ではほぼ等速 (角度は目測)
- カメラが水平に回るので、頭だけでなく体ごと向きが変わる。上下の向き (pitch) は変わらない

## このプロジェクトに使えるか (推測)

以下は資料とサンプル 1 本からの見立てで、キャラ画像では試していない。

使えそうな点:

- 1 枚の絵から、幾何的にそろった yaw の連続ビューが出る。[画像生成で格子点の絵を作る案](../ideas/keyframes-by-image-generation.md) の懸念「25 枚を別々に生成すると造形がずれる」に対し、1 本の動画から切り出せば yaw 方向のそろいは良くなりそう
- 被写体を止める学習なので、口や表情が勝手に動く問題が素の I2V より少ない見込み
- 使い方の候補: 周回動画から yaw ±15°, ±30° に当たるフレームを取り、それを本線 (OpenRouter の FL2VA) の端点にする

合わない点:

- **yaw しか出ない**。5×5 格子の pitch 方向は別の手段が要る。部分的な周回や上下の周回は学習していない
- **体ごと回る**。アバターでは首から下を止めて頭だけ向けたい。頭部だけ切り出して使う、体の回転を別に扱う、などの工夫が要る
- **アニメ絵は未検証**。学習は実写人物の Splat 28 本だけ。アニメ絵は横顔・後ろ姿で形の約束事が実写と違い、崩れる可能性がある
- **角度が粗い**。±30° の範囲は 73 フレーム中 13 フレームほど。フレーム数を増やすと細かくなる見込みだが、73 以外は未検証
- **OpenRouter では使えない**。LoRA は API に載せられないため、[生成経路の方針](../references/video-generation-route.md) から外れる。Space (ZeroGPU の割り当て) かローカル (ai-toolkit / ComfyUI、pruned で transformer 約 40GB) で動かすことになる

## ライセンス

- ベースモデルと同じ MiniMax H3 Community License ([要約](minimax-h3.md#ライセンス-minimax-h3-community-license))
- Space の README は「コミュニティ・非商用の条件」と書いているが、条文の要約 (§IV.1: 売上 2,000 万米ドル以下なら商用可、表示義務あり) とは食い違う。README の表現なのか、条文の読み違いなのかは未確認

## 未確認・次に調べること

- アニメ調のキャラ画像 (正方形) で周回が崩れないか。特に横顔と、前髪・アホ毛などの形
- yaw ±30° に当たるフレームを本線の FL2VA の端点にしたとき、正面の絵とそろうか
- フレーム数を増やした (例: 141 = 17×8+5) ときの角度の細かさと品質

## 関連

- [MiniMax H3](minimax-h3.md)
- [生成経路: OpenRouter](../references/video-generation-route.md)
- [格子点の絵を画像生成で作り、FL2VA の端点にする案](../ideas/keyframes-by-image-generation.md)
- [あいびぃ氏の事例](2d-avatar-ivy432hz.md)
