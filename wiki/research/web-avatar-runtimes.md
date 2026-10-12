---
type: Research
title: ブラウザで 2D アバターを動かす形式とランタイム
description: ブラウザで動く 2D アニメーションの形式とランタイム (Live2D の Web SDK と pixi-live2d-display、Spine、Rive、DragonBones、VRM、Inochi2D、Mesh Avatar Studio) の比較。ライセンスと、格子の「メッシュ変形 + 重み付きの重ね合わせ」を表せるか。結論は自前の WebGL ランタイムが最も素直に載る
tags: [web-runtime, file-format, license, live2d]
timestamp: 2026-10-13T13:00:00+09:00
sources:
  - https://www.live2d.com/en/sdk/license/
  - https://github.com/Live2D/CubismWebFramework
  - https://github.com/Live2D/CubismWebFramework/blob/develop/LICENSE.md
  - https://github.com/guansss/pixi-live2d-display
  - https://github.com/naari3/pixi-live2d-display
  - https://esotericsoftware.com/spine-runtimes
  - https://esotericsoftware.com/spine-runtimes-license
  - https://esotericsoftware.com/spine-applying-animations
  - https://rive.app/docs/editor/state-machine/states
  - https://rive.app/docs/editor/manipulating-shapes/meshes
  - https://rive.app/docs/runtimes/advanced-topic/format
  - https://rive.app/docs/runtimes/web/canvas-vs-webgl
  - https://github.com/rive-app/rive-wasm
  - https://github.com/DragonBones/DragonBonesJS
  - https://github.com/pixiv/three-vrm
---

# ブラウザで 2D アバターを動かす形式とランタイム

計画の成功条件「ブラウザでも動かせる経路がある」に向けて、ブラウザで動く形式とランタイムを並べた。
Inochi2D と Mesh Avatar Studio は別ページで調べ済みなので、ここでは要点だけ載せる。

調査日: 2026-10-13。各リポジトリの README と公式ドキュメントを読んだ。実際に動かしてはいない。

## 比較

| 形式 | Web ランタイム | ランタイムのライセンス | データをコードから作れるか | 格子補間を表せるか (解釈) |
| --- | --- | --- | --- | --- |
| Inochi2D (`.inp`) | Inox2D (Rust → WASM) | SDK は BSD-2-Clause。Inox2D は未確認 | ○ 形式は公開 | △ opacity バインドを Inox2D が無視する |
| Live2D (`.moc3`) | Cubism SDK for Web、pixi-live2d-display | Core は独自、Framework は Live2D Open Software License | × Cubism Editor が必要 | ○ (キーフォームごとに不透明度を持てる) |
| Spine (JSON / binary) | spine-ts (WebGL, Canvas, PixiJS, Three.js, Phaser ほか) | 利用者ごとに Spine Editor のライセンスが必要 | △ 形式の文書はある | △ 2 次元の重み付けがない |
| Rive (`.riv`) | rive-wasm (Canvas2D, WebGL2) | MIT | △ 読み取り用の文書はあるが、書き出しの手段は案内されていない | △ 2 次元の重み付けがない |
| DragonBones | DragonBonesJS (PixiJS, Phaser ほか) | MIT | ○ JSON | 未確認 |
| VRM | three-vrm | MIT | ○ glTF | × 3D 前提 |
| Mesh Avatar Studio (`.mavatar`) | npm `mesh-avatar` (WebGL2) | MIT | ○ | △ 1 枚の絵を歪ませる作りで、複数枚の重ね合わせはない |
| 自前 | WebGL / WebGPU | 自由 | ○ | ○ |

## Inochi2D

詳細は [Inochi2D をブラウザで動かす経路](inochi2d-web-runtimes.md)。

- Inox2D は公式の実験的な Rust 移植で、README は「prototype state」としている
- **opacity バインドを読み込むが何もしない**。`Cubic` 補間や `tint` のバインドがあると読み込み自体が失敗する
- 0.9 SDK の WASM と TypeScript のラッパーは開発中

## Live2D

出典: [CubismWebFramework](https://github.com/Live2D/CubismWebFramework)、[LICENSE.md](https://github.com/Live2D/CubismWebFramework/blob/develop/LICENSE.md)、[SDK のライセンス](https://www.live2d.com/en/sdk/license/)

- 公式は Cubism SDK for Web。Framework (TypeScript) は GitHub にあり、Cubism 5.3 対応。モデルを読む Cubism Core は**リポジトリに含まれず**、SDK のダウンロードページから入手する
- ライセンスは 2 層: Framework などの Components は Live2D Open Software License、Core は Live2D Proprietary Software License
- 公開 (リリース) 時のライセンス:
  - 直近の年間売上が 1,000 万円を超える事業者は Cubism SDK Release License が必要 (LICENSE.md)
  - 個人と小規模事業者は、拡張性のあるアプリを除き契約・支払いが不要 (ライセンスのページ)
  - 配信用の VTuber トラッキングソフトは「拡張性のあるアプリ (Expandable Application)」に当たり、審査と特別な契約が要る。それが事業の主要部分で年間売上が 2,000 万円を超える場合は、出版許諾契約と支払いが要る
  - Web アプリ (端末に入れずブラウザで提供するもの) は Plan B / E / G の対象
- コミュニティ製の PixiJS プラグイン:
  - [guansss/pixi-live2d-display](https://github.com/guansss/pixi-live2d-display): MIT。Cubism 2.1 と 4 (3 も可) に対応。README は PixiJS 6.x を要件にしている。Core は別途入れる
  - [naari3/pixi-live2d-display](https://github.com/naari3/pixi-live2d-display): フォーク。PixiJS 8.x と Cubism 5 に対応
- Web で表示する経路は充実している。問題は作る側で、`.moc3` は Cubism Editor でしか作れない ([Live2D を生成先にできるか](live2d-cubism.md))

## Spine

出典: [Spine Runtimes](https://esotericsoftware.com/spine-runtimes)、[Runtimes License](https://esotericsoftware.com/spine-runtimes-license)、[Applying Animations](https://esotericsoftware.com/spine-applying-animations)

- Web の公式ランタイムは Canvas、WebGL、Three.js、PixiJS、Phaser、Web Player、Web Components、CanvasKit。スケルトンは JSON か binary とテクスチャアトラスで、それぞれ形式の文書がある
- ライセンス: ランタイムを組み込んだ製品は、**利用者それぞれが Spine Editor のライセンスを持つ**ことが条件
- 複数のアニメーションを同時に掛けるにはトラックを使う。トラックは番号順に重ねて適用され、上のトラックの alpha で下と混ぜる。4 つのアニメーションを任意の重みで混ぜる方法 (双線形の重みなど) は、このページには書かれていない
- メッシュ変形は別ページで調べた ([変形技術の概観](avatar-deformation-techniques.md#メッシュ変形))

## Rive

出典: [States](https://rive.app/docs/editor/state-machine/states)、[Meshes](https://rive.app/docs/editor/manipulating-shapes/meshes)、[Format](https://rive.app/docs/runtimes/advanced-topic/format)、[Canvas vs WebGL](https://rive.app/docs/runtimes/web/canvas-vs-webgl)、[rive-wasm](https://github.com/rive-app/rive-wasm)

- Web ランタイムは MIT。`@rive-app/webgl2` (推奨)、`@rive-app/canvas`、機能を削った `canvas-lite` があり、`@rive-app/webgl` は非推奨
- 画像にメッシュを張り、頂点をタイムラインでキーにしたり、骨で動かしたりできる
- ステートマシンの混ぜ方:
  - 1D Blend: 数値の入力 1 つで複数のタイムラインを混ぜる。ドキュメントは、この混ぜ方は加算的で線形ではなく、予想外の結果になりうるとしている
  - Additive (Direct) Blend: タイムラインごとに数値の入力を持ち、その値で混ぜる
  - 2 次元の入力で格子状に混ぜる方法は書かれていない
- `.riv` はバイナリ形式で、型・ヘッダ・目次・オブジェクトの並びが文書になっている。参照用の読み取り実装もある。第三者が書き出す方法は案内されていない。主バージョンは 7 で、ランタイムは 1 つの主バージョンしか読まない

## DragonBones

出典: [DragonBonesJS](https://github.com/DragonBones/DragonBonesJS)

- MIT。Egret、PixiJS、Phaser、Hilo、Cocos Creator 向けの実装がある
- README からは更新の状況とメッシュ変形の有無を確かめられなかった。計画では「本家は放棄状態」としていた

## VRM

出典: [three-vrm](https://github.com/pixiv/three-vrm)

- three.js 用のローダーとランタイムで、MIT。MToon (トゥーン調の材質) は WebGPU 版もある (three.js r167 以降)
- 3D 前提で、角度ごとの絵を混ぜる表現には向かない (計画の判断のまま)

## Mesh Avatar Studio

詳細は [Mesh Avatar Studio](mesh-avatar-studio.md)。

- 独自形式 `.mavatar` と、WebGL2 のランタイム (npm `mesh-avatar`, MIT)。ブラウザ内の MediaPipe によるトラッキングから OBS への配信まである
- 1 枚の絵を格子メッシュで歪ませる作りで、角度ごとの絵は持たない

## 検討中の手法がブラウザに載るか (解釈)

以下は上の事実と計画からの見積もりで、試していない。

### 毎フレームの処理

格子補間 ([Inochi2D で表す案](../ideas/inochi2d-grid-morph-mapping.md)) をブラウザで描く場合の処理:

1. 頭の向き (yaw, pitch) から、格子のどのマスにいるかと、4 隅の重みを出す
2. 共通メッシュの頂点位置を、4 隅のキービューの頂点位置から双線形で求める (32×32 なら 1,089 頂点 × 4。JS でも軽い)
3. 4 枚のキービューを、同じメッシュ形状で重み付きで重ねて描く
4. 目・口の部品を同じメッシュの位置に重ねる。髪の揺れは、ばねを CPU で解き、頂点に重み付きのずれを足す ([髪の揺れの案](../ideas/hair-sway-physics.md))

計算量はどれも小さい。

### ランタイムごとの見込み

- **自前の WebGL / WebGPU ランタイム: 最も素直に載る**
  - 4 枚のテクスチャを 1 回の描画で読み、重み付きの平均を出せる。Inochi2D の opacity を重ねる方法は近似になる ([Inochi2D で表す案](../ideas/inochi2d-grid-morph-mapping.md#不透明度の重み)) が、自前なら正確な重み付き平均にできる
  - Mesh Avatar Studio が、MediaPipe → パラメータ → WebGL2 → OBS の経路の手本になる
- **Inox2D: そのままでは載らない**。opacity バインドが無視され、25 枚が全部重なって表示される。opacity を実装すれば載る見込み
- **Live2D: 表現はできる**が、作るのに Cubism Editor が要るので、生成から自動で作る計画には合わない
- **Spine / Rive: 2 次元の重み付けがなく**、4 枚を任意の重みで混ぜるには工夫が要る。Spine は利用者ごとのライセンスがあり、配布に向かない。Rive は `.riv` を書き出す手段が公式にない

### 重さの見積もり

- テクスチャ: 1024×1024 の RGBA は GPU 上で 1 枚 4MB。25 枚で約 100MB。デスクトップなら問題ない見込みだが、スマホでは重い。解像度を下げるか、GPU 用の圧縮テクスチャ (KTX2 / Basis など) を使う
- 一度に描くのは 4 枚だが、向きを素早く変えたときに読み込み待ちが出ないよう、全部を GPU に置いておく方がよい
- 配布サイズ: 25 枚を WebP などで圧縮すれば、計画の 30MB 以内に収まる見込み (1 枚あたりの大きさは未計測)

## 未確認・次に調べること

- Live2D の Release License と出版許諾の条件が、モデルの無償配布にどう掛かるか
- Rive のステートマシンで、入力 2 つから格子状の重み付けを組めるか。画像の不透明度をタイムラインで動かせるか
- DragonBones の更新状況
- 自前ランタイムで、まばたき・口の部品とメガネなどの重ね順をどう持つか ([目・口の部品の重ね順](../ideas/face-parts-layering.md))

## 関連

- [Inochi2D をブラウザで動かす経路](inochi2d-web-runtimes.md)
- [Mesh Avatar Studio](mesh-avatar-studio.md)
- [Live2D を生成先にできるか](live2d-cubism.md)
- [変形技術の概観](avatar-deformation-techniques.md)
- [格子補間を Inochi2D で表す案](../ideas/inochi2d-grid-morph-mapping.md)
