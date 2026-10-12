---
type: Research
title: Live2D Cubism を生成先にできるか
description: 生成したデータから Live2D のモデルを作れるかの調査。Cubism Editor の外部連携 API (5.4 alpha の編集 API) は、パラメータ・キーフォーム・不透明度・描画順・回転デフォーマーの角度と拡大率を JSON で設定できるが、頂点位置・UV・ワープの制御点は設定できない。alpha は 2026-10-18 まで。FREE 版の上限。moc3 を直接書くオープンな実装は未成熟
tags: [live2d, file-format]
timestamp: 2026-10-12T18:30:00+09:00
resource: https://docs.live2d.com/en/cubism-editor-manual/external-application-integration-api/
sources:
  - https://docs.live2d.com/en/cubism-editor-manual/external-application-integration-api/
  - https://docs.live2d.com/en/cubism-editor-manual/external-application-integration/
  - https://cubism.live2d.com/link/manual5_4_alpha_external-api-intergration_en
  - https://www.live2d.com/en/information/cubism-5_4-alpha/
  - https://github.com/Live2D-Garage/CubismExternalAppPluginSamples
  - https://www.live2d.com/en/comparison/
  - https://gitlab.com/explore/projects/topics/Live2D-alternative
  - https://gitlab.com/Chace-Berry/ayatsuri_2d
---

# Live2D Cubism を生成先にできるか

Inochi2D の公式アプリが macOS で動かない問題 ([Inochi2D](inochi2d.md)) を受けて、代替の配布先として Live2D を検討した。
Live2D はモデルの表し方 (パラメータのキーフォームごとに形や不透明度を持つ) が Inochi2D と同じ系統で、
VTuber 向けの環境が最も充実している。ただし配布用の `.moc3` を作れるのは Cubism Editor だけで、形式も公開されていない。
そこで、Editor を外部から操作してモデルを組み立てられるかを調べた。

調査日: 2026-10-12。読んだのは公式マニュアルの外部連携 API のページと 5.4 alpha1 の編集 API マニュアル。Editor は触っていない。

## 結論

- Cubism Editor の外部連携 API (5.4 alpha1 の編集 API) を使えば、パラメータ、キーフォーム、キーフォームごとの不透明度と描画順は JSON で設定できる
- **頂点位置と UV は設定できない**。ワープデフォーマーの制御点も設定できない
- 形を変えられるのは回転デフォーマーの角度と拡大率だけ。位置は設定できない
- そのため、計画の「格子点ごとのメッシュ変形 + クロスフェード」は、この API では作れない。「クロスフェードのみ」なら作れそう (推測、下記)
- 編集 API は 5.4 alpha にしか無い。alpha の公開は 2026-10-18 までで、正式版の時期と、正式版に編集 API が残るかは分からない (2026-10-12 時点)

## 外部連携 API (正式版)

[External API Integration](https://docs.live2d.com/en/cubism-editor-manual/external-application-integration-api/) より。

- Editor が WebSocket のサーバーになり、外部アプリがクライアントとして JSON でやり取りする。既定のポートは 22033
- トークンによる許可制で、ユーザーが設定画面で「Allow」にしたときだけ使える
- 例として挙がっているのは `RegisterPlugin`, `GetCurrentModelUID`, `SetParameterValues` など、パラメータの値の読み書きが中心。頂点・キーフォーム・メッシュの取り込みについての記述は無い
- FREE / PRO の版による制限は書かれていない
- [設定画面のマニュアル](https://docs.live2d.com/en/cubism-editor-manual/external-application-integration/) によると、別の PC からの接続を許す「Allow remote connections」の設定 (セキュリティの警告付き) と、トークンの初期化がある。ここにも版による違いの記述は無い

## 5.4 alpha の公開期間

[5.4 alpha のお知らせ](https://www.live2d.com/en/information/cubism-5_4-alpha/) より。

- 5.4 alpha1 は 2026-07-14 に公開された。alpha1 は 2026-09-14 以降は使えず、続けるには alpha2 を入れる。alpha 全体の公開は 2026-10-18 まで
- alpha は全ユーザーが無料で使える。ただし FREE 版で使える機能は 5.3 までの範囲に限られる、とある。編集 API が FREE 版で使えるかは、この書き方からは判断できない
- alpha の後に仕様を確定して beta に移る。beta と正式版の日付は書かれていない
- 検索結果によると、alpha で作ったデータは alpha 専用で、保証もサポートも無い (お知らせの日本語版の記述とされるが、直接は読んでいない)
- 2026-10-12 時点で、更新履歴の最新の正式版は 5.3.03 (検索結果より)

## 編集 API (5.4 alpha1)

[5.4 alpha1 のマニュアル](https://cubism.live2d.com/link/manual5_4_alpha_external-api-intergration_en) (改訂 2026-07-14, API バージョン 1.1.0) より。

### 制約

- モデリングモードでのみ使える
- 外部連携の設定に新しく「Edit」の許可が加わり、それを有効にする必要がある
- 編集の前後で `EditBegin` / `EditEnd` を呼ぶ。編集中は Editor が操作できなくなり、ユーザーが取り消すと変更は元に戻る。取り消し後は以降の編集 API がエラーを返す
- alpha 版なので、正式版で仕様が変わる可能性がある
- 版 (FREE / PRO) による制限は書かれていない

### API の一覧

| 対象 | API |
| --- | --- |
| 共通 | `GetIsEditApproval`, `EditBegin`, `EditEnd`, `EditSendLog`, `EditSendProgress`, `NotifyUndoCancel` (イベント) |
| パラメータ | `AddParameter`, `EditParameter`, `DeleteParameter`, `AddParameterGroup`, `EditParameterGroup`, `DeleteParameterGroup`, `MoveParameter`, `MoveParameterGroup`, `GetParameterStructure` |
| キー (キーフォーム) | `AddParameterKey`, `DeleteParameterKey`, `MoveParameterKey`, `GetParameterKeys`, `GetObjectsByParameterKeys` |
| パーツ | `AddPart`, `EditPart`, `GetPartStructure`, `GetObject`, `DeleteObject`, `MoveObjectOnPartsPalette` |
| ArtMesh | `EditArtMesh` (データの取得は `GetObject`) |
| 接着 | `EditGlue` |
| デフォーマー | `AddRotationDeformer`, `AddWarpDeformer`, `EditRotationDeformer`, `EditWarpDeformer`, `GetDeformerStructure` |
| 選択 | `GetSelectedObjecs` (原文の綴りのまま), `AddSelectedObjects`, `ClearSelectedObjects` |

### EditArtMesh で設定できるもの

- 必須: `ModelUID`, `Id`
- キーフォームの指定: `Parameters` (`{Id, Value}` の配列) と `IsExactMatch`。これで「どのキーフォームの値を変えるか」を選ぶ
- 設定できる値: `NewId`, `Name`, `ParentId`, `ParentDeformerId`, `ClippingIds`, `IsReverseMask`, `DrawOrder` (0〜1000), `Opacity` (0〜100), `MultiplyColor`, `ScreenColor`, `ColorBlend`, `AlphaBlend`, `IsCulling`, ラベルの色

### ほかの Edit 系で設定できるもの

いずれも `Parameters` + `IsExactMatch` でキーフォームを選び、そのキーフォームの値を変える。

| API | キーフォームごとに設定できる値 |
| --- | --- |
| `EditRotationDeformer` | `Angle`, `BaseAngle`, `Scale`, `Opacity`, `MultiplyColor`, `ScreenColor`。ほかに `ParentId`, `ParentDeformerId`, `Name`, `NewId`, ラベル |
| `EditWarpDeformer` | `Opacity`, 乗算色・スクリーン色。分割数 `WarpDivH/V` (2〜100), `BezierDivH/V` (1〜100) |
| `EditPart` | `IsGrouped`, `IsGuidImage`, `IsOffscreen`, `ClippingIds`, `IsReverseMask`, `DrawOrder` (0〜1000), `Opacity` (0〜100), 色, `ColorBlend`, `AlphaBlend` |
| `EditGlue` | `Intensity` (0〜100) |

- `EditRotationDeformer` に位置の項目は無い。`GetObject` は回転デフォーマーの位置 (`Position`) を返すが、書き換える手段が無い
- `EditWarpDeformer` に制御点の項目は無い。`GetObject` が返すのも外枠 (`Rectangle`) の 4 隅だけ

キーフォームを使わない API:

- `AddRotationDeformer` / `AddWarpDeformer`: `TargetObjectIds` を対象に、親 (`AsParent`) か子 (`AsChild`) として作る。ワープ側は `ConsiderChildKeyforms`, `SnapCenter` も指定できる
- `AddPart`: `DrawOrder`, `Ids`, `IsNested`
- `AddParameterKey`: `ObjectId`, `ParameterId`, `KeyValue`。オブジェクトにパラメータのキーを足す
- `MoveParameterKey`: `FromValue`, `ToValue`, `Strict`, `ForceOverwrite`

### 設定できないもの

- **ArtMesh の頂点位置** (キーフォームごとも、基準形も)。`GetObject` も頂点の数しか返さない
- **UV**
- ワープデフォーマーの制御点 (分割数 `WarpDivH/V`, `BezierDivH/V` は設定できる)
- 回転デフォーマーの位置
- テクスチャの取り込み
- moc3 の書き出し

### 公式サンプル

[Live2D-Garage/CubismExternalAppPluginSamples](https://github.com/Live2D-Garage/CubismExternalAppPluginSamples) (MIT)。

- ブランチ `54alpha` に `01_ParameterControl`, `02_nizimaLIVEBridge`, `03_ParameterComp`, `04_EditSample` がある
- `04_EditSample` は Python (websockets) で、編集 API を使う唯一の例。サンプルモデル (虹色まお) のパラメータグループの名前を変えるだけ
- 流れ: `RegisterPlugin` (トークンをファイルに保存) → ユーザーがダイアログで「許可」と「編集」を有効にする → `GetIsEditApproval` を待つ → `EditBegin` → `GetCurrentModelUID` → `EditParameterGroup` → `EditEnd`
- リクエストは `{"Version": "1.1.0", "Type": "Request", "Method": ..., "Data": ...}` の形

## 今回の仕組みに当てはめると (推測)

以下は API の一覧から考えたもので、未検証。

| 必要なこと | 5.4 の API |
| --- | --- |
| 5×5 のパラメータの格子 | ○ `AddParameter` + `AddParameterKey` |
| 格子点ごとの不透明度 | ○ `EditArtMesh` の `Opacity` を `Parameters` 付きで |
| 格子点ごとの描画順 | ○ `DrawOrder` |
| 格子点ごとのメッシュ変形 | × |
| 絵の取り込み | API には無い。PSD を生成して Editor で取り込む |
| moc3 の書き出し | API には無い。Editor の GUI で書き出す |

- 「クロスフェードのみ」(メッシュ変形なし) なら、次の流れで自動化できそう: 25 レイヤーの PSD を生成 → Editor で取り込み (メッシュは自動生成) → API でパラメータとキーを作り、各 ArtMesh の不透明度をキーフォームごとに設定 → GUI で moc3 を書き出す
- ただし変形なしでは、格子のマスの中間で絵が二重になる (ゴースト)。計画の比較条件「補間: クロスフェードのみ」がこれに当たる
- メッシュ変形まで含めるには、将来の版で頂点を編集する API が追加されるのを待つしかない
- 試すには Cubism Editor 5.4 alpha を入れ、FREE 版で編集 API が使えるかをまず確かめる。alpha は 2026-10-18 までで、作ったデータは alpha 専用とされるので、試せるのは仕組みの確認まで

### AI で自動化できる作業 (推測)

AI が API を呼んで作業する場合に、任せられそうなものと任せられないもの。

- 任せられそう: パラメータとグループを作る、キーを打つ、キーフォームごとの不透明度・描画順・色を設定する、デフォーマーを作って親子関係を組む、回転デフォーマーの角度と拡大率を付ける、名前と ID を整える
- 任せられない: 形を作る作業。メッシュの頂点、ワープの制御点、回転の中心の位置。Live2D のモデリングで時間がかかるのはここ ([変形技術の概観](avatar-deformation-techniques.md) の XY の首振り)
- まとめると「構造と配線は自動化できるが、形づくりは人が GUI でやる」。今回の仕組みでは形づくりこそ自動化したい部分なので、効果は限られる

## FREE 版の上限

[比較表](https://www.live2d.com/en/comparison/) より (2026-10-12 時点)。FREE 版の上限を超えたファイルは保存できない。

| 項目 | FREE 版の上限 |
| --- | --- |
| テクスチャ | 1 枚、2048px まで |
| ArtMesh | 100 |
| パラメータ | 30 (ブレンドシェイプを含む) |
| ブレンドシェイプのパラメータ | 3 |
| デフォーマー | 50 |
| パーツ | 30 |
| 拡張補間 | 30 |

- 商用利用は、一般ユーザーと年商 1,000 万円未満の小規模事業者に限られる
- 比較表には外部連携 API と編集 API の記載は無い
- 1 つのオブジェクトに付けられるキーのパラメータ数は FREE 版 2 / PRO 版 3 という話がコミュニティにある (公式の記述は未確認)

この上限を今回の仕組みに当てはめると (推測):

- 5 × 5 のクロスフェードは ArtMesh 25 枚、パラメータ 2 個で、数の上限には収まる
- テクスチャ 1 枚 2048px に 25 枚の顔を詰めると、1 枚あたり約 400px 四方になる。品質の面で厳しい

## moc3 を直接書くオープンな実装

- [ayatsuri_2d](https://gitlab.com/Chace-Berry/ayatsuri_2d) (GPL-3.0 以降, C / Rust): 「Live2D Cubism の代替、moc3 v3〜v6 に end to end で対応」とうたう。タグに reverse engineering がある
- 2026-09-08 作成、14 コミット、リリース無し (2026-10-12 時点)。読めた範囲では moc3 を書き出せるか、データを外から与えられるかは分からなかった
- 非公式の解析に基づく実装なので、Live2D の規約との関係は別途確認が要る (未調査)

## 未調査

- FREE 版で外部連携 API と編集 API が使えるか (公式の記述が見つからない。実際に試すしかない)
- Live2D の規約で、Editor 以外の手段で作った `.moc3` や、外部 API で組み立てたモデルの配布がどう扱われるか
- 5.4 の beta・正式版の時期と、編集 API に頂点の編集が加わるか

## 関連

- [Inochi2D](inochi2d.md)
- [格子補間を Inochi2D で表す案](../ideas/inochi2d-grid-morph-mapping.md)
