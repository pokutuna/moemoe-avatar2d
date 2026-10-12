---
type: Research
title: Inochi2D (配布形式の第一候補)
description: Inochi2D の構成 (SDK / Creator / Session / Inox2D)、バージョンと開発状況、モデルの仕組み (ノード・パラメータ・バインド・物理)、基本の作業手順、できることと制限、macOS で起動しない問題をまとめる。詳細は形式・トラッキング・ブラウザの各ページへ
tags: [inochi2d, file-format, face-tracking, web-runtime, license]
timestamp: 2026-10-12T15:40:00+09:00
resource: https://github.com/Inochi2D/inochi2d
sources:
  - https://github.com/Inochi2D/inochi2d
  - https://github.com/Inochi2D/inochi2d/tree/v0.8.7
  - https://github.com/Inochi2D/inochi2d/releases
  - https://github.com/Inochi2D/inochi-creator/releases/tag/v0.8.6
  - https://github.com/Inochi2D/inochi-session/releases/tag/v0.8.7
  - https://github.com/Inochi2D/inox2d
  - https://github.com/Inochi2D/inochi2d-docs
  - https://github.com/Inochi2D/inochi2d-docs/blob/main/docs/source/inochi2d/faq.rst
  - https://github.com/Inochi2D/inochi2d-docs/blob/main/docs/source/spec/payload/blending.rst
  - https://github.com/Inochi2D/example-models
  - https://github.com/Inochi2D/inochi-creator/issues/493
  - https://github.com/Inochi2D/inochi-creator/issues/318
  - https://github.com/Inochi2D/inochi-creator/issues/496
  - https://github.com/Inochi2D/inochi-creator/issues/483
  - https://github.com/Inochi2D/inochi-creator/issues/475
  - https://nlnet.nl/project/Inochi2D/
  - https://kitsunebi-games.itch.io/inochi-creator
  - https://store.steampowered.com/app/2108550/Inochi_Creator/
---

# Inochi2D (配布形式の第一候補)

レイヤー分けした 2D の絵をメッシュにして、パラメータに応じて実行時に変形する、リアルタイム 2D パペットの形式とその実装。
Live2D Cubism と同じ種類の仕組みで、形式とツールがオープンソース (BSD-2-Clause)。
このプロジェクトでは、生成したアバターの配布形式の第一候補にしている (`INITIAL_PLAN.md`)。

調査日: 2026-10-12。ソースは各リポジトリのタグ (SDK v0.8.7, Creator v0.8.6, Session v0.8.7) と、
main ブランチ (SDK 4975d24 / 2026-10-03, Inox2D d4dd9dd / 2026-09-23) を読んだ。

詳細ページ:

- [INP ファイル形式 (0.8)](inochi2d-inp-format.md) — exporter を書くための構造
- [Inochi Session とトラッキング](inochi-session-tracking.md) — トラッカーの値をパラメータへ割り当てる仕組み
- [ブラウザで動かす経路](inochi2d-web-runtimes.md) — Inox2D と 0.9 の WASM

## 構成

| もの | 役割 | 言語 | 最新の正式版 | 備考 |
| --- | --- | --- | --- | --- |
| [inochi2d](https://github.com/Inochi2D/inochi2d) (SDK) | 形式の参照実装。読み込み・変形・描画 | D | v0.8.7 (2024-10-02) | main は 0.9 の作り直し中。nightly (2025-09-18) に wasm のビルドあり |
| [Inochi Creator](https://github.com/Inochi2D/inochi-creator) | リギング用 GUI。PSD/KRA の取り込み、メッシュ、パラメータ、物理、アニメーション、INP 書き出し | D | v0.8.6 (2024-09-18) | 0.8.7 は無い |
| [Inochi Session](https://github.com/Inochi2D/inochi-session) | 配信用アプリ。トラッキングをパラメータに割り当てて動かす | D | v0.8.7 (2024-09-19) | |
| [Inox2D](https://github.com/Inochi2D/inox2d) | Rust による再実装。OpenGL / WebGL | Rust | リリースなし | 公式の実験的な移植。README では「prototype state」 |
| [facetrack-d](https://github.com/Inochi2D/facetrack-d) | Session が使うトラッキング受信ライブラリ | D | | |
| [example-models](https://github.com/Inochi2D/example-models) | 公式サンプル Aka / Midori (.inx と PSD) | | | CC BY 4.0 |

- 開発の中心は Kitsunebi Games (Luna Nielsen 氏)。NLnet の助成 (2024-02〜2025-09) で 0.9 を進めた。目標は「将来性と移植性」で、Godot / Unity への組み込み、WebASM / WebGL / WebGPU、新しい UI ツールキット ([NLnet](https://nlnet.nl/project/Inochi2D/))
- 2026-10 時点で 0.9 の正式版は出ていない。SDK の main には 2026-10-03 まで コミットがあり、パラメータやノードの作り直しが続いている
- Creator と Session の正式版は 2024-09 以降出ていない。Steam のページも「最後の更新は 2 年以上前」と表示する

## 入手とライセンス

- いずれも BSD-2-Clause。GitHub Releases に Windows / macOS / Linux のビルドがあり、無償で入手できる ([Creator](https://github.com/Inochi2D/inochi-creator/releases/tag/v0.8.6), [Session](https://github.com/Inochi2D/inochi-session/releases/tag/v0.8.7))
- Creator は itch.io で $40 以上の有償配布もある。無償の評価版もあり、起動時に購入を促す表示が出る ([itch.io](https://kitsunebi-games.itch.io/inochi-creator))。Steam でも販売 (¥3,400)
- 利用者に Session を入れてもらう前提なら、ツールの費用はかからない

## モデルの仕組み

SDK v0.8.7 のソース (`source/inochi2d/core/`) から読んだ。形式の詳細は [INP ファイル形式](inochi2d-inp-format.md)。

### ノード

パペットはノードの木で、描画されるのは Part。

| 型 | 役割 |
| --- | --- |
| `Node` | 変換 (平行移動・回転・拡大) だけを持つ入れ物 |
| `Part` | テクスチャ付きメッシュ。不透明度、色 (tint / screenTint)、ブレンドモード、マスクを持つ |
| `Composite` | 子をまとめて一度オフスクリーンに描き、合成してから不透明度・ブレンドを掛ける |
| `MeshGroup` | 自分のメッシュの変形を子のメッシュに伝える (格子変形のような使い方) |
| `SimplePhysics` | 振り子 / ばね振り子の物理で、指定したパラメータを動かす |
| `AnimatedPart`, `Shapes` | 型は定義されているが、用途は確かめていない |

- 描画順は `zsort` で決まる。値は親から累積し、**大きいほど奥** (先に描かれる)。`Puppet.selfSort` は zSort の降順に並べる
- マスクは Part ごとに、別の Drawable を `Mask` / `DodgeMask` として指定する。ブレンドモードの `ClipToLower` / `SliceFromLower` でも簡易的なマスクができる ([Blending の仕様](https://github.com/Inochi2D/inochi2d-docs/blob/main/docs/source/spec/payload/blending.rst))
- メッシュの頂点インデックスは 16 bit (`ushort[]`) なので、1 メッシュ 65,535 頂点まで

### パラメータとバインド

- パラメータは 1D か 2D (`is_vec2`) の値で、範囲 (`min` / `max`) と既定値を持つ。トラッキングやアニメーションはパラメータの値を動かす
- パラメータの軸には「軸の点」(axis points) を置く。0〜1 に正規化した位置で、両端の 0 と 1 は必ずある。2D なら X と Y の点の直積が格子になる
- バインドは「パラメータ → ノードのプロパティ」の対応で、格子点ごとに値を持つ。格子点の間は補間する
  - バインドできるもの: `deform` (Drawable の頂点ごとのずれ), `transform.t.x/y/z`, `transform.r.x/y/z`, `transform.s.x/y`, `zSort`, Part の `opacity` / `tint.r/g/b` / `screenTint.r/g/b` / `emissionStrength` / `alphaThreshold`, SimplePhysics の物理定数
  - 補間モード: `Nearest`, `Linear` (2D では双線形), `Cubic` (双三次), `Stepped`
  - `deform` は頂点ごとの差分 (基準メッシュからのずれ) で、変形スタックに積まれる
  - `opacity` は掛け算で効く。複数のパラメータが同じ Part の opacity に掛かると積になる (`offsetOpacity *= value`)
- 1 つのパラメータ値の合成方法 (`merge_mode`): Additive / Weighted / Multiplicative / Forced / Passthrough

公式サンプル Aka の頭の向きは、2D パラメータ `Head:: Yaw-Pitch` (-1〜1、X に 9 点 × Y に 3 点) に、114 個のバインド (deform, transform, zSort) を付けて表現している。

### 物理・アニメーション・自動化

- `SimplePhysics` ノードは、モデル (`Pendulum` / `SpringPendulum`)、出力の写像 (`AngleLength` / `XY` など)、重力・長さ・周波数・減衰・出力倍率を持ち、対象パラメータを動かす。Aka は 19 個で髪・耳・袖・スカートを揺らしている
- 0.8 からアニメーション (パラメータのキーフレーム) をモデルに保存できる ([FAQ](https://github.com/Inochi2D/inochi2d-docs/blob/main/docs/source/inochi2d/faq.rst))
- パペット単位の自動化 (`automation`: `sine`, `physics`) もある

### メタデータ (利用条件)

`meta` に作者・著作権表示・ライセンス URL と、利用条件 (`rights`) を書ける。
`rights` は、使える人 (`onlyAuthor` / `onlyLicensee` / `everyone`)、暴力・性的表現・商用の可否、
再配布 (`prohibited` / `viralLicense` / `copyleftLicense`)、改変 (`prohibited` / `allowPersonal` / `allowRedistribute`)、帰属表示の要否を持つ。
H3 の生成物の利用条件をモデル自体に書いておく場所になる (`core/puppet.d`)。

## 基本の作業手順 (人が手で作る場合)

Creator 0.8.6 のソースと公式ドキュメント ([inochi2d-docs](https://github.com/Inochi2D/inochi2d-docs)) から。
ドキュメントは 2023-09 で更新が止まっており、Session の項は「大規模な作り直しを予定しているため簡素」としか書かれていない。

1. レイヤー分けした PSD (または KRA) を Creator に取り込む。レイヤーが Part になる。Live2D 用に切った PSD もおおむね使える
2. Part ごとにメッシュを作る (自動メッシュあり。0.8.6 で格子状の自動メッシュが追加)
3. パラメータを作り、軸の点を置き、各点で Part を変形・移動してバインドを記録する
4. 物理ノードやアニメーションを足す
5. 編集用の `.inx` で保存し、配布用に `.inp` を書き出す。書き出し時にテクスチャをアトラスに詰め直す (既定 2048px、余白 16px)
6. Session で `.inp` を読み、トラッカーを繋いでパラメータに割り当てる ([Session のページ](inochi-session-tracking.md))

このプロジェクトでは 1〜4 を Creator で行わず、exporter で INP を直接書く想定。

## できること・できないこと (このプロジェクトから見て)

| 計画で必要なこと | 0.8 の対応 | 根拠 |
| --- | --- | --- |
| 頭の向きを 2D パラメータの格子で表す | できる。軸の点は任意の数・位置に置ける | `param/package.d` |
| 格子点ごとにメッシュを変形 (deform) | できる。双線形または双三次で補間 | `param/binding.d` |
| 格子点ごとに不透明度を変える (クロスフェード) | SDK と Session ではできる。**Inox2D では無視される** | [ブラウザ経路](inochi2d-web-runtimes.md) |
| 左右別のまばたき・口の開閉 | パラメータとして作れる。トラッキングの割り当ては Session 側 | [Session](inochi-session-tracking.md) |
| 髪の揺れ | SimplePhysics でパラメータを揺らし、そのパラメータに deform をバインドする | `nodes/drivers/simplephysics.d` |
| トラッキングの割り当てをモデルと一緒に配る | できる。Session は割り当てを INP の拡張領域に保存する | [Session](inochi-session-tracking.md) |
| プログラムから INP を生成 | 形式は公開されており、JSON + テクスチャの単純な容器 | [INP 形式](inochi2d-inp-format.md) |
| ブラウザで動かす | 0.8 には公式の経路が無い。Inox2D (WebGL) は機能が欠ける。0.9 の WASM は開発中 | [ブラウザ経路](inochi2d-web-runtimes.md) |

## 制限・既知の問題

### macOS で Creator が起動しない

- Creator の公開ビルドは、macOS 15.3 以降で起動しない ([#493](https://github.com/Inochi2D/inochi-creator/issues/493), 2025-06 から未解決)。開発者のコメントでは、Apple が TLS 変数のメタデータの持ち方を変えたことが原因で、**公開済みの全バージョン**が該当する。UI の作り直し中のため 0.8 系の修正版は出せず、0.9 で直す予定
- この作業環境は macOS 26 (Darwin 25) なので、Creator の正式版はそのままでは動かない見込み (未確認)
- Session の macOS 版について同じ報告は見つからなかった。同じ D のツールチェーンでビルドされているので同じ問題が起きる可能性はあるが、未確認
- 古い別件として、macOS で SDL のライブラリ名の違いで落ちる問題と回避策がある ([#318](https://github.com/Inochi2D/inochi-creator/issues/318))
- 計画の「Creator / Session で開いて動く」の確認には、Windows か Linux の環境 (別 PC や VM) を用意する必要があるかもしれない。最初に手元の macOS で起動を試す

### Creator の 2D パラメータ周りの不具合

いずれも未解決 (2026-10-12 時点)。exporter で INP を直接書き、Creator では開いて見るだけにすれば影響は小さいと考える (推測)。

- 2D パラメータの Y 軸に軸の点を足して保存すると落ちる ([#496](https://github.com/Inochi2D/inochi-creator/issues/496), 0.8.6 と nightly)。1D を「To 2D」で 2D にしてから Y の点を足すと落ちる ([#483](https://github.com/Inochi2D/inochi-creator/issues/483))
- 名前が前方一致するパラメータ (`faceAngle` と `faceAngle*rightEye`) で、保存・読み込み後にアニメーションが入れ替わる ([#475](https://github.com/Inochi2D/inochi-creator/issues/475))。パラメータ名は互いに前方一致しないように付ける

### その他

- 公式ドキュメントは 2023 年で止まっている。仕様の正確な情報源はソースコード
- Creator の UI は ImGui で、英語と日本語以外の文字は表示できないことがある ([FAQ](https://github.com/Inochi2D/inochi2d-docs/blob/main/docs/source/inochi2d/faq.rst))
- Live2D のモデルとは互換性がない

## 0.9 (開発中) で変わること

SDK main (4975d24) の `tech-docs/` とソースから。

- 容器が INP2 になる。マジックが `TRNSRTS2` で、JSON をやめて独自のタグ付きバイナリ (リトルエンディアン, 32 bit 境界) になる ([inp2-puppet.md](https://github.com/Inochi2D/inochi2d/blob/main/tech-docs/inp2-puppet.md))
- 0.8 の INP (INP1) も読める。読み込み時に「0.8 の形式は非推奨」と警告し、変換する (`Puppet.fromStream`)
- 新しいノード: ボーン、メッシュデフォーマー、格子 (lattice) デフォーマー
- `deform` バインドの実装は作り直し中で、2026-10-03 の時点ではソース上コメントアウトされている (`param/bindings/deform.d`)
- C FFI、WASM ビルド、TypeScript ラッパー、Godot の GDExtension、Unity のバインディングを用意している

計画どおり 0.8 形式を対象にし、0.9 では 0.8 の読み込み互換に頼るのが安全と考える (推測)。

## 関連

- [INP ファイル形式 (0.8)](inochi2d-inp-format.md)
- [Inochi Session とトラッキング](inochi-session-tracking.md)
- [ブラウザで動かす経路](inochi2d-web-runtimes.md)
- [格子補間を Inochi2D で表す案](../ideas/inochi2d-grid-morph-mapping.md)
- [あいびぃ氏の事例](2d-avatar-ivy432hz.md)
- [Live2D Cubism を生成先にできるか](live2d-cubism.md) — 代替の配布先の検討
