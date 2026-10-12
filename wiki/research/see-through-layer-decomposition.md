---
type: Research
title: "See-through: アニメ絵 1 枚からの層分解"
description: アニメキャラの絵 1 枚を、隠れた部分まで補完した部位ごとの RGBA の層 (最大 23 層) と前後関係に分け、PSD で出す研究 (SIGGRAPH 2026)。コードは Apache-2.0、重みは OpenRAIL++。役割はパーツ分けで、別の角度の絵やリグは作らない。Hugging Face Space (ZeroGPU) の設定と PRO の枠、出力の層の一覧、PSD を受けて動かす周辺ツール (Anime2.5DRig, Stretchy Studio) もまとめる
tags: [segmentation, image-generation, license, prior-art]
timestamp: 2026-10-12T23:30:00+09:00
resource: https://github.com/shitagaki-lab/see-through
sources:
  - https://arxiv.org/html/2602.03749v1
  - https://github.com/shitagaki-lab/see-through
  - https://huggingface.co/layerdifforg/seethroughv0.0.2_layerdiff3d
  - https://huggingface.co/spaces/24yearsold/see-through-demo
  - https://huggingface.co/spaces/24yearsold/see-through-demo/blob/main/app.py
  - https://huggingface.co/spaces/24yearsold/see-through-demo/blob/main/common/utils/inference_utils.py
  - https://huggingface.co/spaces/24yearsold/see-through-demo/blob/main/inference/scripts/further_extr.py
  - https://huggingface.co/docs/hub/spaces-zerogpu
  - https://lilting.ch/articles/see-through-anime-layer-decomposition
  - https://github.com/852wa/Anime2.5DRig
  - https://github.com/MangoLion/stretchystudio
---

# See-through: アニメ絵 1 枚からの層分解

アニメキャラの絵 1 枚を、部位ごとの層に自動で分ける研究。**隠れていた所も補完 (inpaint) し、前後関係も推定する**。
計画で「先に調べるべき」とした「アニメ絵のパーツ分けと描き足し」に直接当たる。

**役割はパーツ分けまで**。別の角度の絵は作らず、メッシュやパラメータ (リグ) も作らない。
著者も README で「Image-to-Live2D ではない」と書き、細かい分け方の判断、リギング、作り手の意図の 3 つは対象外としている ([GitHub](https://github.com/shitagaki-lab/see-through))。

調査日: 2026-10-12。論文の HTML 版、GitHub の README、Hugging Face のモデルカードと Space のコード、ZeroGPU の文書、試用記事 1 本、周辺ツール 2 つの README を読んだ。動かしていない。

## 概要

- 論文: Lin, Li, Qin ほか「See-through: Single-image Layer Decomposition for Anime Characters」arXiv:2602.03749 (2026-02-03)。**ACM SIGGRAPH 2026 Conference Papers** に掲載 ([arXiv](https://arxiv.org/html/2602.03749v1), [GitHub](https://github.com/shitagaki-lab/see-through))
- コード: GitHub の shitagaki-lab/see-through。**Apache-2.0**。2026-03 公開、2026-10-12 時点で約 4,500 スター。2026-04-14 に学習用のスクリプトも公開 (23 部位の V3 モデル)
- 動かし方: ローカルで `inference/scripts/inference_psd.py`、Hugging Face Space、ModelScope のデモ、ComfyUI のノード ([GitHub](https://github.com/shitagaki-lab/see-through))

## 出力

- 部位ごとの RGBA の層。**隠れていた部分も描き足される**。論文の分類は 19 種、現行の V3 モデルは**最大 23 層** ([論文](https://arxiv.org/html/2602.03749v1), [GitHub](https://github.com/shitagaki-lab/see-through))
- 部位ごとの疑似深度 (前後関係)。Live2D の ArtMesh の描画順から学習したもので、実際の距離ではない
- 背景は作らない。書き出しは層を分けた PSD と、途中の深度マップ・マスク

### 層の一覧 (V3)

[inference_utils.py](https://huggingface.co/spaces/24yearsold/see-through-demo/blob/main/common/utils/inference_utils.py) より。**体と頭の 2 段階**で分ける。

1. 全体の絵から 13 層: front hair, back hair, head, neck, neckwear, topwear, handwear, bottomwear, legwear, footwear, tail, wings, objects
2. head の範囲を切り出し、拡大してもう一度分けて 11 層: headwear, face, irides (瞳), eyebrow, eyewhite (白目), eyelash (まつ毛), eyewear, ears, earwear, nose, mouth

- PSD を組む段階 ([further_extr.py](https://huggingface.co/spaces/24yearsold/see-through-demo/blob/main/inference/scripts/further_extr.py)) で、髪は顔との描画順で前髪 (`hairf`) と後ろ髪 (`hairb`) に振り分ける
- 後処理 `heuristic_partseg.py` で、深度による前後の分割と、左右の分割ができる ([GitHub](https://github.com/shitagaki-lab/see-through))
- **まぶたを閉じた目、開いた口などの差分は作らない**。出るのは入力の絵にある状態だけ (コードから読み取った解釈)

## 作り方と規模

- SDXL を元にした層生成 (LayerDiff 3D) と、アニメ向けに調整した Marigold による深度推定。体の部位分けに SAM ([論文](https://arxiv.org/html/2602.03749v1), [GitHub](https://github.com/shitagaki-lab/see-through))
- 重みの大きさ: LayerDiff 3D 9.5 GB、Marigold 3.1 GB、SAM 1.3 GB ([試用記事](https://lilting.ch/articles/see-through-anime-layer-decomposition))
- 学習データは約 9,102 体の Live2D モデル。各モデルに定番の「角度に追従する」動き (上下・左右・斜め) をつけ、首振りなどのポーズ違いのデータを増やしている ([論文](https://arxiv.org/html/2602.03749v1))
- 速さ: 論文では層分解 1 枚約 74 秒、深度約 10 秒 (RTX 4090)。現行版は体と頭の 2 段階なので、論文より時間がかかると README にある
- VRAM: 既定 (bf16) で 1280 px に約 12〜16 GB。12 GB 向けのオフロード、8 GB 向けの 4bit 量子化 (NF4)、ブロック入れ替えもある。インストール手順は CUDA 12.8 (ROCm も可) 前提 ([GitHub](https://github.com/shitagaki-lab/see-through))

## Hugging Face Space で試す

### Space の中身

[app.py](https://huggingface.co/spaces/24yearsold/see-through-demo/blob/main/app.py) より。

- Gradio の画面。入力は画像 1 枚。**正方形でない絵は余白を足して正方形にする**
- 設定は 3 つ:
  - Resolution: 768〜1280 (64 刻み)。既定 768。「無料枠では 768 推奨、高いと時間切れや枠の使い切りになりうる」と注記
  - Seed: 0〜9999、既定 42
  - 腕・目・耳を左右別の層にする (脚は分けない。左右がくっついている部位は分けない)
- 出力: 層を分けた PSD のダウンロードと、層の一覧の画像
- GPU は 1 回 最大 120 秒 (`@spaces.GPU(duration=120)`)
- Space のモデルは論文より新しい重みで、論文の結果と同じにはならない、と注記がある
- README の目安: 登録ユーザーで 1 日 1〜2 枚、1 枚 2〜3 分 (1280 px) ([GitHub](https://github.com/shitagaki-lab/see-through))

### ZeroGPU の枠

[ZeroGPU の文書](https://huggingface.co/docs/hub/spaces-zerogpu) より。

| アカウント | 1 日の GPU 時間 | 待ち行列の優先度 |
| --- | --- | --- |
| 未ログイン | 2 分 | 低 |
| 無料 | 5 分 | 中 |
| **PRO** | **40 分** (前払いクレジットで延長可、10 分 $1) | 最高 |

- 枠は最初に使った時点から 24 時間で戻る
- GPU は NVIDIA RTX Pro 6000 Blackwell の半分 (48 GB) が既定
- PRO は自分の ZeroGPU Space を 10 個まで作れる (Space を複製して自分の枠で動かす、といった使い方ができる)
- 枠は実際に動いた時間で減る (文書の xlarge の例で「実際の処理時間」に対して数えている)

### 試用記事の結果

[lilting.ch の記事](https://lilting.ch/articles/see-through-anime-layer-decomposition) より (クラウドの RTX PRO 6000 でローカル版を実行)。

- 入力 1280×1280 の背景透過の立ち絵。推論 2 分 5 秒。出力 PSD 7.9 MB
- 良かった点: 前髪 (アホ毛も) がきれいに分かれた。顔は face / eyebrow / eyelash / eyewhite / irides / mouth / nose に分かれた。前後関係は自然で、隠れた所の補完もそれなりに効いた
- 問題: サイドポニーが後ろ髪に一体化した (分類にポニーテールが無い)。頭の切り出しでポニーテールが切れた。footwear が PSD に入らず PNG だけで出た。黒タイツが透過背景で見えにくい
- 向く絵 (記事の見立て): 単体のキャラ、正面〜やや斜め、塗りが整理されている、アニメ的な描き方。避けたい絵: 複雑なフリル、顔の前の手や小物、極端な遠近、背景込み、強いデフォルメ、半透明やエフェクトの多い絵
- Live2D 用なら、口は真一文字より少し開いた笑顔の方が口の層を取りやすい、という見方
- 評価: PSD の叩き台を自動で作り、手で直す使い方が現実的

## PSD を受けて動かす周辺ツール

See-through の README が紹介しているもの。どちらも PSD から自動でリグを組む。

- **[Anime2.5DRig](anime-2.5d-rig.md)** (MIT): ブラウザだけで動く 2.5D アバター。**See-through の出力名をそのまま受け付ける**。メッシュ分割、まばたき・口パク、髪の物理を自動で組む。閉じ目・閉じ口が無ければ汎用の差分を自動で作る。MediaPipe FaceMesh で頭の向き・まばたき・視線・口・眉を追い、OBS のブラウザソースに出せる。層ごとの「奥行き」で首振り時の動く量を変える (視差) ([README](https://github.com/852wa/Anime2.5DRig))
- **Stretchy Studio** (MIT): ブラウザの 2D アニメーションツール。See-through の PSD を読み、DWPose などで骨を自動で作り、メッシュ変形・シェイプキーで動かす。Spine 4.0 の JSON に書き出せる ([README](https://github.com/MangoLion/stretchystudio))
- ほかに PachiPakuGen (PSD からまばたき・口パクの素材を作る)、PNGAL (Windows、立ち絵のアニメーション) がある ([GitHub](https://github.com/shitagaki-lab/see-through))

## ライセンス

- コード: Apache-2.0 ([GitHub](https://github.com/shitagaki-lab/see-through))
- 重み (LayerDiff 3D): **OpenRAIL++**。SDXL base 1.0 と Animagine XL 4.0 を元にしている。著者の寄与は Apache-2.0 だが、元のモデルのライセンスを引き継ぐ。**商用利用は可**。ただし用途の制限 (OpenRAIL の第 5 項と付属書 A) が全ての利用にかかり、重みや派生物を配布する、サービスとして提供する場合は、その制限を利用条件に入れて利用者に知らせる必要がある ([モデルカード](https://huggingface.co/layerdifforg/seethroughv0.0.2_layerdiff3d))
- 論文ページは CC BY-NC-SA 4.0 ([arXiv](https://arxiv.org/html/2602.03749v1))

## 論文に書かれた限界

- 体の外で、予測した層どうしが少し重なることがある
- 深度で前後に分けた層が安定しないことがある
- ワンピースで上着と下の服が重なる。靴は既定では前後に分けない
- 透明度の推定で、とても細い線 (細かい斜線) が柔らかくなる
- アニメーターの指摘: 髪の先や小物など細い所の確認が要る、ときどき「AI っぽい」質感が出る、左右の腕を別にするなど細かく分けてほしい

## このプロジェクトでの使い道 (解釈)

以下は未検証の推測。

- **2.5D の層分け**: 顔全体を 1 枚で混ぜると、髪が顔の前後を回り込む所でにじむ ([2.5D カートゥーンモデル](2.5d-cartoon-models.md))。See-through で「後ろ髪・顔・前髪」に分けられれば、層ごとに混ぜる構成が取れる。ただし格子点の 25 枚それぞれを分解すると、層の分け方や補完の中身が絵ごとに揃う保証は無い
- **まばたき・口の下地**: 目・口の層を抜いた下に補完済みの顔があるので、まばたきや口パクを層の差し替えで作れる。[Mesh Avatar Studio](mesh-avatar-studio.md) が自前でやっている「目を抜いて下地を補完する」作業に当たる。閉じ目などの差分自体は別に作る
- **Inochi2D / Live2D 向けの書き出し**: PSD を出すので、パーツ分けの手作業を置き換えられる可能性がある。Inochi Creator は PSD を読み込める ([Inochi2D](inochi2d.md))
- **比較対象**: Anime2.5DRig は「1 枚の絵 → See-through → 自動リグ → ブラウザで MediaPipe 追従 → OBS」を既にやっている。首振りは層の視差なので大きく回せない。このプロジェクトの「角度ごとの絵」がどれだけ上回るかを比べる相手になる
- **実行環境**: NVIDIA の GPU が前提で、手元の Mac では動かない見込み。生成はオフラインの前処理なので、Hugging Face Space かクラウドの GPU で済ませる
- 試す手順は [See-through を試す](../ideas/try-see-through.md) にまとめた

## 関連

- [デフォルメ絵での See-through の挙動](../findings/see-through-on-deformed-art.md) — 実際に試して分かったこと
- [See-through を試す](../ideas/try-see-through.md)
- [Anime2.5DRig](anime-2.5d-rig.md)
- [2.5D カートゥーンモデル](2.5d-cartoon-models.md)
- [Mesh Avatar Studio](mesh-avatar-studio.md)
- [Inochi2D](inochi2d.md)
- [Live2D Cubism を生成先にできるか](live2d-cubism.md)
