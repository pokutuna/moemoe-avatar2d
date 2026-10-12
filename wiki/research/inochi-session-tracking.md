---
type: Research
title: Inochi Session とトラッキングの割り当て
description: Inochi Session がトラッカー (VTube Studio, OpenSeeFace など) の値をモデルのパラメータへ割り当てる仕組み。Ratio / Expression の 2 方式、入力の名前、割り当てを INP の拡張領域に保存して配布できること、名前による自動割り当てが無いこと、既知の不具合
tags: [inochi2d, face-tracking]
timestamp: 2026-10-12T16:00:00+09:00
resource: https://github.com/Inochi2D/inochi-session
sources:
  - https://github.com/Inochi2D/inochi-session/tree/v0.8.7
  - https://github.com/Inochi2D/inochi-session/blob/v0.8.7/source/session/tracking/package.d
  - https://github.com/Inochi2D/inochi-session/blob/v0.8.7/source/session/tracking/expr.d
  - https://github.com/Inochi2D/inochi-session/blob/v0.8.7/source/session/scene/package.d
  - https://github.com/Inochi2D/inochi-session/commits/v0_8
  - https://github.com/Inochi2D/facetrack-d
  - https://github.com/Inochi2D/facetrack-d/blob/main/source/ft/adaptors/vtsproto.d
  - https://github.com/Inochi2D/facetrack-d/blob/main/source/ft/data.d
  - https://github.com/Inochi2D/inochi-session/issues/48
  - https://github.com/Inochi2D/inochi-session/issues/62
  - https://github.com/Inochi2D/inochi-session/issues/64
  - https://github.com/Inochi2D/inochi2d-docs
---

# Inochi Session とトラッキングの割り当て

Inochi Session は Inochi2D のモデルを読み込み、フェイストラッキングの値でパラメータを動かす配信用アプリ。
トラッキングの受信は facetrack-d ライブラリが行う。
このプロジェクトでは「生成したモデルを Session で開いて、そのまま顔の動きに追従させる」ための割り当てを、
モデルにどう持たせるかが要点になる。

調査日: 2026-10-12。Session v0.8.7 と facetrack-d (a984843, 2024-12-20) のソースを読んだ。
公式ドキュメントの Session の項は「大規模な作り直しを予定しているため簡素」としか書いておらず、仕様はソースから読むしかない。

## 全体の流れ

1. 「仮想空間」(virtual space) にトラッカーの受信元 (adaptor) を登録する
2. モデルを読み込むと、パラメータごとに「トラッキングの割り当て」(binding) を設定する
3. 毎フレーム、受信した値 (ブレンドシェイプとボーン) を割り当てに従ってパラメータ値に変換する
4. トラッキングが途切れると、パラメータは既定値へ減衰しながら戻る

## 受信元 (facetrack-d の adaptor)

| adaptor | 備考 |
| --- | --- |
| VTube Studio (iPhone / Android アプリ) | UDP 21412。設定は `phoneIP`, `appName`, `pollingFactor` |
| OpenSeeFace | PC の Web カメラ |
| VMC Receiver | VMC プロトコル |
| Phiz OSC Receiver | |
| iFacialMocap, Facemotion3D | iPhone |
| LiveLinkFace / MeFaMo | |
| (任意ビルド) Phiz, WebHook, JINS MEME | |

## 入力の名前

受信した値は、ブレンドシェイプ (名前付きの float) とボーン (位置と回転) として届く。

- VTube Studio の adaptor はボーン `Head` (回転は度、位置) と、受信した生のブレンドシェイプをそのまま出す
- 加えて facetrack-d が正規化した名前 (`ft` 接頭辞) を出す (`ft/data.d`):
  - 目: `ftEyeBlinkLeft`, `ftEyeBlinkRight`, `ftEyeXLeft`, `ftEyeYLeft`, `ftEyeXRight`, `ftEyeYRight`, `ftEyeSquintLeft/Right`, `ftEyeWidenLeft/Right`
  - 口: `ftMouthOpen` (= `jawOpen`), `ftMouthX`, `ftMouthEmotion`
  - 母音: `ftA`, `ftI`, `ftU`, `ftE`, `ftO`
- ARKit 風の名前 (`EyeBlinkLeft`, `JawOpen` など) と VRM 風の名前 (`A`, `I`, `U`, `E`, `O`, `BLINK_L` など) も定義されている
- adaptor によって出る名前は違う。どのトラッカーでも動く割り当てにするには `ft` の名前に寄せるのがよさそう (推測)

## 割り当ての種類

`session/tracking/package.d` より。1 つの割り当ては、パラメータ 1 個の 1 軸 (`axis`: 0 = X, 1 = Y) を動かす。2D パラメータの頭の向きなら、X (yaw) と Y (pitch) に別々の割り当てを作る。

### Ratio (比率)

入力の種類 (`sourceType`) と名前 (`sourceName`) で 1 つの値を選び、範囲を写す。

- 入力の種類: `Blendshape`, `BonePosX/Y/Z`, `BoneRotRoll`, `BoneRotPitch`, `BoneRotYaw` (回転は度)
- `inRange` で入力を 0〜1 に写して切り詰め、`inverse` なら反転し、`dampenLevel` (0〜10) で平滑化し、`outRange` (パラメータの単位) へ写す

### Expression (式)

Lua の式で値を計算する (`session/tracking/expr.d`)。

- 結果は 0〜1 の正規化値として扱われ、パラメータの範囲に写される (`param.unmapAxis`)
- 使える関数: `BLEND("名前")`, `BONE_X/Y/Z("名前")`, `ROLL/PITCH/YAW("名前")`, `time()`, `sin`, `cos`, `tan`, `sinh`, `cosh`, `tanh`, `psin`/`pcos`/`ptan` (0〜1 に写したもの), `usin`/`ucos`/`utan`, `abs`, `sqrt`, `floor`, `ceil`, `round`, `min`, `max`, `clamp`, `lerp`
- 複数の入力を組み合わせたいとき (例: まばたきと目の細め) に使える

### External

外部から値を流し込む種類。内容は確認していない。

## 割り当てはモデルに保存できる

`session/scene/package.d` より。

- Session はモデルを保存するとき、割り当てを INP の拡張領域 (EXT_SECT) に JSON で書く。キーは `com.inochi2d.inochi-session.bindings`
- アニメーションの設定は `com.inochi2d.inochi-session.animations`
- 読み込み時にこのキーがあれば、その割り当てを使う
- 保存される 1 件の JSON:
  - 共通: `name`, `sourceName`, `sourceDisplayName`, `sourceType`, `bindingType` (`RatioBinding` / `ExpressionBinding` / `External`), `param` (パラメータの uuid), `axis`, `dampenLevel`
  - Ratio: `inverse`, `inRange` ([min, max]), `outRange` ([min, max])
  - Expression: `expression` (式の文字列)
- **exporter が最初からこの拡張を INP に書いておけば、利用者は割り当てを設定せずに Session で動かせる** (推測。保存形式を読んだ結果からの推論で、実機では未確認)

INP 容器の拡張領域の書き方は [INP ファイル形式](inochi2d-inp-format.md)。

## 名前による自動割り当ては無い

- 拡張が無いモデルを読むと、Session は `genBindings` で割り当てを生成する
- 生成されるのは、物理で動かされていないパラメータごとの「入力が空の Ratio」だけ。パラメータ名や入力名から自動で対応を推測する処理は無い
- そのため、拡張を書かないモデルは利用者が全パラメータの入力を手で選ぶ必要がある

## 開発状況

- 正式版は v0.8.7 (2024-09-19) が最新
- `v0_8` ブランチはタグより 14 コミット進んでいる (2025-08「0.8 retooling」、2025-11「Add WIP Inochi2D Renderer」など)。0.9 に向けた作り直しの途中と見られる (推測)
- Session が macOS 15.3 以降で起動するかは未確認。Creator は起動しない ([Inochi2D](inochi2d.md))

## 既知の不具合

いずれも 2026-10-12 時点で open。

- 仮想空間に受信元を 2 つ登録し、上の受信元が動いていないと、Ratio の割り当てが下の受信元のブレンドシェイプを読まない。Expression の `BLEND()` は読める ([#48](https://github.com/Inochi2D/inochi-session/issues/48))
- Expression の入力欄が「??」と表示され、各欄をクリックしないと編集が保存されないことがある ([#62](https://github.com/Inochi2D/inochi-session/issues/62))
- VMC のボーンの値が 0 になる ([#64](https://github.com/Inochi2D/inochi-session/issues/64))

`INITIAL_PLAN.md` の「ratio のバグ」は #48 を指すと見られる。受信元が 1 つなら影響しない。
割り当てを Expression (`BLEND("ftEyeBlinkLeft")` など) で書けば回避できる (推測、未確認)。

## 関連

- [Inochi2D](inochi2d.md)
- [INP ファイル形式](inochi2d-inp-format.md)
- [ブラウザで動かす経路](inochi2d-web-runtimes.md)
