---
type: Research
title: PNGTuber アプリ (書き出し先・比較対象として)
description: 絵の差し替えで動く PNGTuber アプリ (veadotube, PNGTuber-Remix, PNGTuber+, PyNGtuber, MotionPNGTuber ほか) の入力・顔トラッキング・形式・ライセンス。顔の向きで絵を 2 次元に切り替える機能は見つからず、頭の向きは絵の平行移動にしか使われていない。外部から WebSocket で状態や数値を送れるので、5x5 の絵の差し替えは作れるが、混ぜずに切り替わる
tags: [pngtuber, face-tracking, file-format, license, prior-art]
timestamp: 2026-10-12T22:00:00+09:00
sources:
  - https://veado.tube/
  - https://veado.tube/docs/tech/file/
  - https://veado.tube/docs/usage/veado/
  - https://veado.tube/docs/usage/veado/nodes/input/
  - https://veado.tube/docs/tech/api/
  - https://veado.tube/docs/tech/api/nodes/
  - https://github.com/MudkipWorld/PNGTuber-Remix
  - https://github.com/MudkipWorld/PNGTuber-Remix/blob/1.4.x/LICENSE
  - https://github.com/MudkipWorld/PNGTuber-Remix/blob/1.4.x/OnlineDoc/websocket.md
  - https://github.com/MudkipWorld/PNGTuber-Remix/blob/1.4.x/Main/Scripts/SaveAndLoad.gd
  - https://github.com/MudkipWorld/PNGTuber-Remix/blob/1.4.x/Scripts/Trackings/TrackingBackend.gd
  - https://github.com/MudkipWorld/PNGTuber-Remix/blob/1.4.x/Scripts/Trackings/OpenSeeFaceBackend.gd
  - https://github.com/MudkipWorld/PNGTuber-Remix/releases
  - https://github.com/ItsDoodyTime/MotionBridgerRemix
  - https://github.com/kaiakairos/PNGTuber-Plus
  - https://github.com/Gemmstone/PyNGtuber
  - https://github.com/Gemmstone/PyNGtuber/blob/main/Core/faceTracking.py
  - https://github.com/Gemmstone/PyNGtuber/blob/main/Viewer/script.js
  - https://github.com/ThomasR95/rahituber
  - https://github.com/rotejin/MotionPNGTuber
---

# PNGTuber アプリ (書き出し先・比較対象として)

PNGTuber は、状態 (喋っている・まばたき・表情) ごとの絵を差し替えて動くアバター。
このプロジェクトの 5×5 の角度ごとの絵を「状態」として載せられるか、という観点で調べた。

調査日: 2026-10-12。公式サイト・ドキュメント・README・一部のコードを読んだ。どのアプリも動かしてはいない。

## 結論

- **顔の向きで絵を 2 次元に切り替える機能は、調べた範囲のアプリに無かった**。頭の向きを使うアプリはあるが、使い道はパーツの平行移動 (視差) だけ
- veadotube と PNGTuber-Remix は WebSocket で外から状態を切り替えられる。顔の向きを別プログラムで測り、5×5 の格子点の絵に切り替える作りは可能。ただし**混ぜずに切り替わる**ので、格子点の間で絵が飛ぶ (解釈)
- 形式が公開されていて書き出し先にしやすいのは veadotube の `.veado`。PNGTuber-Remix は Godot の `store_var` をそのまま書いたファイルで、外から作るのは難しい (解釈)
- このプロジェクトの価値 (角度の間をモーフィングでつなぐ) は PNGTuber の形式に載らない。**書き出し先としては「おまけ」程度、比較対象としては「差し替えだけで済ませた場合の下限」**と位置づける (解釈)

## アプリごとの事実

| アプリ | 実装 | ライセンス | 対応 OS | 顔トラッキング | 外部制御 |
| --- | --- | --- | --- | --- | --- |
| veadotube mini | 非公開 | 無料 (OSS ではない) | Windows / Linux / macOS | 無し (入力はマイクと各種ショートカット) | WebSocket |
| veadotube (完全版) | 非公開 | 早期アクセス (Ko-fi) | Windows / Linux / macOS | 記載なし。カメラ入力のノードはある | WebSocket (数値・状態) |
| PNGTuber-Remix | Godot | 独自 (商用配布は要許可) | リリースは Windows / Linux のみ | OpenSeeFace (UDP) 内蔵 | WebSocket |
| MotionBridgerRemix | Python | 記載なし | Windows で確認済み | MediaPipe / OpenSeeFace | Remix 用の橋渡し (開発中) |
| PNGTuber+ | Godot 4.1 | Unlicense | — | 無し | — |
| PyNGtuber | Python / Qt / HTML | GPL-3.0 | Windows 以外で顔トラッキング | 頭の姿勢推定 | — |
| RahiTuber | C++ / SFML | 記載なし | — | — | — |
| MotionPNGTuber | Python | MIT | Windows、macOS (Apple Silicon, 実験的)、Ubuntu | 無し | — |

### veadotube

- mini は無料で、マイク、まばたきの絵、GIF、喋るときの揺れ、表情の枠、マウス・キーボード・ゲームパッド・MIDI・Stream Deck のショートカット、WebSocket に対応 ([veado.tube](https://veado.tube/))
- 完全版は早期アクセス中。ノードで 2D アバターを組む。HÖNK と PNGTuber+ のアバターを変換して読める ([veado.tube](https://veado.tube/), [usage](https://veado.tube/docs/usage/veado/))
- 入力ノード: マイク、カメラ、キーボード、ゲームパッド、MIDI、マウス、カーソル、Joy-Con、Kinect、Wiimote など。カメラは「映像を渡す」とだけあり、**顔や頭の向きの記載は無い** ([input](https://veado.tube/docs/usage/veado/nodes/input/))
- WebSocket API: `ws://127.0.0.1:2424?n=名前` に接続し、`nodes:` チャンネルで JSON を送る。外から操作できるノードは boolean、number、stateEvents。**number ノードには値を set / add でき、stateEvents では状態を set / push / pop できる** ([api](https://veado.tube/docs/tech/api/), [nodes](https://veado.tube/docs/tech/api/nodes/))
- 形式 `.veado`: 先頭が `VEADOTUBE` のチャンク形式 (ID、FourCC の種類、長さ、データ)。整数はリトルエンディアンの 7bit 可変長。画像・メタデータ・ノード・mini アバターなどのチャンクの仕様が公開されている。旧形式 (mini 1.4 の `.veadomini`) は画像と YAML の ZIP だった ([file](https://veado.tube/docs/tech/file/))

### PNGTuber-Remix

- オープンソースの PNGTuber アプリ (Godot)。リグを組んだモデル、PSD の読み込みに対応。最新リリース v1.4.7 (2026-08-09) の配布物は Windows と Linux だけ ([repo](https://github.com/MudkipWorld/PNGTuber-Remix), [releases](https://github.com/MudkipWorld/PNGTuber-Remix/releases))
- ライセンスは独自。ソフトの販売・再配布を含む商用利用と、Web サービスでの利用には事前の許可が要る。依頼の制作に使うのは可 ([LICENSE](https://github.com/MudkipWorld/PNGTuber-Remix/blob/1.4.x/LICENSE))
- WebSocket サーバー (既定ポート 9321): `state` で状態を名前か ID で切り替え、スプライトやグループの表示切り替え、移動・揺れ、モデルの読み込み (`.pngRemix` / `.save`) ([websocket.md](https://github.com/MudkipWorld/PNGTuber-Remix/blob/1.4.x/OnlineDoc/websocket.md))
- 顔トラッキング: OpenSeeFace の UDP (ポート 11573) を受ける。頭の回転は `Vector2(-yaw, -tanh(pitch)) * 強さ` の**位置のずれ**に変換されるだけ。ほかにまばたき、口の形、眉、視線 ([OpenSeeFaceBackend.gd](https://github.com/MudkipWorld/PNGTuber-Remix/blob/1.4.x/Scripts/Trackings/OpenSeeFaceBackend.gd), [TrackingBackend.gd](https://github.com/MudkipWorld/PNGTuber-Remix/blob/1.4.x/Scripts/Trackings/TrackingBackend.gd))
- 保存形式 `.pngRemix`: Godot の `FileAccess.store_var(save_dict, true)` で辞書をそのまま書く。拡張子 `.save` は PNGTuber+ の形式として別に読み込む ([SaveAndLoad.gd](https://github.com/MudkipWorld/PNGTuber-Remix/blob/1.4.x/Main/Scripts/SaveAndLoad.gd))
- MotionBridgerRemix: Remix 向けの顔・頭・目・眉・口のトラッキングの橋渡し。MediaPipe と OpenSeeFace。開発中で公開時期は未定。Windows で確認済み ([repo](https://github.com/ItsDoodyTime/MotionBridgerRemix))

### その他

- PNGTuber+: Godot 4.1.2 のプロジェクト。Unlicense。最終更新 2024-08 ([repo](https://github.com/kaiakairos/PNGTuber-Plus))
- PyNGtuber: 顔トラッキングは MediaPipe の顔の点から pitch / yaw / roll を推定し、`x = yaw*100`, `y = -pitch*100` を**マウス追従の代わり**に使う。表示側ではその値で画像を平行移動させる ([faceTracking.py](https://github.com/Gemmstone/PyNGtuber/blob/main/Core/faceTracking.py), [script.js](https://github.com/Gemmstone/PyNGtuber/blob/main/Viewer/script.js))。顔トラッキングは Windows 版では使えない ([README](https://github.com/Gemmstone/PyNGtuber))
- RahiTuber: C++ / SFML。README は itch.io を参照するだけ ([repo](https://github.com/ThomasR95/rahituber))
- MotionPNGTuber: ループ動画 + 口のスプライトで口パクする。髪や服の揺れは動画で出す。開発者向けのスナップショット (2026-04) ([repo](https://github.com/rotejin/MotionPNGTuber))

## このプロジェクトとの関係 (解釈)

以下は読んだ内容からの解釈で、未検証。

- **差し替えで作る場合の構成**: MediaPipe などで顔の向きを測る → 一番近い格子点を選ぶ → WebSocket で veadotube の状態か number ノードを切り替える。5×5 = 25 状態を用意すれば動く。絵は切り替わるたびに飛ぶ
- 角度の間の絵を増やせば飛びは小さくなるが、状態の数が増える。表情と掛け算になる点は 2.5D と同じ
- **書き出し先の候補にするなら veadotube**: 形式の仕様が公開され、macOS でも動き、外から状態を送れる。PNGTuber-Remix は macOS 向けの配布が無く、ライセンスも独自
- MotionPNGTuber の「動画をループさせ、口だけ重ねる」作りは、動画生成と相性が良い。格子点ごとの絵の代わりに、格子点ごとの短いループ動画を持つ、という発展も考えられる

## 関連

- [変形技術の概観](avatar-deformation-techniques.md)
- [Mesh Avatar Studio](mesh-avatar-studio.md)
- [2.5D カートゥーンモデル](2.5d-cartoon-models.md)
