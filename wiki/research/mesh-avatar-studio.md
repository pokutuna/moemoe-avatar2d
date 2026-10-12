---
type: Research
title: Mesh Avatar Studio
description: 1 枚のイラストから、コーディングエージェントがリグを置いて 2D メッシュアバターを作るツール (MIT)。首振りは 1 枚の絵を数 % ずらすだけで、新しい角度の絵は持たない。形式 .mavatar と WebGL2 ランタイム (npm mesh-avatar)、ブラウザ内の MediaPipe トラッキング、OBS 配信まである。このプロジェクトとの比較
tags: [prior-art, mesh-deformation, web-runtime, face-tracking]
timestamp: 2026-10-12T20:00:00+09:00
resource: https://github.com/shinshin86/mesh-avatar-studio
sources:
  - https://github.com/shinshin86/mesh-avatar-studio
  - https://github.com/shinshin86/mesh-avatar-studio/blob/main/README.ja.md
  - https://github.com/shinshin86/mesh-avatar-studio/blob/main/docs/agent-guide.md
  - https://github.com/shinshin86/mesh-avatar-studio/blob/main/docs/format.md
  - https://github.com/shinshin86/mesh-avatar-studio/blob/main/docs/rig-fields.md
  - https://github.com/shinshin86/mesh-avatar-studio/blob/main/docs/rig-mapping.md
  - https://github.com/shinshin86/mesh-avatar-studio/blob/main/packages/runtime/README.md
  - https://github.com/shinshin86/mesh-avatar-studio/blob/main/packages/runtime/src/engine/rig.js
  - https://github.com/shinshin86/mesh-avatar-studio/blob/main/src/live/tracking.ts
---

# Mesh Avatar Studio

1 枚のイラストから、まばたき・口パク・首振り・呼吸・髪の揺れをする 2D メッシュアバターを作るツール。
**リグを置く作業をコーディングエージェント (Claude Code / Codex) にやらせる**点が特徴で、
「リグを手で組まない」という目的はこのプロジェクトと同じ。

調査日: 2026-10-12。リポジトリを clone して README・docs・エンジンのコードを読んだ。動かしてはいない。

## 概要

- 作者 shinshin86 (Yuki Shindo)。コードは MIT。2026-10-04 作成、2026-10-12 時点で 628 スター。毎日のように更新されている
- 構成: Vite + React のローカルエディタ、WebGL2 のランタイム (npm パッケージ `mesh-avatar`, 0.1.1)、エージェント用の Python ツール群
- サンプル「ミコ」(1254×1254 の PNG) は一式で 13 MB。画像はミコの利用ガイドラインに従い、MIT の対象外
- 推奨: Claude Code + Claude Opus 5.5、または Codex + GPT-6.1 Sol

## 作り方

[エージェント向けの手順書](https://github.com/shinshin86/mesh-avatar-studio/blob/main/docs/agent-guide.md) より。

1. 視覚の較正テスト (`tools/vision-check.py`): 番号付きの目印を描いた画像の座標を読ませて採点する。不合格なら作業を止める
2. 目盛り付きの拡大図 (`tools/grid.py`) を見ながら、エージェントが `rig.json` を埋める。全体図だけから座標を推定するのは禁止
3. 重ね描き (`tools/overlay.py`) で確認する。目の輪郭は約 2 px 以内で合わせる
4. レイヤーを切り出す (`build-layers.py`)。目・手・飾りを抜いて下地を補完 (inpaint) し、髪のマスクを作る
5. 決まったポーズで描画し (`npm run render-poses`)、目で見て確認する。直す → 作り直す → 描画するを 3 回まで
6. 閉じ目・半目・笑い目、口の「あ・い・お」を画像生成で描き分ける。編集マスクの外が変わっていたら却下する。画像生成できるのは Codex だけで、Claude Code はマスクと依頼文を用意するところまで
7. 人がエディタで点をドラッグして仕上げる

## リグと変形の仕組み

[rig-fields.md](https://github.com/shinshin86/mesh-avatar-studio/blob/main/docs/rig-fields.md) と [rig.js](https://github.com/shinshin86/mesh-avatar-studio/blob/main/packages/runtime/src/engine/rig.js) より。

- リグは元画像のピクセル座標で書く。中身は頭・胸・肩・鼻・口・目・耳・眉・顎の**楕円の影響範囲** (ガウス関数の重み)、目の輪郭の多角形、口の線、髪の房の折れ線、揺れる飾り、手の骨
- 下地の絵を格子メッシュ (粗い所は 14 px, 顔の周りは 7 px) にし、頂点を CPU で動かして WebGL2 で描く。目と口は fragment shader でまぶたの線や口の形を描く
- **首振り (angleX/Y, ±30)**: 頭の楕円の中で、中心ほど大きく動くなだらかな山型のずらしを加える。最大のずれは `shiftX` で、画像の幅の 3〜4 % から始めるよう書かれている。さらに鼻・口は大きく、耳は逆向きに、遠い側の目は細く、と部位ごとのずれを足す
- コメントによると、最初に試した球面への投影は縁の傾きが無限大になり、髪や指が折れたので、なだらかな山型に変えた
- 髪は房ごとのばね (物理)、顔の傾き (roll) は首の位置を中心にした回転
- **新しい角度の絵は一切持たない**。見えていなかった面 (横顔の頬や耳の裏) は出てこない

## 形式 `.mavatar`

[format.md](https://github.com/shinshin86/mesh-avatar-studio/blob/main/docs/format.md) より。

- 中身: `avatar.json` (マニフェスト)、`rig.json`、`built/` (下地 `base.png`、髪のマスク、目のパーツ、`layers.json`)、描き分け画像 `built/sprites/` (任意)、元画像 `source.png` (任意)
- `.mavatar` はこれを非圧縮の ZIP にしたもの。形式のバージョンは 1。仕様と検証ツール (`validate-avatar`, `pack-avatar`) が公開されている
- 動かし方の定数 (パラメータの範囲、ばねの強さ) はエンジン側にあり、ファイルには入らない

## ランタイムとトラッキング

- `mesh-avatar` (npm): `loadMeshAvatar(canvas, url)` で読み込み、`setParameters({ angleX: 10, ... })`、`setVoiceLevel`、`setExpression` などで動かす ([README](https://github.com/shinshin86/mesh-avatar-studio/blob/main/packages/runtime/README.md))
- パラメータは Live2D の標準に近い名前: `angleX/Y/Z`, `bodyAngleX/Z`, `breath`, `eyeLOpen/ROpen`, `eyeSmile`, `gazeX/Y`, `browY`, `mouthOpen`, `mouthForm` など
- トラッキングはブラウザ内の MediaPipe Face Landmarker ([tracking.ts](https://github.com/shinshin86/mesh-avatar-studio/blob/main/src/live/tracking.ts))。顔の回転行列から yaw/pitch/roll を出し、登録した正面との差を ±30 に切って `angleX/Y/Z` に入れる。ブレンドシェイプからまばたき・口・視線・眉を出す
- 配信: 操作画面から動きの数値だけを OBS のブラウザソース用の画面へ送る。マイクの音量で口を動かすこともできる。動かすにはローカルの開発サーバー (`npm run dev`) が要る

## このプロジェクトとの比較 (解釈)

以下は読んだ内容からの解釈で、未検証。

| | Mesh Avatar Studio | このプロジェクト |
| --- | --- | --- |
| 入力 | イラスト 1 枚 | イラスト 1 枚 |
| 首振り | 1 枚の絵を数 % ずらすだけ | 生成した角度ごとの絵を補間 |
| 回せる範囲 | 小さい。正面の絵の見え方のまま | 生成した角度まで (例: ±30°)。見えていなかった面も出る |
| 自動化するもの | リグの配置 (エージェントが座標を読む) | 角度ごとの絵 (動画生成) と対応点 |
| 目・口 | 画像生成で描き分け + shader | 計画では動画生成で作る |
| 配布先 | 独自形式 + 自前の WebGL ランタイム | 計画では Inochi2D |
| 容量 | サンプル 13 MB | 目標 30 MB |

- 狙いは重なるが、首振りの作り方が逆。こちらは 1 枚を変形するだけなので軽く、すぐ動く。代わりに大きく回すと絵が伸びる。このプロジェクトは大きな角度を絵で持つのが価値になる
- 参考にできそうなもの:
  - **ブラウザの経路**: 計画の「自前の軽量 Web ランタイム」と同じことをすでにやっている。MediaPipe → パラメータ → WebGL2 → OBS の作りは、そのまま手本になる。MIT なので、フォークして格子のクロスフェードを足す道もある
  - **エージェントに座標を読ませる手順**: 較正テスト、拡大図、重ね描きでの確認、決まったポーズで描いて確かめる、という流れは、このプロジェクトでパーツやマスクを置く作業にも使える
  - **目と口の描き分け**: マスクの外を変えない条件で画像生成し、外が変わったら却下する。計画のまばたきの作り方 (動画生成) と比べる候補になる
  - **組み合わせ**: 格子点ごとの絵それぞれに、この方式の小さな変形 (まばたき・口・髪の揺れ) を載せる、という分担もありうる
- `.mavatar` は角度ごとの複数の絵を持てないので、このプロジェクトの書き出し先にするなら形式の拡張が要る

## 関連

- [ブラウザで 2D アバターを動かす形式とランタイム](web-avatar-runtimes.md) — 他の形式との比較
- [変形技術の概観](avatar-deformation-techniques.md)
- [Inochi2D をブラウザで動かす経路](inochi2d-web-runtimes.md)
- [あいびぃ氏の事例](2d-avatar-ivy432hz.md)
- [格子点の絵を画像生成で作る案](../ideas/keyframes-by-image-generation.md)
