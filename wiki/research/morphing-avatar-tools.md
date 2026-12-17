---
type: Research
title: 角度ごとの絵や 1 枚絵を補間して動かす配信アバターツール
description: 顔トラッキングで動き、角度ごとの絵の補間・切り替えか、1 枚絵のニューラル変形で向きを変える既存ツールの調査 (2026-12-15)。最も近いのは Cartoon Animator の 360 Head (最大 25 の角度点に、パーツごとの変形・差し替え・前後関係を手で設定し、点の間は線形補間)。Adobe Character Animator の Head Turner は角度の絵を切り替えるだけで混ぜない。THA4・WarpTuber・Viggle LIVE は 1 枚絵から毎フレーム生成する。Cartoon Animator の角度点の作り方、THA の層の分け方と 3D モデルからの学習データの作り方、WarpTuber の待機動画に表情を重ねる使い方は詳しく書いた。Simulacra の研究デモは簡素な 3D モデルを入力にキャラ専用の小さなモデルが描く。生成した角度の絵どうしの対応を自動で取って混ぜ、リグ形式で配る配信ツールは見つからなかった
tags: [prior-art, morphing, face-tracking, animation]
timestamp: 2026-12-15T16:41:00+09:00
sources:
  - https://www.reallusion.com/cartoon-animator/2d-face-animation.html
  - https://www.reallusion.com/cartoon-animator/360-head-creator.html
  - https://manual.reallusion.com/Cartoon-Animator/Content/Resources/4.0/03_Actor/Head_Types/Sprite_Switch_for_Angle_Points.htm
  - https://manual.reallusion.com/Cartoon-Animator/Content/Resources/4.0/03_Actor/Head_Types/The_Concepts_of_360_Head.htm
  - https://manual.reallusion.com/Cartoon-Animator/Content/Resources/4.0/03_Actor/Head_Types/4_Angle_Points_Settings_for_360_Head.htm
  - https://manual.reallusion.com/Cartoon-Animator/Content/Resources/4.0/03_Actor/Head_Types/Tranform_Settings_for_Angle_Points.htm
  - https://manual.reallusion.com/Cartoon-Animator/Content/Resources/4.0/03_Actor/Head_Types/Deform_Settings_for_Angle_Points.htm
  - https://manual.reallusion.com/Cartoon-Animator/Content/Resources/4.0/03_Actor/Head_Types/Layer_Order_for_Angle_Points.htm
  - https://manual.reallusion.com/Cartoon-Animator/Content/Resources/4.0/03_Actor/Head_Types/Creating_Additional_Facial_Elements.htm
  - https://manual.reallusion.com/Cartoon-Animator/Content/Resources/4.0/02_Sprite_based_Project/Sprite_Editor_for_G3_and_360_Heads.htm
  - https://manual.reallusion.com/Cartoon_Animator_4/ENU/Pipeline/Content/Resources/4.0/03_Actor/Head_Types/25_Angle_Points_Settings_for_360_Head.htm
  - https://manual.reallusion.com/motion-live-2d/cta/using-obs-to-live-stream-youtube-on-cta.htm
  - https://helpx.adobe.com/adobe-character-animator/desktop/behaviors/learn-more-about-behaviors/body-directly-controlled.html
  - https://www.microsoft.com/en-us/research/publication/performance-driven-hand-drawn-animation/
  - https://pkhungurn.github.io/talking-head-anime-4
  - https://pkhungurn.github.io/talking-head-anime-4/paper/paper-compressed.pdf
  - https://pkhungurn.github.io/talking-head-anime-4/supplementary/index.html
  - https://pkhungurn.github.io/talking-head-anime-4/supplementary/supplementary.pdf
  - https://web.archive.org/web/20220721050319id_/https://pkhungurn.github.io/talking-head-anime-3/full.html
  - https://web.archive.org/web/20220327163627id_/https://pkhungurn.github.io/talking-head-anime-2/full.html
  - https://huggingface.co/AIWarper/WarpTuber/raw/main/README.md
  - https://raw.githubusercontent.com/KwaiVGI/LivePortrait/main/assets/docs/changelog/2024-07-19.md
  - https://raw.githubusercontent.com/KwaiVGI/LivePortrait/main/assets/docs/changelog/2024-08-19.md
  - https://raw.githubusercontent.com/warmshao/FasterLivePortrait/master/README.md
  - https://viggle.ai/blog/how-to-stream-as-anyone-using-viggle-live
---

# 角度ごとの絵や 1 枚絵を補間して動かす配信アバターツール

顔トラッキングで動かせて、頭の向きを「角度ごとの絵の補間」か「1 枚絵の変形」で表すツールを探した。
このプロジェクト (動画生成で角度ごとの絵を作り、2D モーフィングでつなぐ) と同じことをしている既存ツールがあるかを確かめるため。

調査日: 2026-12-15。Web 検索で候補を挙げ、下記の一次資料を読んだ。
Live2D・Inochi2D・PNGTuber・Mesh Avatar Studio・Anime2.5DRig は既存のページで扱っているので、ここでは繰り返さない ([関連](#関連))。

## 早見表

| ツール | 向きの表し方 | 角度ごとの絵 | 角度の間 | 配信への出し方 | 形式 |
| --- | --- | --- | --- | --- | --- |
| Cartoon Animator 360 Head | 角度点ごとのパーツの変形・差し替え | 最大 25 の角度点 (手で設定) | 変形は線形補間、パーツの絵は閾値で切り替え | ウィンドウキャプチャ + 色抜き | 独自 (CTA) |
| Adobe Character Animator Head & Body Turner | 角度ごとのグループを切り替え | 最大 7 (左右の横・斜め、正面、上、下) | 補間しない | (このページでは未確認) | 独自 |
| Buck et al. 2000 (研究) | 注釈付きの手描きの顔を多方向にモーフィング | 表情ごとの絵 | モーフィング | — | — |
| Talking Head Anime 4 (研究 + デモ) | 1 枚絵からニューラルネットが生成 | なし | 連続 | ブラウザのデモ | なし |
| WarpTuber | 1 枚絵を LivePortrait で変形 | なし | 連続 | (このページでは未確認) | なし |
| Viggle LIVE | 1 枚絵からクラウドでリアルタイム生成 | なし | 連続 | 仮想カメラ (OBS など) | なし |
| Simulacra の研究デモ | 簡素な 3D モデルの面の向き・奥行きなどから、キャラ専用の小さなモデルが生成 | なし | 連続 | 未公開 | なし |

## 角度ごとの絵を補間・切り替えするもの

### Cartoon Animator (Reallusion) の 360 Head Creator

- 2D の絵を、最大 360° 回る頭にする機能。Photoshop との往復で角度ごとの絵を編集できる ([360 Head Creator](https://www.reallusion.com/cartoon-animator/360-head-creator.html))
- 角度は**角度点**で指定する
  - 既定は 9 点。隠れた 16 点を足して最大 25 点にできる ([25 Angle Points](https://manual.reallusion.com/Cartoon_Animator_4/ENU/Pipeline/Content/Resources/4.0/03_Actor/Head_Types/25_Angle_Points_Settings_for_360_Head.htm))
  - 各角度点は、パーツの移動・回転・拡大 (Transform)、FFD による変形 (Deform、2x2〜5x5)、パーツの絵の差し替え (Sprite Switch)、前後関係 (Layer Order)、マスクを持つ ([360 Head Creator](https://www.reallusion.com/cartoon-animator/360-head-creator.html))
  - 1 周回る頭は、左右 90° と 180° の角度点を足し、横向き・後ろ向きでは顔のパーツをマスクの外へ出して隠す ([25 Angle Points](https://manual.reallusion.com/Cartoon_Animator_4/ENU/Pipeline/Content/Resources/4.0/03_Actor/Head_Types/25_Angle_Points_Settings_for_360_Head.htm))
- **角度点の間の遷移は線形**。パーツが潰れて立体感を失うときは、間に角度点を足して直す、とマニュアルにある ([25 Angle Points](https://manual.reallusion.com/Cartoon_Animator_4/ENU/Pipeline/Content/Resources/4.0/03_Actor/Head_Types/25_Angle_Points_Settings_for_360_Head.htm))
- 変形だけで形を作れないパーツ (横から見た角など) は、角度点ごとに別の絵へ差し替える。差し替えるタイミングは点線のガイドをドラッグして決める ([Sprite Switch](https://manual.reallusion.com/Cartoon-Animator/Content/Resources/4.0/03_Actor/Head_Types/Sprite_Switch_for_Angle_Points.htm))。混ぜて入れ替える記述はない
- Web カメラか iPhone (TrueDepth) で顔を動かせる ([2D Face Animation](https://www.reallusion.com/cartoon-animator/2d-face-animation.html))
- 配信は、OBS などで Cartoon Animator のウィンドウをキャプチャし、単色の背景を色抜きする手順が公式にある ([OBS で配信](https://manual.reallusion.com/motion-live-2d/cta/using-obs-to-live-stream-youtube-on-cta.htm))
- 解釈
  - 「角度の格子点ごとに絵を持ち、間を補間する」という骨組みはこのプロジェクトと同じ。9 点と 25 点は 3x3 と 5x5 の格子に当たると思われ、このプロジェクトの 5x5 の格子点とも数がそろう (配置は未確認)
  - 違いは、角度点ごとの形を人が FFD とパーツの差し替えで作る所と、角度点の間が線形補間と切り替えだけな所。角度ごとの絵を丸ごと持って、絵どうしの対応で混ぜる仕組みではない
  - 形式は Cartoon Animator 専用で、VTuber 向けの配信ソフトで読み込めるものではない

#### 作成手順とノウハウ (マニュアル)

角度点が持つ状態は 5 つ: Transform, Deform, Sprite Switch, Face Mask, Layer Order ([Concepts](https://manual.reallusion.com/Cartoon-Animator/Content/Resources/4.0/03_Actor/Head_Types/The_Concepts_of_360_Head.htm))。作る順番は次のとおり。

1. **少ない角度点で大枠を作る** (Quick Head Turn Setup, 4 点)。左右上下の最大角度 (0〜90°、方向ごとに変えられる) を決め、パーツの移動・回転・拡大、マスク、前後関係だけを付ける。斜めは崩れやすいので、9 点に進んで直す、とある ([4 Angle Points](https://manual.reallusion.com/Cartoon-Animator/Content/Resources/4.0/03_Actor/Head_Types/4_Angle_Points_Settings_for_360_Head.htm))
2. **Transform でパーツの位置を合わせる**。子の層は親に付いて動く。親だけを動かす操作もある ([Transform](https://manual.reallusion.com/Cartoon-Animator/Content/Resources/4.0/03_Actor/Head_Types/Tranform_Settings_for_Angle_Points.htm))
3. **Deform で形を直す**。先に Perspective (角で遠近・圧縮、辺で傾き) で大きく歪ませ、次に格子 (既定 4x4) の制御点で細かく直す ([Deform](https://manual.reallusion.com/Cartoon-Animator/Content/Resources/4.0/03_Actor/Head_Types/Deform_Settings_for_Angle_Points.htm))
4. **前後関係を角度点ごとに変える**。眼鏡はブリッジ・左の縁・右の縁の 3 層に分けて鼻の子にし、左を向く角度点で右の縁を鼻の下へ移す。入れ替わるタイミングは点線のガイドで決める ([Layer Order](https://manual.reallusion.com/Cartoon-Animator/Content/Resources/4.0/03_Actor/Head_Types/Layer_Order_for_Angle_Points.htm))
5. **変形で作れないパーツだけ絵を差し替える**。片側の横の絵を作れば、反対側は左右反転で使い回せる ([Sprite Switch](https://manual.reallusion.com/Cartoon-Animator/Content/Resources/4.0/03_Actor/Head_Types/Sprite_Switch_for_Angle_Points.htm))。差し替えていない角度点は、中央の絵を参照する ([Sprite Editor](https://manual.reallusion.com/Cartoon-Animator/Content/Resources/4.0/02_Sprite_based_Project/Sprite_Editor_for_G3_and_360_Heads.htm))
6. **潰れる所にだけ中間の角度点を足す** (上の 25 点)

- **顔の輪郭をマスクにする**: 眉・目・口は顔の絵で切り抜き、横を向いて輪郭の外に出た分を隠す。傷・影・眼鏡なども、顔の子の層として足し、マスクと前後関係を決める ([Concepts](https://manual.reallusion.com/Cartoon-Animator/Content/Resources/4.0/03_Actor/Head_Types/The_Concepts_of_360_Head.htm)、[Additional Elements](https://manual.reallusion.com/Cartoon-Animator/Content/Resources/4.0/03_Actor/Head_Types/Creating_Additional_Facial_Elements.htm))
- 解釈
  - 形は連続に補間し、前後関係と絵の差し替えは角度の閾値で切り替える、と**性質で分けている**。閾値はパーツごとに決められる
  - 角度点は均等に増やさず、線形補間で崩れる所にだけ足す。このプロジェクトなら、崩れる所を目で探す代わりに測って決められる

### Adobe Character Animator の Head & Body Turner

- 頭や体を左右に向けると、角度ごとのグループ (正面・斜め・横など) を**切り替える** behavior ([Body (directly controlled)](https://helpx.adobe.com/adobe-character-animator/desktop/behaviors/learn-more-about-behaviors/body-directly-controlled.html))
  - グループに Left Profile / Left Quarter / Frontal / Right Quarter / Right Profile / Upward / Downward のうち 2 つ以上のタグを付ける
  - 用意したグループの数で、切り替わるまでに回す量が変わる。Upward / Downward は正面を向いているときだけ、頭の回転でだけ切り替わる
  - Sensitivity で、斜め・横に切り替わるまでの y 軸回りの回転量を調整する
- 角度の間を補間する記述はない。検索では、Adobe のコミュニティに角度の間を補間する機能の要望が出ていた (未読のため出典に載せない)
- 解釈: 角度の差し替えは PNGTuber と同じく段階的で、角度の間の絵は作らない

### Buck et al., Performance-Driven Hand-Drawn Animation (2000, 研究)

- 注釈を付けた手描きの顔の絵 (表情ごと) を**多方向にモーフィング**して、利用者の表情をまねるアニメーションをリアルタイムに作る。顔を追う部分と描く部分からなる ([Microsoft Research](https://www.microsoft.com/en-us/research/publication/performance-driven-hand-drawn-animation/))
- 手描きのキャラにすると、顔トラッキングの誤差が写実的なアニメーションより目立たない、と要旨にある
- 解釈: 「描いた絵を何枚か用意し、トラッキング値でモーフィングして混ぜる」という考え方の古い例。要旨は表情の絵について述べており、頭の向きの絵を混ぜるかは本文を読んでいない

## 1 枚絵から毎フレーム生成するもの (ニューラル)

[概観のページ](avatar-deformation-techniques.md#ニューラル-1-枚の絵から毎フレーム生成) にある Talking Head Anime 3 と LivePortrait の後継・応用。

### Talking Head Anime 4 (WACV 2025)

- THA3 は 1 枚のアニメ絵と 45 次元の姿勢ベクトルから絵を作るが、Titan RTX 級の GPU でも約 20 FPS だった。THA4 は、THA3 を教師にして**キャラごとに小さな生徒モデル (2 MB 未満)** を蒸留し、512x512 を一般のゲーム用 GPU で 30 FPS 以上で出す ([THA4](https://pkhungurn.github.io/talking-head-anime-4))
- 生徒モデルは、表情を変える face morpher と、顔と胴を回す body rotator の 2 つ。body rotator はワープとアルファブレンドを使って元の絵の細部を保つ
- Web のデモは TensorFlow.js で動き、Web カメラの映像から MediaPipe FaceLandmarker で blendshape を推定する。GeForce 1080 Ti でリアルタイムに動いた、とある

#### 分割 (THA2 → THA3 → THA4)

- **表情と回転を分ける**: 顔の小さな範囲だけを描き直す face morpher と、全体を動かす body rotator に分かれる。入力の 45 次元は表情 39 + 顔と胴の回転 6 ([論文](https://pkhungurn.github.io/talking-head-anime-4/paper/paper-compressed.pdf))
- **表情の中も層で分ける** ([THA2 の記事](https://web.archive.org/web/20220327163627id_/https://pkhungurn.github.io/talking-head-anime-2/full.html))
  - 眉: 切り出す → 眉の下を埋めた顔を作る → 眉だけ変形して重ねる。眉は前髪の上に描かれることもあり、一緒に変形するとぼけたため
  - 虹彩・白目・口: 流れ場でワープし、足りない分を描き足す。虹彩の細部を残すため
  - まぶた: ワープせず描き直す。ワープすると目のまわりの細かい線が引きずられるため
- **回転は 3 つの処理を組み合わせる** ([論文](https://pkhungurn.github.io/talking-head-anime-4/paper/paper-compressed.pdf))
  - ワープ: 見えている所の細部を保つ。隠れていた所は作れない
  - 直接の生成: 隠れていた所をもっともらしく描く。細部は失う
  - アルファで画素ごとに混ぜる
- 生徒モデルは SIREN。face morpher は 128x128 の範囲だけを描き (475 KB)、誤差は動く部品の所を 20 倍に重み付けする。body rotator は約 1.3 MB で、直接の生成 → ワープ → 最終出力の順に重点を移して学習する。学習は V100 4 枚で約 1.5 時間と約 10 時間 ([論文](https://pkhungurn.github.io/talking-head-anime-4/paper/paper-compressed.pdf))

#### 3D モデルとの対応

- 学習データは約 8,000 体の MMD モデルのレンダリング。(元の姿勢の絵, 姿勢ベクトル, 動かした後の絵) の組を 50 万個作る。学習用と評価用でキャラが重ならないように分ける ([THA3 の記事](https://web.archive.org/web/20220721050319id_/https://pkhungurn.github.io/talking-head-anime-3/full.html)、[論文](https://pkhungurn.github.io/talking-head-anime-4/paper/paper-compressed.pdf))
- 姿勢ベクトルの各値を 3D の操作に対応させる。顔の回転は首・頭のボーン、胴は「上半身」「下半身」のボーンを同じ角度で回す ([THA3 の記事](https://web.archive.org/web/20220721050319id_/https://pkhungurn.github.io/talking-head-anime-3/full.html))
- **呼吸**は MMD に専用のボーンが無いので自分で定義した。胸のボーンを前と上へ動かし、両肩と首には逆の移動を入れて、頭と肩が動かないようにする ([THA3 の記事](https://web.archive.org/web/20220721050319id_/https://pkhungurn.github.io/talking-head-anime-3/full.html))
- 3D をそのまま描くとアニメ絵と違う所は、データの側を絵に寄せた
  - 眉: 前髪の上に描く・黒く塗る・輪郭線を付ける、という描き方を足した ([THA2 の記事](https://web.archive.org/web/20220327163627id_/https://pkhungurn.github.io/talking-head-anime-2/full.html))
  - 首の影: 影の計算はせず、首の照明を体と別に決めた (25% は首を暗く、25% は体と同じ、残りは別々に選ぶ) ([THA3 の記事](https://web.archive.org/web/20220721050319id_/https://pkhungurn.github.io/talking-head-anime-3/full.html))
- 長い髪は、頭と一緒に回すと髪と体の切り分けと隠れた所の補完が難しくなり、指が切れるなどした。首より大きく下の頂点には頭の回転を効かせないようにして避けた ([THA3 の記事](https://web.archive.org/web/20220721050319id_/https://pkhungurn.github.io/talking-head-anime-3/full.html))
- 評価には、動かした 3D モデルのレンダリングを正解として使う ([論文](https://pkhungurn.github.io/talking-head-anime-4/paper/paper-compressed.pdf))
- 苦手なもの: 大きな帽子、頭のまわりの細い物 (光輪・飾り) が消える、武器や楽器 ([THA3 の記事](https://web.archive.org/web/20220721050319id_/https://pkhungurn.github.io/talking-head-anime-3/full.html))

- 解釈
  - 部品ごとに「ワープ / 描き直し / 切り出して重ねる」を使い分けるのは、007 で瞳・口・眉を消して描き直しているのと同じ判断。眉を前髪の上に描く層にする点は 007 でも使っている
  - 3D モデルは、学習データだけでなく**角度の間の補間が正しいかを測る正解**にも使える
  - キャラごとに専用のモデルを作ってブラウザで動かす点は、このプロジェクトの「キャラごとに作ってから配る」流れに近い
  - 回せる角度は小さく (THA3 の範囲)、出力は配信ソフトのリグ形式ではない

### WarpTuber

- 静止画か動画を Web カメラで動かす Windows のツール。中身は LivePortrait の高速版 (FasterLivePortrait) で、NVIDIA の GPU を推奨する ([README](https://huggingface.co/AIWarper/WarpTuber/raw/main/README.md))
- 顔の特徴点の検出に頼るので、絵柄の強いアニメ・カートゥーンのキャラや横顔では動かないことがある、と README にある。対策として動物用のモード (`--animal`) や、絵を写実寄りにする方法が挙げられている
- ほかに、顔が大きく写るように切り抜く、目・鼻・口のコントラストを上げる、という対策もある

#### 待機の動画に表情を重ねる

- `camera_image.bat` は静止画を、`camera_video.bat` は前もって作ったループ動画 (`main.mp4`) を元にして、利用者の表情を重ねる。動画はループし、照明が一定で、512x512 以上がよい、とある ([README](https://huggingface.co/AIWarper/WarpTuber/raw/main/README.md))
- 元になる LivePortrait には、動画を元の絵にするモードと、動かす範囲を表情・頭の向き・口・目から選ぶ設定 (`animation_region`) がある ([2024-07-19](https://raw.githubusercontent.com/KwaiVGI/LivePortrait/main/assets/docs/changelog/2024-07-19.md)、[2024-08-19](https://raw.githubusercontent.com/KwaiVGI/LivePortrait/main/assets/docs/changelog/2024-08-19.md))
  - 既定は相対の動き: 駆動動画の最初のフレームからのずれを、元の動画のフレームの動きに足す
  - FasterLivePortrait は、元が動画のときは口だけを動かすことを勧めている ([README](https://raw.githubusercontent.com/warmshao/FasterLivePortrait/master/README.md))
- 使う InsightFace の検出モデルは非商用の研究用に限られ、商用では差し替えが要る、と README にある
- README は待機動画の作り方 (どのモデルで作るか) には触れていない
- 解釈: 髪・体の動きは前もって生成した動画に任せ、リアルタイムでは顔の小さな動きだけを足す分担。重い生成を配信の前に済ませる点がこのプロジェクトに合う

### Viggle LIVE

- 1 枚のキャラ画像と Web カメラで、表情と全身の動きをリアルタイムに生成するクラウドのサービス。リギングも 3D モデルも要らない ([Viggle LIVE](https://viggle.ai/blog/how-to-stream-as-anyone-using-viggle-live))
- OBS などの仮想カメラ経由で配信に出せる。Zoom などの通話にも使える
- 無料プランは短いセッションに限られ、Pro Plus で 6 時間以上の配信、Max でセッションの上限なし
- 解釈: 利用者の手元に GPU は要らないが、配信中ずっと外部のサービスに依存し、月額がかかる

### Simulacra の研究デモ (2026-12-13)

- 簡素な 3D モデルを動かすと、そのキャラだけを描くよう学習した 8.17M パラメータのモデルが、3D モデルの面の向きや奥行きなどから毎フレーム絵を描く。ツールとしては公開されていない
- 詳細と関連手法は [簡素な 3D モデルを入力に、キャラ専用の小さなモデルが絵を描く方式](proxy-driven-neural-rendering.md)

## このプロジェクトとの関係 (解釈)

- 調べた範囲では、**角度ごとの絵を丸ごと生成し、絵どうしの対応を自動で取って混ぜ、配信ソフトのリグ形式で配る**ツールは見つからなかった
- 「角度の格子点ごとに状態を持ち、間を補間する」構造は Cartoon Animator の 360 Head に先例がある。ただし角度点ごとの形は人がパーツ単位で作り、点の間は線形補間と差し替えになる。このプロジェクトが自動化しようとしている部分 (角度ごとの絵と、その間の対応) は、そこでは手作業
- 1 枚絵のニューラル方式 (THA4, WarpTuber, Viggle LIVE) は作る手間がほぼないが、GPU かクラウドが要り、アニメ絵では崩れることがある。回せる角度も、このプロジェクトが動画生成で得ている範囲 (yaw は 1 周の回転動画から、pitch は ±20° の段まで) より小さいか、未確認
- 差別化できる点は、(1) 角度の絵が描き手の作業なしで手に入る、(2) 実行時に GPU やネットワークが要らない、(3) Inochi2D など既存の形式で配れる、の 3 つ

- 試す案は [配信アバターツールの手法を 007 に取り入れる案](../ideas/borrow-from-avatar-tools.md) にまとめた

## 未確認

- Cartoon Animator の 25 点の配置が 5x5 の格子か。角度の範囲は、4 点の設定では方向ごとに 0〜90°、1 周回る頭では 90° と 180° の点を足す、とマニュアルで確かめた (2026-12-15)
- Adobe Character Animator の配信の出し方 (NDI など)
- EasyVtuber (THA2/THA3 を使う Web カメラ用のツール) は、検索で名前が出たがリポジトリを読めていない
- Toon Boom Harmony の Master Controller など、配信向けでないアニメ制作ツールの角度ブレンド

## 関連

- [配信アバターツールの手法を 007 に取り入れる案](../ideas/borrow-from-avatar-tools.md)
- [アバターの動かし方と画像変形技術の概観](avatar-deformation-techniques.md)
- [2.5D カートゥーンモデル](2.5d-cartoon-models.md)
- [PNGTuber アプリ](pngtuber.md)
- [Mesh Avatar Studio](mesh-avatar-studio.md)
- [Anime2.5DRig](anime-2.5d-rig.md)
- [ブラウザで 2D アバターを動かす形式とランタイム](web-avatar-runtimes.md)
- [簡素な 3D モデルを入力に、キャラ専用の小さなモデルが絵を描く方式](proxy-driven-neural-rendering.md)
- [あいびぃ氏の事例](2d-avatar-ivy432hz.md)
