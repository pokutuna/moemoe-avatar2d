# 011 shape keys / drawing keys

Cartoon Animator の角度づくりのノウハウのうち、うちの作成フロー (回転動画 → キーの絵 → 共有メッシュ → モーフィング) に取り入れられるものを探す実験。Cartoon Animator の再現はしない。

試した考え方は 2 つ。

| Cartoon Animator のやり方 | ここで試したこと |
| --- | --- |
| 形は角度点の間を連続に補間し、絵の差し替え (Sprite Switch) は変形で作れない所だけに使う | キーを「形 (メッシュの頂点)」と「絵 (テクスチャ)」に分け、それぞれ何枚要るかを別々に測る |
| 眼鏡をブリッジと左右の枠に分け、部品ごとに変形する | 眼鏡の枠を、キーごとの絵から「閉じた曲線の値」に変える |

材料は `experiments/009-dense-flow/out/orbit-keys-yaw-shared6/bundle` (101 キー、全キーで 1 つのメッシュを共有)。この 2 つでは新しい生成はしていない。

途中で、上下に動かすと耳とつるの付け根が崩れることが分かり、見上げ 10° の段の絵を生成し直す試作を足した (試作 1: 左だけ、試作 2: 左右)。試作 3 で左右の端の崩れを直し、試作 4 で残りの上下の段も作り直した。

## 結果

- **絵は 101 枚のうち 36 枚で足りた。形はほぼ全部要る**。形の線形補間のずれを 4px (p95) に収めるには 93 キー要る。絵は、形さえ正しければ離れたキーから寄せて作れる
- **残すキーは等間隔より、崩れる所に寄せるほうがよい**。同じ 36 枚で、ビューアの描画の「合わない線」が 600 画素を超えた向きは、選んだ組で 0、等間隔で 9 (101 方向中)
- **絵が要るのは横向きの端の近く**。耳、奥側の頬の輪郭、こめかみの髪の線が、現れたり隠れたりする所
- **眼鏡の枠の欠けは、枠を値にすると消える**。横向きの奥側まで、全キーで閉じた枠になった。値は枠 1 つに 5 個で、1 段 (pitch) に 7 角度持てば、間のずれは最大 2.0〜6.2px
- **枠はメッシュで寄せず、間の値から直接描くほうがよい**。描き直した枠の絵をメッシュで寄せて混ぜると、奥側がにじむ。値から描くとにじまない。007 のビューアに入れ、動く状態でも同じ結果になった
- **眼鏡の乱れは前後関係の問題ではなかった**。元の動画でも奥の枠は顔の輪郭の外へ出ている。乱れて見えるのは、「元の絵 − 眼鏡なしの絵」で切った層が、瞳・輪郭・髪と重なる所で欠けるため
- **上下の動きでの耳の崩れは、段の間で耳の描かれ方をそろえると消える**。見上げ 0° のフレームを設定画にして左右の横向きの絵を描かせ、そこから回した。まず見上げ 10° の段で確かめ (「見上げの段を、設定画から描いた左右の絵で作り直す」)、見上げ 20° と見下ろしの段でも同じ結果になった (「上下の残りの段も、設定画から描いた左右の絵で作り直す」)。動きの跳びは減っていない
- **左右 50〜60° の崩れは、奥の目の取りこぼしと、写像のつなぎ間違いが原因だった**。絵を作り直さずに、ほぼ直った。右を向いて見下ろす端に残った灰色の筋は、見下ろしの段の絵を作り直すと消えた (「左右の端の目・眼鏡・髪の線を直す」)
- 予想と違ったこと: 眼鏡を値にしても、要る絵の数は減らなかった (眼鏡込みで 33 枚、土台だけで 36 枚)。絵の数を決めているのは眼鏡ではなく、耳や輪郭

比べた絵:

- `media/pick-vs-uniform.jpg`: ビューアの描画。左から、絵を全部残した束、選んだ 36 枚、等間隔の 36 枚。赤は足りない線、青は余分な線。差の大きい 5 方向
- `media/glasses-between.jpg`: キーの間の眼鏡。左から、元の層、描き直した層をメッシュで寄せたもの、値から直接描いたもの
- `media/rims-in-viewer.jpg`: 007 のビューアの描画。左から、今までの束、枠の絵を描き直してメッシュで寄せた束 (`out/glasses`)、値から描く束 (`out/rims`)
- `media/rims-fit.jpg`: 当てはめた曲線 (赤) を、101 キーの元の絵に重ねた一覧

## 作成フローに取り入れるなら

1. 動画のフレームは今までどおり細かく取り、対応点と形に使う
2. `measure.py` と `pick_keys.py` で、絵として残すキーを選ぶ。土台の手直し (部品の消し跡など) と、Inochi2D に入れる Part は、選んだキーだけでよくなる見込み
3. 眼鏡の枠は、目・口・眉と同じ「値で描く部品」にする。007 のビューアに入れた (下の「ビューアで枠を値から描く」)

取り入れないもの: 角度の閾値での前後関係の切り替え。このキャラの眼鏡では原因ではなかった。

## 測り方

キー j を抜き、同じ段の残したキー a, b から作り直して、2 つの誤差を別々に測る。

- **形**: a と b の頂点を実測の yaw で線形に混ぜた位置と、j の頂点とのずれ。j の線の上で測り、95 パーセンタイルを使う
- **絵**: 形は j のものを使い、a と b の絵だけをそこへ寄せ、ビューアと同じ式で混ぜる。3px 以内に相手の無い線の画素を数える (足りない線と余分な線の多いほう)。j の線は全部で 7 万画素ほど

残す組は、抜いたキーの誤差の最大が一番小さくなるように動的計画法で選ぶ (両端は必ず残す)。上限は形 4px、絵 900 画素。

| 段 (pitch) | 全部 | 形 | 絵 (土台だけ) | 残した絵の yaw (動画での名目の角度) |
| --- | --- | --- | --- | --- |
| -20 | 19 | 19 | 4 | -45, -25, 20, 45 |
| -10 | 19 | 17 | 6 | -45, -30, -15, 5, 35, 45 |
| 0 | 25 | 20 | 11 | -60, -55, -50, -45, -30, 0, 25, 45, 50, 55, 60 |
| 10 | 19 | 18 | 6 | -45, -35, -20, 5, 25, 45 |
| 20 | 19 | 19 | 9 | -45, -40, -25, -10, 10, 30, 35, 40, 45 |

等間隔に残して同じ上限に収めるには、絵が 73 枚要る。

ビューアでの確認 (`view.py`、101 キーの向き。基準は、眼鏡を描き直して絵を全部残した束):

| 束 | 合わない線の平均 | 最大 | 300 画素超 | 600 画素超 |
| --- | --- | --- | --- | --- |
| 選んだ 36 枚 | 108 | 488 | 5 方向 | 0 方向 |
| 等間隔の 36 枚 | 177 | 1690 | 20 方向 | 9 方向 |

## 眼鏡の枠を値にする

`glasses.py` は、左右の枠をそれぞれ角の丸い楕円とし、同じ段の全キーをつなげて一度に当てはめる。キーの間の動きを滑らかにする項を入れてあり、欠けの多い横向きは隣のキーからの流れで決まる。1 枚ずつ当てはめると、名目 30°・55°・60° のキーで枠が大きく外れた。

間の値を線形に補ったときの、曲線のずれの最大 (px):

| 段 | 3 角度 | 5 角度 | 7 角度 | 9 角度 |
| --- | --- | --- | --- | --- |
| -20 | 16.3 | 10.0 | 6.2 | 2.5 |
| -10 | 15.7 | 4.1 | 2.0 | 2.9 |
| 0 | 28.6 | 14.6 | 4.8 | 4.4 |
| 10 | 14.1 | 3.7 | 3.4 | 3.6 |
| 20 | 14.1 | 2.8 | 4.1 | 2.2 |

## ビューアで枠を値から描く

`bake.py --rims` は、枠とブリッジの値を manifest に書き、`glasses.png` をつるだけにする。007 のビューアは、値のある束では次のように描く。値の無い束の描き方は変わらない。

- 枠とブリッジ: 瞳・口と同じ重みで値を混ぜ、部品のキャンバスの最後に線で描く (`js/rig.js` の `rimsAt`, `drawRims`)
- つる: 今までどおりメッシュで寄せる。枠の内側には描かない (`js/renderer.js` の `cut`)
- まぶたの線の切り抜きと眉の下限に使うレンズの範囲: 眼鏡の絵からではなく、枠の値から求める (`rimLens`)

manifest に足したもの:

| 場所 | 値 |
| --- | --- |
| `rims` | `width` (枠の線の太さ px), `bridge_width` |
| `keys[].rims` | `v`: 左右の枠の `[中心 x, y, 半径 x, y, 傾き (rad), 角ばり]`。`bridge`: 左右の中心の高さの平均から、ブリッジまでの y |

確かめたこと:

- 今までの束 (009 の A++、007 の `out`、`out/010`) は、変更前の JS と 8 方向で描画が 1 画素も違わない。撮るタイミングで絵が揺れる向きがあり (変更前どうしでも出る)、その向きは撮り直して一致を見た
- キーの間の 10 方向で、枠は全部閉じた。メッシュで寄せると崩れていた yaw 42.5 / pitch 10 も閉じる
- まばたき、怒り・ジト目・悲しみ、傾き、眼鏡の表示を切った状態を 7 方向で見て、崩れは無かった
- 101 キーの向き (基準は 009 の A++) で、合わない線は平均 68、最大 586 画素。300 を超えた 5 方向はどれも pitch 10 の左向きで、差は耳にかかるつるの端。つるを描き直したときに短くなったもので、枠を値にしたせいではない
- 動かしたときのちらつき (007 の `flicker.py`) は測っていない (時間がかかるので途中で止めた)

ブリッジの太さは、ここで 10.5 から 12.5 に直した (元の絵は 13px で、細く見えた)。上の「結果」と「測り方」の数は 10.5 のときのもの。

## 見上げの段を、横向きの絵から作り直す (試作 1)

段の間の耳の崩れ (下の「限界」) を、元の絵の選び方で直せるかを試した。`build/side_row.py`。見上げ 10° の段の左側だけ。

- 元の絵: 007 の「yaw -30 から見上げる動画」の 18 番。画像編集はしていない。目とあごの高さが、今の pitch 10 の段の同じ向きと 1px ほどの差
- 回転動画: 009 と同じ Space・設定で 1 本 (122 秒)。0 番が yaw -30 で、i 番は -30 - 5i
- 組み込み: 段の左側を新しいフレームに入れ替え、`tilt-up-30` の途中のフレームをたどって pitch 0 の段とつなぐ。正面と右側は今の絵のまま
- 費用: 眼鏡を消すシート 1 枚で $0.13 (OpenRouter)。回転動画は HF の割り当て

分かったこと (`media/side-seed-orbit.jpg`: 上から pitch 0、今の pitch 10、作り直した pitch 10。`media/side-seed-ear.jpg`: ビューアの耳の拡大):

- 元の絵の耳の描かれ方 (上端が髪に隠れる) が、yaw -10 から真横まで保たれた
- ビューアの yaw -10, -15, -20, -27 / pitch 0〜10 で、毛先とつると耳のつぶれが目で見て無くなった。pitch 15 も前より整ったが、pitch 20 の段が今のままなので描かれ方は変わる
- 見上げ 10° の段の左の端が、測った yaw で -33° から -57° に広がった

悪くなったこと:

- 元の絵にあった頬の線 (顔の輪郭の後ろ側) が、横を向いても消えずに残る。pitch 0 の段では yaw -27 あたりで消えるので、yaw -33 より先で線が崩れる
- yaw -55 では絵が崩れる。原因は見ていない。試作の束では pitch 0 の段も -62° まであり (今の束は -43° まで)、キーの不足では説明できない。試作 2 でも同じ向きが崩れた。原因は試作 3 で分かった (奥の目の取りこぼしと、写像のつなぎ間違い)
- 回転動画の右側 (yaw が正) は、向きが 15° ほど行き過ぎ、頬の線も残るので使わなかった
- 束全体の線のずれは、3px 超が 0.39% から 0.71% に、裏返った三角形が 52 から 283 に増えた。増えた所の内訳は見ていない

## 見上げの段を、設定画から描いた左右の絵で作り直す (試作 2)

上の試作 1 の続き。見上げ 10° の段の左右を、別々の元の絵から作り直した。`build/design_row.py`。ほかの段は今のまま、ビューアの既定の束も変えていない。

### 考え方

- 崩れの原因は、段ごとに耳・毛先・つるの付け根の描かれ方が違うこと。キーを増やすのではなく、段の間で描かれ方をそろえる
- 回転動画は、元の絵に見えている所をほぼそのまま保ち、見えていない所を補う。そろえたい所が見えている横向きの絵を、左右それぞれ用意する
- 横向きの絵の見本には、見上げ 0° の回転動画のフレームを使う。キーとしてつなぐ相手そのものなので、これに合わせれば段の間がそろう。設定画を新しく描き起こすと、合わせる相手がもう 1 つ増える

### 手順

1. 見上げ 0° のフレーム 8 枚 (左右 30, 45, 60, 75°) と、既にある見上げ 10° の絵 2 枚 (左右 30°、傾ける量の手本) を 4x4 のシートに並べ、空いた 6 マスを画像生成で埋める (`media/design-sheet.jpg`。1・3 行目が見本、2・4 行目が見上げ 10°)
2. 左 45° と右 45° の絵から、回転動画を 1 本ずつ作る
3. 元の絵から真横へ向かう 8 フレーム (名目 45〜80°) だけを使う。内側は、左が試作 1、右が 009 のフレームのまま。測った yaw が続く所で切り替える (左 -24.2° → -27.8°、右 26.8° → 33.8°)
4. 眼鏡を消し、耳の上端だけコードで直して (`keep_ear`)、束にする

費用は OpenRouter で $0.40 (シート $0.14、眼鏡消し $0.12、採用しなかった眼鏡消しのやり直し $0.13)。回転動画は HF の割り当て。

### 分かったこと

`media/sheet-seed-ear.jpg` はビューアの左向きの耳の拡大。上から今の束、試作 1、試作 2 を、見上げ 5° と 10° で並べた。評価は止めた絵を目で見たもの。

- 左 15〜48°、見上げ 5〜10° で、耳・毛先・つるの付け根がそろった。左 27〜48° では、試作 1 で残った頬の線と黒いかたまりもほぼ消えた (27° / 見上げ 5° に短い線が残る)
- 右 33〜48° の耳も、見上げ 0° と同じ描かれ方になった。右 28° より内側は 009 のフレームのままなので、描かれ方は前と同じ
- 見上げ 10° の段の yaw の範囲が、-33〜38° から -61〜58° に広がり、見上げ 0° の段 (-58〜59°) とほぼそろった
- 正面へ戻る側のフレームは使えなかった。左の動画では反対の耳が飛び出し、右の動画では髪留めが緑になって耳のそばに黒い髪が増えた (`media/sheet-seed-inner.jpg`。上が見上げ 0°、下が今回の動画)。どれも 45° の元の絵に写っていない所
- 眼鏡を消す画像生成は、眼鏡の隣の耳まで描き直した。開いているはずの耳の上端が閉じる。見本を付けて指示を強めたやり直しは、閉じたままで、目や口の位置までずれた。1 回目の結果を使い、耳の周りをコードで直した

### 試作 2 の時点で残っていた問題

- 左右 55° で絵が崩れる (`media/sheet-seed-edge.jpg`)。左は見上げ 5° で前髪と奥の目、右は見上げ 5° と 10° で奥の目・枠・輪郭。右は 48° から奥の枠が乱れ始める
  - 奥の目の取り除き方が原因と考えた (試作 3 で確かめた。前髪の崩れは別の原因だった)。土台の絵を見ると、左の 65, 70, 80° では細くなった奥の目が検出されずに残り、右の 65〜75° では奥の目と一緒に髪と輪郭まで消えている。左の検出漏れは見上げ 0° の段にもある
- 見上げ 15° では、左 33〜40° の毛先が崩れ、右 40° の耳の形が変わる。見上げ 20° の段を作り直していないので、描かれ方がまだ違う
- 共有メッシュの数値は悪くなった。裏返った三角形は 52 (今の束) → 283 (試作 1) → 1314、3px を超える線のずれは 0.39% → 0.71% → 1.04%。キーの数と範囲が違うので単純には比べられず、増えた所の内訳も見ていない
- 確かめていないこと: 動かしたときのちらつき、まばたきと表情、見上げ 0° と見下ろし側の見え方

## 左右の端の目・眼鏡・髪の線を直す (試作 3)

試作 2 の左右 50〜60° で、奥の目が二重になる、上下を向くと目が元の位置に残る、奥の枠が切れる、前髪の線が黒く太る、という崩れを直した。キーの絵は試作 2 と同じで、新しい生成はしていない。束は `out/sheet-eyes/rims`。

`media/sheet-eyes-edge.jpg` はビューアの描画。上が試作 2、下が試作 3。

| 崩れ | 原因 | 直し方 |
| --- | --- | --- |
| 奥の目が二重になる、上下を向いても残る | 細くなった奥の目を `layers.py` の瞳の検出が取りこぼし、土台の絵に焼き付いていた | 瞳のマスクを SAM 2 で取る (`eyes_sam.py`)。輪郭線に触れている瞳の跡は `build/outline.py` で輪郭を引き直す |
| 奥の枠が切れる、奥のつるが溶ける | 絵から切った眼鏡の層が、瞳・輪郭・髪と重なる所で欠ける | 枠を値から描く (`--rims`)。奥のつるも線で描き直す (`glasses.py` の `far_temple`)。枠の内側でつるを切る範囲は、yaw 15〜25° の間で枠の縁からレンズの中心まで移す (`js/rig.js` の `rimsAt`) |
| 前髪の線が黒いくさびになる、波打つ | 共有メッシュの写像が、向きの離れたキーを通ってつながり、隣の線に当たっていた | `shared.py --near 13` (下) |
| 右の端で前髪の線と輪郭の間が黒くつぶれる | 裏返った三角形を直す処理が、`orbit/0059` (yaw 59°) の細い髪の面を線の上までつぶしていた | `shared.py` の `unpin`。つぶれた面を、線でない所へ押し出す。完全には消えていない (下) |

### 写像のつなぎ方

`shared.py` は、正面から辺をたどって写像をつなぐ。途中で 1 回でも隣の線に当たると、その先のキーは全部ずれる。寄せ直しは近くの線に合わせるだけなので、1 本ぶんのずれは戻せない。`--near <度>` を付けると次のようにする。付けなければ今までと同じ。

- 向きの近いキーを順にたどる。見上げ 0° の段を幹にして、上下の段へはそこから出る
- 13° 以内の隣のキーを通って届く写像どうしの中央値に置き換える (`--vote`、既定 40 回)。1 本だけ間違った道は、多数の側に寄る
- 寄せ直しも、近いキーの間だけで行う

13° 以内の隣どうしで、線の上の写像が 8px より食い違う割合 (寄せ直しの前):

| つなぎ方 | 全体 | yaw 40° 以上 |
| --- | --- | --- |
| 近いキーを順にたどるだけ | 15.75% | 21.27% |
| 見上げ 0° の段を幹にする | 10.50% | 6.66% |
| さらに 40 回の中央値 | 5.31% | 2.91% |

できた束の数値:

| 束 | 裏返った三角形 | 線のずれ | 3px 超 |
| --- | --- | --- | --- |
| 試作 2 | 1314 | | 1.04% |
| 試作 3 の絵、`--near` なし | 720 | 0.094px | 0.90% |
| `--near 13`、中央値なし | 612 | 0.095px | 0.89% |
| `--near 13`、`unpin` なし | 82 | 0.094px | 0.82% |
| `--near 13` (試作 3) | 1161 | 0.094px | 0.82% |

`unpin` は平らな色の面をわざと折るので、裏返りの数は増える。折れるのは `orbit/0059` だけ。線のずれの平均では前髪の崩れを見分けられなかった。ビューアで端の向きを撮って見る必要がある。

### 確かめたこと

評価は、止めた絵を目で見たものと、`flicker.py` の値。

- yaw ±45〜58°、pitch -10〜10° で、奥の目の二重と残りは無くなり、枠は全部閉じた。左側の前髪のくさびと波打ちも消えた
- まばたき (半分と全部) を yaw 0, ±45, ±55° / pitch -5, 0, 8° で見た。試作 2 では端で奥の目が開いたまま残ったが、試作 3 では閉じる
- yaw ±35° より内側に、試作 2 から悪くなった所は見つからなかった
- 動かしたとき: カメラを模した動き (`--only move`) は、粗さ 0.371 → 0.341、跳びの最大 8.39 → 4.66 と良くなった。左右に一定の速さで振る動き (`--only sweep`) は、跳びの最大 17.1 → 18.29 とわずかに悪い。いちばん大きい所が yaw 28° から 39° に移った。原因は見ていない

### 残っている問題

- 右を向いて見下ろすと (yaw 45〜58° / pitch -10° と、50〜58° / pitch -5°)、前髪の線と輪郭の間に灰色の筋が残る。58° / pitch 5° にも薄く出る。試作 2 の黒いくさびよりは目立たない。押し出す先を線から 3px 以上離すと、外の背景まで飛んで白く抜けたので採らなかった。`orbit/0059` をキーから外せば消える見込みだが、右の範囲が約 7° 狭くなる (試していない)
- 右の端の pitch 5° で、レンズ越しに見える奥のつるがジグザグになる。段によってつるの見え方が違うため
- 右の端で、奥の眉が薄く二重になる向きがある (pitch -10, 10° など)
- 見上げ 20° と見下ろしの段は、まだ描かれ方をそろえていない (試作 4 でそろえた)
- 端での表情 (まばたき以外) と、スマートフォンでの表示は確かめていない

## 上下の残りの段も、設定画から描いた左右の絵で作り直す (試作 4)

試作 2 の手順を、見上げ 20°、見下ろし 10°、見下ろし 20° の段に広げた。束は `out/tilt-rows/rims` (125 キー。実測の yaw はどの段も、左は 54〜61°、右は 55〜59° まである)。画像生成の費用は、描き直しを含めて 8 回で $0.97。回転動画 12 本は Hugging Face の無料枠で作った。

`media/tilt-rows.jpg` はビューアの描画。上が試作 3、下が試作 4。

作り方は試作 2 と同じで、次の点だけ変えた (`build/tilt_rows.py`)。

| 変えた点 | 理由 |
| --- | --- |
| 見本を、間をつなぐ相手になる隣の段のフレームにする。見下ろし 20° は、作り直した見下ろし 10° を見本にする | 描かれ方をそろえたい相手は隣の段 |
| 1 段につき動画を 4 本作る (左右それぞれ、45° の絵から真横へ、30° の絵から正面の手前へ) | 45° の絵から正面へ戻すと、元の絵に写っていない所が変わる |
| 正面寄り (名目で左 10〜15°、右 20° まで) は今までのキーを残す | 横から描いた絵を正面へ戻すと、向こう側の耳と輪郭が崩れる |
| 絵を縦に伸び縮みさせ、頭頂・目・口・あごの高さを今までの段に合わせる (`fit`) | 描かせた絵は傾きが足りず、目の高さが最大 49px ずれた |

### 途中で出た崩れ

| 崩れ | 原因 | 直し方 |
| --- | --- | --- |
| 見上げ 15〜20° で眼鏡の枠の位置がずれる | 上の目の高さのずれ。枠の値は 1 段をまとめて当てはめるので、高さが混ざると外れる | `fit`。見上げ 20° の段で枠が線に乗った割合の最小は 0.05 → 0.46 |
| 左 38〜50° の見下ろしで、あごの線が二重になるか、黒くつぶれる | 見下ろし 10° の左の動画だけ、首と髪の境目に黒い線が描かれ、横へ向くほど伸びる | 境目の線を肌と髪の色で塗り分ける (`tilt_rows.py` の `wipe_neck`) |
| 左 50° 付近の見下ろしで、つるが消える | 目の周りを眼鏡の層から除く処理が、つるの根元まで消していた。枠に触れていない線はつると見なされない | 離れたつるを、同じ傾きで枠まで延ばす (`glasses.py` の `join_temple`) |
| 見上げ 20° の右の絵で、耳が丸く描かれる | 設定画のシートに、今までの丸い耳の絵が混ざっていた | プロンプトを書き直し、残った違いは右の 2 枚だけ描き直した (`fix`, `fixed`) |

### 確かめたこと

止めた絵を試作 3 と並べて目で見たもの (yaw ±15, 30, 45, 58° / pitch ±5, 10, 15, 20°) と、数値。

- 見上げ 15〜20° と見下ろしの左側で、耳の上端・毛先・つるの付け根が、段をまたいでも同じ描かれ方になった。見下ろしの左 22〜45° で出ていた、割れた耳と離れた毛先も消えた
- 左右 45° の見下ろしの前髪の黒いくさびと、右 58° の見下ろしの灰色の筋も消えた
- まばたき (半分と全部) を yaw 0, ±30, ±55° / pitch ±15° で見て、開いたままの目は残らない
- 動きは、試作 3 よりわずかに悪い。止めた絵が良くなったぶん、滑らかさが上がったわけではない

| 束 | 裏返った三角形 | 線のずれ | 3px 超 | 動きの粗さ / 跳びの最大 (`move`) | 跳びの最大 (`sweep`) |
| --- | --- | --- | --- | --- | --- |
| 試作 3 | 1161 | 0.094px | 0.82% | 0.341 / 4.66 | 18.29 |
| 試作 4 | 1188 | 0.070px | 0.57% | 0.351 / 5.47 | 22.59 |

### 残っている問題

- 左右に振ると、右 28〜39° / pitch 0° で絵が跳ぶ。跳ぶ場所は試作 3 と同じで、大きさが約 2 割増えた。キーの三角形が切り替わる所と見ているが、確かめていない
- 左 38〜50° / pitch -5° で、あごの線が少し折れる。pitch 0° と見下ろし 10° で、あごの線の描かれ方が違うため
- 左 45〜50° / pitch -10〜-15° で、つるが枠に着く所に小さい出っ張りがある
- 右 58° / pitch 5° の前髪の黒い筋と、レンズ越しの奥のつるのジグザグは、試作 3 のまま残る (pitch 0° と 10° の段の絵は変えていない)
- 右 30〜45° の見下ろしで、あごと髪の境目に短い黒い線が出る。左 58° の見下ろしでは、あごの下に小さい白い点が出る
- 奥の眉の近くに、薄い灰色の跡が残る向きがある (左 55°, 右 30° / pitch 15°)
- まばたき以外の表情と、スマートフォンでの表示は確かめていない

### 次にやること

1. 右 28〜39° の跳びの原因を調べる
2. 既定の束を入れ替える

## 限界

- 共有メッシュの対応点は、抜いたキーも含む全フレームから求めてある。「間のフレームを追跡にだけ使い、絵は配らない」場合の結果で、「間のフレームが最初から無い」場合ではない
- 絵を減らしてもファイルはあまり小さくならない。今の束は 93MB のうち 68MB がメッシュで、同じ頂点を単体ごとに重ねて書いている。土台の絵は 101 枚で約 7MB (JPEG)。効くのは、描画時のテクスチャのメモリ (768 四方の RGBA で 1 枚 2.4MB)、Part の数、手直しする絵の数
- `bake.py` の束は、抜いたキーの絵を寄せて焼いたもの。今のビューアで見た目を比べるためで、束そのものは減っていない
- 枠の値の「線に乗った割合」は、横向きの奥側で 0.53〜0.8 に下がる。元の線が欠けている所なので正解が無く、目で見て確かめた
- 奥側のつるは、試作 3 と 4 だけで描いている。元の絵では、yaw 50 あたりからレンズ越しに短く見える
- つるの端が、pitch 10 の左向きで元の絵より短い
- (試作 4 より前の束) 上下に動かすと、耳とつるの付け根の絵が段の間で切り替わって崩れる (枠を値にしても残る)。段ごとに別の動画から作ったので、耳の上端が髪に隠れるか、丸く出るかが段で違う (`media/ear-by-row.jpg`。左から pitch 20, 10, 0, -10, -20)。pitch 0 のキーの間の左右の動きでは崩れない
  - 録画で見えた崩れ (yaw -15, pitch 15 など) は、止めていても出る。単体の 3 キーを 1 枚ずつ同じ形に変形して描くと、1 枚だけでも毛先とつると耳の上端がつぶれる (`media/ear-break-split.jpg`)。時間で溶かす処理より前の、変形の段階で崩れている
  - 回転動画の真横のフレームでも、耳の上端の描かれ方は段ごとに違う (`media/ear-by-row-profile.jpg`)。キーを真横まで足しても、段の間の崩れは残る見込み (束を作っての確認はしていない)
- (試作 4 より前の束) 横を向いたまま上下すると、上下の段のキーが足りない。実測の yaw の範囲は、pitch 0 で -43〜56°、+10 で -33〜38°、-20 で -19〜26°
- 枠の太さ (半分で 6.6px) は、このキャラの実測。1 キャラでしか試していない
- 上限の 4px と 900 画素は、絵を見て決めた値ではなく置いた値。900 画素で選んだ組の崩れは、一覧では目立たなかった

## 動かし方

```bash
D=experiments/011-shape-keys-drawing-keys/build
uv run $D/measure.py                                        # 眼鏡込み → out/measure.json (約 1 分半)
uv run $D/measure.py --base-only --out experiments/011-shape-keys-drawing-keys/out/measure-base.json
uv run $D/pick_keys.py                                      # → out/select.json
uv run $D/pick_keys.py --measure experiments/011-shape-keys-drawing-keys/out/measure-base.json --out experiments/011-shape-keys-drawing-keys/out/select-base.json
uv run $D/glasses.py                                        # → out/glasses.json, out/glasses.jpg
uv run $D/bake.py --out out/glasses --glasses
uv run $D/bake.py --out out/pick --glasses --keep pick
uv run $D/bake.py --out out/uniform --glasses --keep uniform
uv run $D/bake.py --out out/rims --rims                     # 枠を値から描く束
uv run $D/bake.py --out out/pick-rims --rims --keep pick    # 同じく、絵は選んだ 36 枚から
uv run $D/between.py
# 見上げ 10° の段の左側を、横向きの絵から作り直す
O=experiments/011-shape-keys-drawing-keys/out/side-seed; mkdir -p $O/dist $O/shared
ffmpeg -i experiments/007-face-driven-avatar/out/videos/trim/007-tilt-up-f06.mp4 -vf "select=eq(n\,18)" -frames:v 1 $O/seed-p+10_y-30.png
uv run experiments/009-dense-flow/build/gen_orbit.py $O/seed-p+10_y-30.png --name orbit-side-p+10 -o $O
uv run $D/side_row.py sheet
sed 's/6x6 sheet/4x4 sheet/' experiments/009-dense-flow/prompts/remove-glasses-sheet.txt > $O/prompt-ng.txt
uv run tools/gen_image.py -m google/gemini-nano-banana-3 -i $O/sheet.png --prompt-file $O/prompt-ng.txt --aspect-ratio 1:1 --resolution 4K --name side-ng -o $O/gen
uv run $D/side_row.py sources --sheet $O/gen/<出力>.jpg
(cd experiments/007-face-driven-avatar && K=../011-shape-keys-drawing-keys/out/side-seed/keys && AVATAR_OUT=$K uv run build/layers.py && AVATAR_OUT=$K uv run build/bundle.py --max-yaw 60 --measure-yaw)
uv run experiments/009-dense-flow/build/densify.py --bundle $O/keys/bundle --out $O/dist/bundle --signal dist
(cd experiments/007-face-driven-avatar && AVATAR_OUT=../011-shape-keys-drawing-keys/out/side-seed/dist uv run build/brows.py)
uv run experiments/009-dense-flow/build/shared.py --bundle $O/dist/bundle --out $O/shared/bundle   # 約 11 分
# 見上げ 10° の段の左右を、設定画から描いた絵で作り直す (上の side-seed を先に作っておく)
O=experiments/011-shape-keys-drawing-keys/out/sheet-seed; P=experiments/011-shape-keys-drawing-keys/prompts; mkdir -p $O/dist $O/shared
uv run $D/design_row.py design
uv run tools/gen_image.py -m google/gemini-nano-banana-3 -i $O/design.png --prompt-file $P/tilt-from-sheet.txt --aspect-ratio 1:1 --resolution 4K --name design -o $O/gen
uv run $D/design_row.py cells --sheet $O/gen/<design の出力>.jpg
uv run experiments/009-dense-flow/build/gen_orbit.py $O/cells/p+10_y-45.png --name orbit-left -o $O
uv run experiments/009-dense-flow/build/gen_orbit.py $O/cells/p+10_y+45.png --name orbit-right -o $O
uv run $D/design_row.py sheet
uv run tools/gen_image.py -m google/gemini-nano-banana-3 -i $O/sheet.png --prompt-file $P/remove-glasses-4x4.txt --aspect-ratio 1:1 --resolution 4K --name ng -o $O/gen
uv run $D/design_row.py sources --sheet $O/gen/<ng の出力>.jpg
(cd experiments/007-face-driven-avatar && K=../011-shape-keys-drawing-keys/out/sheet-seed/keys && AVATAR_OUT=$K uv run build/layers.py && AVATAR_OUT=$K uv run build/bundle.py --max-yaw 60 --measure-yaw)
uv run experiments/009-dense-flow/build/densify.py --bundle $O/keys/bundle --out $O/dist/bundle --signal dist
(cd experiments/007-face-driven-avatar && AVATAR_OUT=../011-shape-keys-drawing-keys/out/sheet-seed/dist uv run build/brows.py)
uv run experiments/009-dense-flow/build/shared.py --bundle $O/dist/bundle --out $O/shared/bundle   # 約 18 分
# 左右の端を直す (試作 3。上の sheet-seed を先に作っておく)
N=experiments/011-shape-keys-drawing-keys/out/sheet-eyes; mkdir -p $N/keys $N/dist $N/shared
cp $O/keys/sources.json $N/keys/
K=../011-shape-keys-drawing-keys/out/sheet-eyes
(cd experiments/007-face-driven-avatar && AVATAR_OUT=$K/keys uv run build/eyes_sam.py && AVATAR_OUT=$K/keys uv run build/layers.py)
AVATAR_OUT=$N/keys uv run $D/outline.py                     # 土台を書き換えるので、layers.py の後に 1 回だけ
(cd experiments/007-face-driven-avatar && AVATAR_OUT=$K/keys uv run build/bundle.py --max-yaw 60 --measure-yaw)
uv run experiments/009-dense-flow/build/densify.py --bundle $N/keys/bundle --out $N/dist/bundle --signal dist
(cd experiments/007-face-driven-avatar && AVATAR_OUT=$K/dist uv run build/brows.py)
uv run experiments/009-dense-flow/build/shared.py --bundle $N/dist/bundle --out $N/shared/bundle --near 13   # 約 11〜15 分
uv run $D/glasses.py --bundle $N/shared/bundle --sources $N/keys/sources.json --out $N/glasses.json
uv run $D/bake.py --bundle $N/shared/bundle --values $N/glasses.json --out out/sheet-eyes/rims --rims
# 見上げ 20° と見下ろしの段を作り直す (試作 4。上の sheet-eyes を先に作っておく。束の作り直しは約 25 分)
T=experiments/011-shape-keys-drawing-keys/out/tilt-rows; mkdir -p $T/keys $T/dist $T/shared
gen() { uv run tools/gen_image.py -m google/gemini-nano-banana-3 -i $T/$1/$2.png --prompt-file $P/$3.txt --aspect-ratio 1:1 --resolution 4K --name $2 -o $T/$1/gen; }
uv run $D/tilt_rows.py design p-10                          # 段は p-10, p-20, p+20。p-20 は p-10 の sheet まで済ませてから
gen p-10 design tilt-down-from-neighbor                     # p+20 は tilt-up-from-neighbor
uv run $D/tilt_rows.py cells p-10 --sheet $T/p-10/gen/<design の出力>.jpg
# p+20 だけ: uv run $D/tilt_rows.py fix p+20 --sheet <design の出力>、gen p+20 fix-right fix-right-ear、uv run $D/tilt_rows.py fixed p+20 --sheet <出力>
for p in left:-45 left-in:-30 right:+45 right-in:+30; do
  uv run experiments/009-dense-flow/build/gen_orbit.py $T/p-10/cells/y${p##*:}.png --name orbit-${p%%:*} -o $T/p-10
done
uv run $D/tilt_rows.py sheet p-10
gen p-10 sheet remove-glasses-5x5
uv run $D/tilt_rows.py ng p-10 --sheet $T/p-10/gen/<sheet の出力>.jpg
uv run $D/tilt_rows.py fit p-10                             # 高さ合わせ。p-10 の左は首の線も消す
uv run $D/tilt_rows.py sources                              # 3 段とも fit まで済んだら
# この後は試作 3 の eyes_sam.py から bake.py までと同じ。N を $T に、K を ../011-shape-keys-drawing-keys/out/tilt-rows に、bake.py の --out を out/tilt-rows/rims に替える
# 束どうしを並べて比べる
uv run $D/view.py out/glasses out/pick out/uniform          # 8124 番で experiments/ を配っておく
```

ビューアで見る: 「束」で「A++ 眼鏡の枠を値から描く」を選ぶ (`out/rims`)。見上げ 10° の段を作り直した束は「A++ 見上げ 10° の左側を作り直し (試作)」 (`out/side-seed/shared`) と「A++ 見上げ 10° の左右を設定画から作り直し (試作 2)」 (`out/sheet-seed/shared`)、左右の端を直した束は「A++ 左右の端の目と眼鏡を直した (試作 3)」 (`out/sheet-eyes/rims`)、上下の残りの段も作り直した束は「A++ 上下の段の左右も作り直し (試作 4)」 (`out/tilt-rows/rims`)。ほかの束は `http://localhost:8124/007-face-driven-avatar/?bundle=../011-shape-keys-drawing-keys/out/pick/bundle/manifest.json`

## 関連

- [配信アバターツールの手法を 007 に取り入れる案](../../wiki/ideas/borrow-from-avatar-tools.md)
- [キーの形と絵は、要る数が違う](../../wiki/findings/shape-keys-vs-drawing-keys.md)
- [回転動画は、元の絵に見えている細部を保つ](../../wiki/findings/orbit-seed-carries-details.md)
