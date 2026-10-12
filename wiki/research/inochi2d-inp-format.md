---
type: Research
title: Inochi2D の INP ファイル形式 (0.8)
description: exporter で INP を直接書くための 0.8 形式の構造。バイナリの容器 (JSON + テクスチャ + 拡張領域)、ノード・メッシュ・パラメータ・バインドの JSON、Creator の書き出し処理、公式サンプル Aka の実測値、0.9 の INP2
tags: [inochi2d, file-format]
timestamp: 2026-10-12T15:50:00+09:00
resource: https://github.com/Inochi2D/inochi2d/tree/v0.8.7
sources:
  - https://github.com/Inochi2D/inochi2d-docs/blob/main/docs/source/spec/inp/index.rst
  - https://github.com/Inochi2D/inochi2d-docs/blob/main/docs/source/spec/payload/blending.rst
  - https://github.com/Inochi2D/inochi2d/blob/v0.8.7/source/inochi2d/fmt/package.d
  - https://github.com/Inochi2D/inochi2d/blob/v0.8.7/source/inochi2d/fmt/binfmt.d
  - https://github.com/Inochi2D/inochi2d/blob/v0.8.7/source/inochi2d/core/puppet.d
  - https://github.com/Inochi2D/inochi2d/blob/v0.8.7/source/inochi2d/core/meshdata.d
  - https://github.com/Inochi2D/inochi2d/blob/v0.8.7/source/inochi2d/core/nodes/package.d
  - https://github.com/Inochi2D/inochi2d/blob/v0.8.7/source/inochi2d/core/nodes/common.d
  - https://github.com/Inochi2D/inochi2d/blob/v0.8.7/source/inochi2d/core/nodes/part/package.d
  - https://github.com/Inochi2D/inochi2d/blob/v0.8.7/source/inochi2d/core/nodes/composite/package.d
  - https://github.com/Inochi2D/inochi2d/blob/v0.8.7/source/inochi2d/core/nodes/meshgroup/package.d
  - https://github.com/Inochi2D/inochi2d/blob/v0.8.7/source/inochi2d/core/nodes/drivers/simplephysics.d
  - https://github.com/Inochi2D/inochi2d/blob/v0.8.7/source/inochi2d/core/param/package.d
  - https://github.com/Inochi2D/inochi2d/blob/v0.8.7/source/inochi2d/core/param/binding.d
  - https://github.com/Inochi2D/inochi-creator/blob/v0.8.6/source/creator/io/inpexport.d
  - https://github.com/Inochi2D/example-models
  - https://github.com/Inochi2D/inox2d/blob/main/inox2d/src/formats/inp.rs
  - https://github.com/Inochi2D/inochi2d/blob/main/tech-docs/inp2.md
  - https://github.com/Inochi2D/inochi2d/blob/main/tech-docs/inp2-puppet.md
  - https://github.com/yanjingzhaisun/inochi2d-toolkit
---

# Inochi2D の INP ファイル形式 (0.8)

Inochi2D 0.8 のモデルファイル `.inp` (配布用) と `.inx` (Creator の編集用) の構造。
exporter が INP を直接書くことを前提に、仕様文書と SDK v0.8.7 のソースを読んでまとめた。
仕様文書は「INP is subject to change」と書いており、仕様文書より SDK の実装が正確。

調査日: 2026-10-12。全体像は [Inochi2D](inochi2d.md)。

## 容器 (バイナリ)

`fmt/package.d` (`inLoadINPPuppet`, `inWriteINPPuppetMemory`) と `fmt/binfmt.d` より。整数は**ビッグエンディアン**。

| 順 | 内容 | 型 |
| --- | --- | --- |
| 1 | マジック `TRNSRTS\0` | 8 byte |
| 2 | JSON の長さ | u32 |
| 3 | JSON (UTF-8) | 可変 |
| 4 | `TEX_SECT` | 8 byte |
| 5 | テクスチャ数 | u32 |
| 6 | テクスチャごとに: 長さ (u32), 種類 (u8), データ | 繰り返し |
| 7 | (任意) `EXT_SECT` | 8 byte |
| 8 | (任意) 拡張の数 | u32 |
| 9 | 拡張ごとに: 名前の長さ (u32), 名前, データの長さ (u32), データ | 繰り返し |

- テクスチャの種類: `0` = PNG, `1` = TGA, `2` = BC7
- SDK の保存処理はテクスチャを **TGA** で書く。読み込みは imagefmt の `read_image` で形式を判別するので PNG も読める
- テクスチャ ID は TEX_SECT 内の 0 始まりの順番。JSON の Part は ID でテクスチャを参照する
- `.inx` も同じ容器 (Creator が独自の拡張を足す)
- EXT_SECT はアプリ固有のデータの置き場。Inochi Session はトラッキングの割り当てをここに保存する ([Session](inochi-session-tracking.md))
- 仕様にある Core / Standard / Extended のプロファイルは TBD のまま。拡張として `I2D_BLEND_ACCURACY`, `I2D_EXTENDED_BLEND_MODES` が定義されている

確認に使ったスクリプト (scratchpad、未コミット) の要点:

```python
b = open(path, 'rb').read()
assert b[:8] == b'TRNSRTS\0'
n = struct.unpack('>I', b[8:12])[0]
payload = json.loads(b[12:12+n])
```

## JSON のトップレベル

`core/puppet.d` の `serializeSelfImpl` / `deserializeFromFghj` より。

| キー | 内容 |
| --- | --- |
| `meta` | 名前・作者・著作権・利用条件 (下記) |
| `physics` | `{ "pixelsPerMeter": 1000, "gravity": 9.8 }` (既定値) |
| `nodes` | ルートノード (子を再帰的に持つ) |
| `param` | パラメータの配列 |
| `automation` | 自動化の配列 (`physics`, `sine`) |
| `animations` | アニメーション |
| `groups` | パラメータのグループ (Creator の表示用) |

### meta

- `name`, `version`, `rigger`, `artist`, `copyright`, `licenseURL`, `contact`, `reference`, `thumbnailId` (テクスチャ ID。無しは `4294967295` = uint.max), `preservePixels`
- `version` は保存時に SDK のバージョンで上書きされる
- `rights`: `allowedUsers` (`onlyAuthor` / `onlyLicensee` / `everyone`), `allowViolence`, `allowSexual`, `allowCommercial`, `allowRedistribution` (`prohibited` / `viralLicense` / `copyleftLicense`), `allowModification` (`prohibited` / `allowPersonal` / `allowRedistribute`), `requireAttribution`

## ノード

`core/nodes/` の各 `serializeSelfImpl` より。

### 共通

| キー | 内容 |
| --- | --- |
| `uuid` | u32。パペット内で一意。バインドや マスクはこれで参照する |
| `name`, `type`, `enabled` | `type` は下記の型名 |
| `zsort` | 描画順。親から累積し、**大きいほど奥** |
| `transform` | `{ "trans": [x,y,z], "rot": [x,y,z], "scale": [x,y] }` |
| `lockToRoot` | 親の変換を無視してルートに固定 |
| `children` | 子ノードの配列 |

0.8.7 で登録されている型: `Node`, `Tmp`, `Drawable`, `Part`, `AnimatedPart`, `Composite`, `MeshGroup`, `SimplePhysics`, `Shapes`, `Driver`。

### Part

| キー | 内容 |
| --- | --- |
| `mesh` | 下記 |
| `textures` | `[albedo, emissive, bump]` のテクスチャ ID。無しは uint.max |
| `blend_mode` | `Normal`, `Multiply`, `Screen`, `Lighten`, `ColorDodge`, `LinearDodge`, `AddGlow`, `Subtract`, `Exclusion`, `Inverse`, `DestinationIn`, `ClipToLower`, `SliceFromLower` など |
| `tint`, `screenTint` | RGB |
| `emissionStrength`, `opacity`, `mask_threshold` | float |
| `masks` | `[{ "source": uuid, "mode": "Mask" | "DodgeMask" }]` |
| `psdLayerPath` | Creator が PSD 取り込み時に付ける |

### mesh

| キー | 内容 |
| --- | --- |
| `verts` | `[x0, y0, x1, y1, ...]` の平坦な配列。ノードの原点からの相対ピクセル座標 |
| `uvs` | 同じく平坦。テクスチャ上の 0〜1 |
| `indices` | 三角形の頂点インデックス。**u16** なので 1 メッシュ 65,535 頂点まで |
| `origin` | `[x, y]` |
| `grid_axes` | (任意) 格子状メッシュのときの軸 |

`verts` と `uvs` の数は一致させる (inochi2d-toolkit の `verify` もこれを検査する)。

### Composite / MeshGroup / SimplePhysics

- `Composite`: `blend_mode`, `opacity`, `tint`, `screenTint`, `mask_threshold`, `masks`, `propagate_meshgroup`
- `MeshGroup`: `mesh` に加えて `dynamic_deformation`, `translate_children`
- `SimplePhysics`: `param` (対象パラメータの uuid), `model_type` (`Pendulum` / `SpringPendulum`), `map_mode` (`AngleLength` / `XY` / `LengthAngle` / `YX`), `gravity`, `length`, `frequency`, `angle_damping`, `length_damping`, `output_scale` ([x, y]), `local_only`

## パラメータとバインド

`core/param/package.d`, `core/param/binding.d` より。

### パラメータ

| キー | 内容 |
| --- | --- |
| `uuid`, `name` | |
| `is_vec2` | 2D なら true |
| `min`, `max`, `defaults` | `[x, y]` (1D でも 2 要素) |
| `axis_points` | `[[x の点...], [y の点...]]`。0〜1 に正規化。両端 0 と 1 を含む。1D の y は `[0]` |
| `merge_mode` | `Additive` / `Weighted` / `Multiplicative` / `Forced` / `Passthrough` |
| `bindings` | バインドの配列 |

### バインド

| キー | 内容 |
| --- | --- |
| `node` | 対象ノードの uuid |
| `param_name` | 下表 |
| `values` | `values[x][y]` の 2 次元配列。軸の点の数と一致させる |
| `isSet` | `isSet[x][y]` の bool。値を記録した格子点 |
| `interpolate_mode` | `Nearest` / `Linear` / `Stepped` / `Cubic` |

- 読み込み時に `values` と `isSet` の次元が軸の点の数と合わないとエラーになる
- Creator は未記録 (`isSet=false`) の格子点を編集時に補間で埋める (`reInterpolate`) が、**読み込み時には埋め直さない**。exporter は全格子点の値を自分で埋めて `isSet` を全部 true にするのが安全と考える (推測)
- `Linear` は格子のセル内で双線形、`Cubic` は双三次

| `param_name` | 対象 | 値 |
| --- | --- | --- |
| `deform` | Drawable (Part, MeshGroup) | 頂点ごとのずれ `[[dx, dy], ...]`。頂点数と一致。基準の `verts` に足される |
| `transform.t.x/y/z`, `transform.r.x/y/z`, `transform.s.x/y` | 全ノード | float |
| `zSort` | 全ノード | float |
| `opacity`, `tint.r/g/b`, `screenTint.r/g/b`, `emissionStrength`, `alphaThreshold` | Part | float。`opacity` は乗算 (`offsetOpacity *= value`) |
| `gravity`, `length`, `frequency`, `angleDamping`, `lengthDamping`, `outputScale.x/y` | SimplePhysics | float |

## Creator の INP 書き出し

`creator/io/inpexport.d` より。exporter を書くときの参考。

- Part のテクスチャをアトラスに詰め直し、UV を書き換える (既定: 解像度 2048, 余白 16, 倍率 1)
- 無効 (`enabled: false`) のノードを取り除く
- 透かし (watermark) を任意で入れられる
- 一時ファイル (`.swp`) に書いてから置き換える

## 公式サンプル Aka の実測値

[example-models](https://github.com/Inochi2D/example-models) の `Aka.inx` (CC BY 4.0, 作者 seagetch) を上記のスクリプトで分解した。

| 項目 | 値 |
| --- | --- |
| ファイルサイズ | 17.7 MB (うち JSON 1.59 MB) |
| テクスチャ | 76 枚 (TGA) |
| ノード | Part 76, Composite 3, Node 2, SimplePhysics 19 |
| 頂点数 | 合計 3,427 (Part あたり最大 239) |
| 頭の向き | `Head:: Yaw-Pitch` (2D, -1〜1, 軸の点 9 × 3, バインド 114: deform / transform / zSort) |
| その他のパラメータ | `Eye:: Left:: Blink` (0〜1), `Mouth:: Shape` (2D), 物理用の 3 × 3 のものが多数 |
| opacity のバインド | 無し |

- 手で組んだモデルは、頂点数が少ない (Part あたり数百) ので deform のデータも小さい
- パラメータ名の `::` 区切りは Creator のグループ表示の慣習と見られる (推測)

## 生成するときの見積もり (推測)

以下は形式から計算した自分の見積もりで、未検証。

- deform の JSON は、`パラメータの格子点数 × 頂点数 × 2` 個の数値になる。例えば 5 × 5 = 25 点の格子で、33 × 33 = 1,089 頂点のメッシュを 25 枚持つと、25 × 25 × 1,089 × 2 ≈ 136 万個の数値。1 個 8 byte 程度の文字列として **10 MB 超** になる
- テクスチャは SDK が TGA (無圧縮) で書くので大きい。exporter では種類 0 の PNG で書けば小さくできる。Inox2D も種類 0 を PNG として読む (`inox2d/src/formats/inp.rs`)
- 頂点の共有 (同じ基準メッシュを使い回す) で減らす案は [格子補間を Inochi2D で表す案](../ideas/inochi2d-grid-morph-mapping.md)

## 検証ツール: inochi2d-toolkit

[inochi2d-toolkit](https://github.com/yanjingzhaisun/inochi2d-toolkit) (MIT, Python の標準ライブラリのみ, 2026-09 更新) は v0.8 系の INP/INX を扱う第三者のツール。

- `new` / `inspect` / `verify` / `textures` / `doctor` を CLI と MCP サーバーで提供
- `verify` は、書き戻しの往復一致、uuid の一意性、verts と uvs の数、インデックスとテクスチャ ID の範囲、バインド先の存在を検査する
- `from-layers` (レイヤー画像からの生成) と `render` は予定のみ
- exporter の出力を検査する用途に使えそう (推測、未試行)

## 0.9 の INP2 (開発中)

SDK main (4975d24, 2026-10-03) の `tech-docs/inp2.md`, `tech-docs/inp2-puppet.md` より。

- マジック `TRNSRTS2`。**リトルエンディアン**。JSON をやめ、タグ付きのデータノード (32 bit 境界) によるバイナリ
- 節は `INP_SECT` (パペット), `TEX_SECT`, `EXT_SECT`
- 0.9 の SDK は 0.8 の INP も読み、「Inochi2D 0.8's file format is deprecated」と警告して変換する
- 仕様もソースも変更中で、`deform` バインドはソース上コメントアウトされている

## 関連

- [Inochi2D](inochi2d.md)
- [Inochi Session とトラッキング](inochi-session-tracking.md)
- [ブラウザで動かす経路](inochi2d-web-runtimes.md)
- [格子補間を Inochi2D で表す案](../ideas/inochi2d-grid-morph-mapping.md)
