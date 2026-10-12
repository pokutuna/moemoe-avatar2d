---
type: Research
title: Anime2.5DRig
description: パーツ分けした PSD (See-through の出力をそのまま含む) をブラウザに入れるだけで自動でリグを組み、まばたき・口パク・髪の物理・視差の首振りで動かす 2.5D アバターツール (MIT)。WebGL1 のメッシュ変形、MediaPipe FaceMesh の追従、OBS への透過出力まで持つ。首振りはレイヤーの奥行きによる数十 px の平行移動とシアーだけで、新しい角度の絵は持たない。このプロジェクトとの比較
tags: [prior-art, mesh-deformation, web-runtime, face-tracking]
timestamp: 2026-10-13T00:30:00+09:00
resource: https://github.com/852wa/Anime2.5DRig
sources:
  - https://github.com/852wa/Anime2.5DRig
  - https://github.com/852wa/Anime2.5DRig/blob/main/IMPROVEMENTS.md
  - https://github.com/852wa/Anime2.5DRig/blob/main/lib/rigger.js
  - https://github.com/852wa/Anime2.5DRig/blob/main/lib/app.js
  - https://github.com/852wa/Anime2.5DRig/blob/main/lib/renderer.js
  - https://github.com/852wa/Anime2.5DRig/blob/main/lib/face-features.js
  - https://github.com/852wa/Anime2.5DRig/blob/main/lib/runtime.js
---

# Anime2.5DRig

パーツ分けした PSD をブラウザにドロップするだけで、リグが自動で組まれて動き出す 2.5D アバターツール。
[See-through](see-through-layer-decomposition.md) の README で、出力 PSD を使うツールとして紹介されている。
「1 枚の絵 → See-through → 自動リグ → ブラウザで顔追従 → OBS」という経路が、ほぼ揃っている。

調査日: 2026-10-13。README、改善履歴 (IMPROVEMENTS.md)、自動リグ・描画・顔特徴量のコードを読んだ。動かしていない。

## 概要

- 作者 852wa。**MIT**。同梱の ag-psd (PSD の読み込み) も MIT、MediaPipe FaceMesh は Apache-2.0 ([README](https://github.com/852wa/Anime2.5DRig))
- 2026-07-04 作成、v2.0 は 2026-09-23。2026-10-13 時点で約 240 スター (GitHub API)
- デモ: https://852wa.github.io/Anime2.5DRig/ 。インストール不要で、PSD はブラウザ内だけで処理し、外部にアップロードしない
- 1 枚絵の分解はしない。See-through の公式デモなどで分けた PSD を入れる前提 ([README](https://github.com/852wa/Anime2.5DRig))
- 構成: 素の JavaScript (ビルド無し)。`lib/rigger.js` (自動リグ)、`lib/renderer.js` (WebGL1)、`lib/face-features.js` (顔の点 → 表情の値)、`obs_server.py` (OBS への中継)。Node・Python・ブラウザのテストと GitHub Actions がある

## 入力: レイヤー名の規約

[rigger.js](https://github.com/852wa/Anime2.5DRig/blob/main/lib/rigger.js) より。

- レイヤー名を正規化 (NFKC、小文字、空白・`_`・`-` の除去、「のコピー」の除去) し、日英の別名から役割に振り分ける。例: `前髪` / `bangs` / `fringe` → front hair、`瞳` / `iris` → irides
- **See-through の出力名をそのまま受け付ける**。`mouth` は開き口として扱う。`hair` は描画順が face より上なら前髪、下なら後ろ髪にする
- 役割は約 30 種。See-through の 23 種に加え、`eye_close` (閉じ目)、`mouth_close` (閉じ口)、`side hair`、`ahoge`、`facedetail` (頬染め) がある
- 必須は `face` だけ。無ければキャンバス中央を顔とみなす
- 規約に無い名前のレイヤーも読み込み、位置から頭か体かを推定して追従させる
- `front hair_1`, `front hair_2` のように連番を付けると、別々の房のグループとして物理演算する
- 制限: RGB・8bit、128 MB 以下、2,400 万画素以下、レイヤー 1,000 枚まで。グループ合成・描画モード・マスクは再現しない。キャンバスは正方形推奨 (768〜2048 で確認) ([README](https://github.com/852wa/Anime2.5DRig))

## 自動リグの中身

[rigger.js](https://github.com/852wa/Anime2.5DRig/blob/main/lib/rigger.js) より。全て画素の処理で、学習モデルは使わない。

- **ノイズ除去**: アルファ値の連結成分のうち 40 px 未満を消す。See-through の出力に出る薄いゴミへの対策
- **左右の分離**: 白目・瞳・まつ毛・眉・閉じ目を、連結成分の重心が顔の中心より左か右かで分ける
- **アンカー**: 顔 (bbox と重心)、左右の目 (白目の bbox、瞳の重心、閉じる高さ)、口、首の支点 (首の高さの 85 % の位置)。顔の幅 / 333 を全体の大きさの係数にする。ずれたら手で直せる (アンカー編集モード)
- **房の検出**: 髪のレイヤーの各列で下端の位置を取り、幅 41 px で平滑化し、山 (毛先) を探す。1 レイヤー最大 6 房。耳飾り・尻尾も同じ方法で振り子を 1〜4 個置く
- **閉じ目・閉じ口の自動生成**: 無ければ汎用の絵 (`eye_close.psd` / `mouth_close.psd` か内蔵データ) を目・口の幅に合わせて縮め、まつ毛や口の平均色に塗り替えて置く
- **奥行き**: 役割ごとの固定値。後ろ髪 0.55、顔 1.00、目まわり 1.06〜1.14、鼻 1.15、横髪 1.22、前髪 1.28、アホ毛 1.30 など。レイヤーごとに画面で変えられる

## 動かし方

[app.js](https://github.com/852wa/Anime2.5DRig/blob/main/lib/app.js) と [renderer.js](https://github.com/852wa/Anime2.5DRig/blob/main/lib/renderer.js) より。

- 各レイヤーを格子メッシュ (髪など物理ありは 30 px、他は 42 px 程度。768 px 基準で拡大) にし、頂点を CPU で動かして WebGL1 で描く
- **首振り**: 頭のレイヤーの頂点を、首の支点まわりの回転 (roll) のあと、次のように平行移動させる (`angleX`, `angleY` は -1〜1、`FS` は顔の大きさの係数、`d` は奥行き)
  - 横: `FS * angleX * (14 + 40 * (d - 1))` に、支点からの高さに比例したシアーを足す
  - 縦: `FS * angleY * (9 + 30 * (d - 1))` に、顔の中心からの距離に比例した伸縮を足す
  - 顔の幅 333 px のとき、`angleX = 1` で顔は 14 px、前髪は約 25 px 動き、後ろ髪は逆向きに約 4 px 動く。体は頭の 16 % だけ追従する
- **目**: まぶたを閉じる高さに向かって縦に縮める。瞳は閉じかけまで丸いまま。閉じ目のレイヤーとクロスフェード。瞳は白目の形を描いたマスクのテクスチャで切り抜く (描画順に左右されない)
- **口**: 開き口を縦に伸縮し、口角を上下させ、顔の下側を少し下げる。閉じ口とクロスフェード
- **髪の物理**: 房ごとに硬いばねと柔らかいばねの 2 つを持ち、根元は硬く毛先ほど柔らかく混ぜる。風、体の傾きへの遅れた追従
- ほかに呼吸、胸の揺れ、腕の上下、前髪を 3 ブロックに分けた操作、表情プリセット 7 種

## 顔追従と配信

[face-features.js](https://github.com/852wa/Anime2.5DRig/blob/main/lib/face-features.js) と [README](https://github.com/852wa/Anime2.5DRig) より。

- MediaPipe FaceMesh (0.4.1633559619) を同梱し、オフラインで動く。カメラは https か localhost が必要
- 頭の向きは回転行列ではなく、顔の点の比から近似する。yaw は「鼻の x − 両頬の中点の x」を顔の幅で割った値、pitch は鼻の高さの比。正面を記録した値との差に 3 倍程度を掛けて -1〜1 に切る
- 左右別のまばたき (ウインク)、視線、口の開き、眉、笑顔 (口の形)。One Euro フィルタでぶれを抑える
- マイクの音量での口パク (感度・ノイズゲート)
- OBS: `obs_server.py` を立て、ブラウザソースに `http://127.0.0.1:8000/?obs=1` を指定する。編集画面のモデル・設定・追跡値・マイク音量が OBS 側へ中継され、背景は透過になる。中継は同じ PC の中だけ
- 書き出し: 透過 PNG、透過 WebM (MP4 は透過しない)

## 作者が書いている限界

[README](https://github.com/852wa/Anime2.5DRig) より。

- See-through の出力をそのまま使うと、首と胴体の前後関係が解けず、動かすと境目が破綻することがある。首を胴体のレイヤーに統合した方が成功しやすい
- 口は差分の切り替えと変形による簡易表現
- 奥行きの初期値は名前で決まる
- 今後の案: モーションのタイムライン、プロジェクト一式の保存、MediaPipe Tasks のブレンドシェイプによる細かい表情追跡 ([IMPROVEMENTS.md](https://github.com/852wa/Anime2.5DRig/blob/main/IMPROVEMENTS.md))

## このプロジェクトとの比較 (解釈)

以下は読んだ内容からの解釈で、未検証。

| | Anime2.5DRig | このプロジェクト |
| --- | --- | --- |
| 入力 | パーツ分けした PSD (See-through で作れる) | イラスト 1 枚 |
| 首振り | レイヤーごとの奥行きで平行移動 + シアー (顔の幅の数 %) | 生成した角度ごとの絵を補間 |
| 見えていない面 | 出ない | 生成した絵に描かれていれば出る |
| リグ | 名前の規約と画素処理で自動 | 対応点 (流れ場) から自動の計画 |
| 目・口 | 差分のクロスフェード + 変形。差分が無ければ汎用の絵 | 計画では動画生成で作る |
| 実行 | ブラウザ (WebGL1)、OBS へ透過出力 | 計画では Inochi2D、または自前の Web ランタイム |

- **比較の基準 (下限) になる**: 首振りは顔の幅の数 % の視差だけなので、横顔に近い角度は出ない。このプロジェクトが「角度ごとの絵」で上回れるかを見る相手として、See-through の出力を入れるだけで用意できる
- **流用できそうな部品**: MIT なので、目・口のクロスフェードと瞳の切り抜き、房の検出と 2 段のばね、MediaPipe の値の正規化と正面の記録、OBS への中継は参考にも流用にもできる。[髪の揺れの案](../ideas/hair-sway-physics.md) と [顔のパーツを層に分ける案](../ideas/face-parts-layering.md) に近い
- **組み合わせ**: 格子点の絵ごとに See-through で層を作り、この方式の小さな変形 (まばたき・口・髪の揺れ) を載せ、角度の間は格子で混ぜる、という分担がありうる。ただし層の分け方が格子点ごとに揃うかは未確認 ([See-through を試す](../ideas/try-see-through.md))
- 頭の向きを顔の点の比で近似しているので、大きな角度では値が線形にならない見込み。格子の補間に使うなら、回転行列から角度を出す方式 ([Mesh Avatar Studio](mesh-avatar-studio.md) はこちら) の方が向く
- [Mesh Avatar Studio](mesh-avatar-studio.md) とは狙いが近い。違いは、あちらはエージェントが座標を読んでリグを置き 1 枚の絵を変形する、こちらは PSD の層と名前の規約から機械的に組む点

## 関連

- [See-through (層分解)](see-through-layer-decomposition.md)
- [See-through を試す](../ideas/try-see-through.md)
- [Mesh Avatar Studio](mesh-avatar-studio.md)
- [PNGTuber](pngtuber.md)
- [2.5D カートゥーンモデル](2.5d-cartoon-models.md)
- [Web で動くアバターのランタイム](web-avatar-runtimes.md)
