---
type: Research
title: Inochi2D をブラウザで動かす経路
description: Inochi2D のモデルをブラウザで表示する経路の比較。Inox2D (Rust, WebGL/WASM) の対応範囲 (opacity バインド無視、Cubic・tint で読み込み失敗、MeshGroup 非対応)、0.9 SDK の WASM と TypeScript ラッパー (開発中)、古い inochi2d-ts
tags: [inochi2d, web-runtime]
timestamp: 2026-10-12T16:10:00+09:00
resource: https://github.com/Inochi2D/inox2d
sources:
  - https://github.com/Inochi2D/inox2d
  - https://github.com/Inochi2D/inox2d/blob/main/inox2d/src/formats/payload.rs
  - https://github.com/Inochi2D/inox2d/blob/main/inox2d/src/formats/inp.rs
  - https://github.com/Inochi2D/inox2d/blob/main/inox2d/src/params.rs
  - https://github.com/Inochi2D/inox2d/tree/main/examples/render-webgl
  - https://github.com/Inochi2D/inochi2d/tree/main/web
  - https://github.com/Inochi2D/inochi2d/releases
  - https://github.com/Inochi2D/inochi2d-ts
  - https://nlnet.nl/project/Inochi2D/
---

# Inochi2D をブラウザで動かす経路

`INITIAL_PLAN.md` はブラウザ向けに Inox2D の WASM を使う想定を置いている。
Inochi2D 0.8 の公式 SDK (D 言語) にはブラウザ向けの正式な経路が無く、選択肢は下の 3 つ。

調査日: 2026-10-12。Inox2D は main (d4dd9dd, 2026-09-23)、SDK は main (4975d24, 2026-10-03) を読んだ。

## 比較

| 経路 | 状態 | 0.8 の INP | 備考 |
| --- | --- | --- | --- |
| [Inox2D](https://github.com/Inochi2D/inox2d) | 公式の実験的な Rust 移植。README は「prototype state」で本番利用は非推奨 | 読める (一部の機能で失敗・無視) | OpenGL と WebGL (WASM, trunk でビルド) の描画あり |
| 0.9 SDK の WASM + `web/inochi2d-ts` | 開発中。正式版なし | 0.9 SDK は 0.8 を変換して読む | nightly (2025-09-18) に wasm ビルドあり |
| [inochi2d-ts](https://github.com/Inochi2D/inochi2d-ts) (旧) | 2023-07 で止まっている | | Three.js ベース。使わない |

## Inox2D の対応範囲

README の機能表と、ソース (`formats/payload.rs`, `params.rs`) を読んだ結果。README と実装が食い違う箇所はソースを優先した。

| 機能 | 対応 | 根拠 |
| --- | --- | --- |
| INP / INX の読み込み | ○ | README |
| ノード `Node`, `Part`, `Composite`, `SimplePhysics` | ○ | `payload.rs` |
| ノード `MeshGroup` など他の型 | × 読み飛ばす (エラーにはならない) | `payload.rs` の `custom =>` |
| `deform` バインド | ○ | `params.rs` |
| `transform.t.x/y`, `transform.s.x/y`, `transform.r.x/y/z` | ○ | `payload.rs` |
| `zSort` バインド | ○ (README は未対応と書くが、実装はある) | `params.rs` |
| **`opacity` バインド** | **× 読み込むが何もしない** (`BindingValues::Opacity => {}`) | `params.rs` |
| `tint.*`, `screenTint.*`, `transform.t.z` など上記以外 | **× `UnknownParamName` で読み込み失敗** | `payload.rs` |
| 補間 `Linear`, `Nearest` | ○ | `payload.rs` |
| **補間 `Cubic`, `Stepped`** | **× `UnknownInterpolateMode` で読み込み失敗** | `payload.rs` |
| 物理 (SimplePhysics) | ○ | README |
| アニメーション | × | README |
| テクスチャ PNG / TGA | ○ | `inp.rs` |
| テクスチャ BC7 | × エラー | `inp.rs` |
| ブレンド `Normal`, `Multiply`, `ColorDodge`, `LinearDodge`, `Screen`, `ClipToLower`, `SliceFromLower` | ○。他のモードは `Normal` 扱い | `payload.rs` |
| 頂点インデックス | 最近 32 bit に変更 | コミット履歴 |

### このプロジェクトへの影響 (解釈)

以下は上の事実からの自分の解釈。

- **opacity バインドで格子点ごとの絵を切り替える (クロスフェードする) 作りは、Inox2D では表示されない**。全ての Part が既定の不透明度のまま重なる
- `Cubic` 補間や `tint` のバインドを 1 つでも使うと、モデル全体が読めなくなる。Inox2D でも開くモデルにするには、`Linear` / `Nearest` と、deform / transform / zSort / opacity だけに絞る必要がある
- MeshGroup を使った変形は Inox2D では効かない
- ブラウザ版を Inox2D に頼るなら、Inox2D に opacity バインドを実装する (Rust で数十行程度に見える、未確認) か、ブラウザ用には自前のランタイムを書く必要がありそう

## 0.9 SDK の Web 対応 (開発中)

- NLnet の助成の目標に WebASM / WebGL / WebGPU 対応が含まれる ([NLnet](https://nlnet.nl/project/Inochi2D/))
- SDK main に wasm 用のビルド設定、C FFI、`web/inochi2d-ts` (wasm を包む TypeScript、約 1,000 行) がある。`web/inochi2d-pixijs` は空
- nightly リリース (2025-09-18) に wasm のビルドが含まれる
- 0.9 の `deform` バインドはソース上コメントアウトされており (2026-10-03 時点)、現状ではメッシュ変形のモデルを動かせない見込み (推測)
- 正式版の時期は未定

## 関連

- [ブラウザで 2D アバターを動かす形式とランタイム](web-avatar-runtimes.md) — 他の形式との比較
- [Inochi2D](inochi2d.md)
- [INP ファイル形式](inochi2d-inp-format.md)
- [格子補間を Inochi2D で表す案](../ideas/inochi2d-grid-morph-mapping.md)
