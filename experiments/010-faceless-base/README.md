# 010 faceless base

[段に分けて自動で確かめる作り方](../../wiki/ideas/staged-build-flow.md) の段 1 (静止画で試す) と段 3 (動画編集で削る) を、今のキャラ (`imgs/yokko-gen.png`) で試した。
土台を「部品つきの絵から部品を消して直す」(007) のではなく、「動画編集で顔の部品と眼鏡を消した回転動画のフレーム」からそのまま作る。
眼鏡の層は、眼鏡だけ残したのっぺらぼう (B1) と、眼鏡も消したのっぺらぼう (B2) の差で作る。部品の位置と値は、これまでどおり元の回転動画から取る。

ビルドとビューアは 007 のものを使う。007 の `build/` に、のっぺらぼうの動画を受け取る道を足した (下の「007 に足したこと」)。

## 結果

- **土台に汚れが出ない**。007 の土台に残っていた汚れ (遠い側の目と眉の消し残し、レンズの中の白い塊、前髪の上の白いにじみ) が、010 の土台には 1 つも無い。土台は消していないので、消した跡ができない
- **眼鏡の層が欠けない**。007 は「元の絵 − 眼鏡なしの絵」で取るので、瞳と接する枠が欠け、欠けをつなぐ処理 (`bridge_gaps`) が要った。010 は B1 − B2 で取るので、つなぐ処理を通さなくても枠が欠けない (眼鏡の層を重ねた絵で確かめた)
- **ビューアでの見た目** (`capture.py --set basic`, `--set expr`): 左右の向き・まばたき・口・5 つの表情で、目の周りに汚れや干渉は見えない
- **頬の小さな線 ("||") が消えた**。プロンプトで「残す」と頼んだが、静止画の FLUX と、動画の 2 本の両方で消えた (静止画の Nano Banana は残した)。今の 010 の束には頬の線が無い
- **肌の色が少し変わる**。額の平均 (BGR) が、元の絵 (184, 204, 228) に対して B2 では (178, 199, 224)。並べると少し濃く見える
- **見つからなかった目は描かれない**。yaw -60 (orbit/0012) の遠い側の目は、目の検出が外れる。007 では土台に元の目が残っていたので見えたが、010 では土台に目が無いので消える。眉も同じ

比べた絵:

- `media/base-007-vs-010.jpg`: 土台 + 眼鏡。左が 007、右が 010。上から orbit/0012 (yaw -60)、0060 (yaw 60)、0063 (yaw 45)、0006 (yaw -30)
- `media/viewer-basic.jpg`: 010 の束 (左右だけ) をビューアで描いた一覧
- `media/base-tilt-007-vs-010.jpg`: 上下のキーの土台 + 眼鏡。左が 007、右が 010
- `media/viewer-pitch-007-vs-010.jpg`: 上下も入れた束をビューアで描いた一覧 (`capture.py --set pitch`)。左が 007、右が 010

## 段 1: 静止画で試す

`imgs/yokko-gen.png` を、2 つのモデル × 2 通りの消し方で編集した。1 枚ずつ、合わせて $0.11。

```bash
P=experiments/010-faceless-base/prompts
for m in black-forest-labs/flux-3-1-image google/gemini-nano-banana-2.1; do
  for k in faceless-glasses faceless; do
    uv run tools/gen_image.py -m $m -i imgs/yokko-gen.png --prompt-file $P/still-$k.txt --name 010-$k
  done
done
```

| 消し方 | プロンプト | 結果 |
| --- | --- | --- |
| B1: 顔の部品だけ消す | `prompts/still-faceless-glasses.txt` | 両モデルとも、瞳・眉・口だけが消えた。顔の外 (y 230-560, x 170-640 の外) の変化は 0 画素 |
| B2: 眼鏡も消す | `prompts/still-faceless.txt` | 両モデルとも、つるが髪にかかっていた所の髪の線を描き直した。顔の外の変化は 913 画素 (FLUX)、726 画素 (Nano Banana)。どちらもつるの所 |

- B1 − B2 の暗くなった所は、元の絵の眼鏡とほぼ重なった (FLUX 11762 / 11826 画素、Nano Banana 11470 / 11582 画素)。瞳と接する枠も欠けない
- FLUX は頬の線も消した。Nano Banana は残した

## 段 3: 動画編集で削る

元の回転動画 (`imgs/yokko-orbit.mp4`、768 四方、73 フレーム) を FLUX Video Edit で 2 回編集した。1 本 $0.09、合わせて $0.18。
入力は公開済みの `https://storage.googleapis.com/pokutuna-public/moemoe-avatar2d/yokko-orbit.mp4` を使ったので、新しく上げた物は無い。

```bash
P=experiments/010-faceless-base/prompts
U=https://storage.googleapis.com/pokutuna-public/moemoe-avatar2d/yokko-orbit.mp4
uv run tools/gen_video.py -m black-forest-labs/flux-video-edit -v $U --prompt-file $P/video-faceless-glasses.txt --name 010-orbit-b1
uv run tools/gen_video.py -m black-forest-labs/flux-video-edit -v $U --prompt-file $P/still-faceless.txt --name 010-orbit-b2direct
```

- 出力: `outputs/videos/20261214-002458-010-orbit-b1.mp4` (B1)、`outputs/videos/20261214-002459-010-orbit-b2direct.mp4` (B2)。どちらも 768 四方、73 フレームで、元と同じ
- B2 には、間違えて静止画用のプロンプト (`still-faceless.txt`、"Edit this illustration … Square image.") を渡した。それでも 1 周すべてで顔の部品と眼鏡が消え、ほかは保たれた
- 元の回転とのずれは、全フレームで 0.7px 以下 (位相相関)
- B1 − B2 の眼鏡の画素は、正面に近い向きで約 1.2〜1.4 万。そのうち元の絵でも暗い画素の割合は、正面から横向きで 0.85〜0.95、眼鏡が小さく写る後ろ向きで 0.3〜0.7

### 2 回つなげる編集はできなかった

案では「元 → B1 → B2」と 2 回つなげる予定だった。OpenRouter の出力の URL (`https://openrouter.ai/api/v1/videos/<id>/content?index=0`) は認証が要るので、次の編集の入力に渡せない。
B1 を公開バケットに上げればつなげられるが、代わりに B2 も元の回転から直接作った。
2 本は別々に編集したが、どちらも元とのずれが 0.7px 以下なので、差を取っても問題は出なかった。

## 段 4・5: 007 のビルドで束にする

```bash
D=experiments/007-face-driven-avatar
mkdir -p $D/out/videos/010
cp outputs/videos/20261214-002458-010-orbit-b1.mp4 $D/out/videos/010/orbit-faceless-glasses.mp4
cp outputs/videos/20261214-002459-010-orbit-b2direct.mp4 $D/out/videos/010/orbit-faceless.mp4
export AVATAR_OUT=out/010-orbit
uv run $D/build/sources.py --orbit imgs/yokko-orbit.mp4 \
    --orbit-ng experiments/006-ai-part-removal/media/flux-video-edit-glasses.mp4 \
    --orbit-faceless $D/out/videos/010/orbit-faceless.mp4 \
    --orbit-faceless-glasses $D/out/videos/010/orbit-faceless-glasses.mp4
uv run $D/build/layers.py
uv run $D/build/bundle.py --max-yaw 60
uv run $D/build/brows.py
uv run $D/build/capture.py --url http://localhost:8124/007-face-driven-avatar/ --set basic
```

- 束: `experiments/007-face-driven-avatar/out/010-orbit/bundle/` (25 キー、左右の回転だけ。上下の動画は編集していない)
- 比べるための 007 の作り方の束: 同じ引数から `--orbit-faceless*` を除き、`AVATAR_OUT=out/007-orbit` で作った
- ビューアで開く: `http://localhost:8124/007-face-driven-avatar/?bundle=out/010-orbit/bundle/manifest.json`

### 007 に足したこと

- `sources.py`: `--orbit-faceless` (B2) と `--orbit-faceless-glasses` (B1)。渡すとフレームに `fl`・`flg` を付ける
- `layers.py`:
  - `fl` があるフレームでは、土台を B2 のフレームにする (元の絵に ECC で合わせる)。瞳と口を消す処理は通らない
  - 眼鏡の層は `faceless_glasses()` で B1 と B2 の差から作る。`B1 = B2 × (1 − α) + 線の色 × α` として、暗くなった量から α を解く
  - 2 本の動画で同じ線が 1px ずれた所 (髪の線、顔の輪郭) は細い筋になって眼鏡の層に入った。眼鏡の線は 8px ほどの太さなので、5px の円で開いて細い筋を捨てた
  - 眉を測るため、元の絵を `face.jpg` に書く
- `bundle.py`: `face.jpg` があれば束に入れ、キーに `face` を付ける
- `brows.py`: キーに `face` があれば、眉は元の絵で測り、土台はそのまま使う (土台に眉が無いので消さない)

## 上下の動画も編集する

007 の束が使う上下の動画 10 本も、左右の回転と同じく 1 本ずつ 2 回 (B1、B2) 編集した。1 本 $0.12 で 20 本、$2.40 (途中で API キーの上限に達し、2 本は上限を上げてから作った)。
入力は公開済みの `https://storage.googleapis.com/pokutuna-public/moemoe-avatar2d/007-tilt-<向き>-f<NN>.mp4` を使った。
B2 は回転と同じく `prompts/still-faceless.txt` を渡した。

```bash
P=experiments/010-faceless-base/prompts
B=https://storage.googleapis.com/pokutuna-public/moemoe-avatar2d
for v in up2-f00 up-f69 up2-f66 up-f03 up-f06 down-f00 down-f69 down-f66 down-f03 down-f06; do
  uv run tools/gen_video.py -m black-forest-labs/flux-video-edit -v $B/007-tilt-$v.mp4 --prompt-file $P/video-faceless-glasses.txt --name 010-tilt-$v-b1
  uv run tools/gen_video.py -m black-forest-labs/flux-video-edit -v $B/007-tilt-$v.mp4 --prompt-file $P/still-faceless.txt --name 010-tilt-$v-b2
done
```

キーと動画の対応 (007 の束の `out/frames/tilt-*` のフレームを、`out/videos/trim/*.mp4` と照らして確かめた):

| キー | 元の動画 | 010 |
| --- | --- | --- |
| up +0 | `007-tilt-up2-f00-eyes` (目を描き直した版) | のっぺらぼう (入力は描き直す前の `007-tilt-up2-f00`) |
| up -15 / +15 | `007-tilt-up-f03` / `-f69` | のっぺらぼう |
| up -30 / +30 | `007-tilt-up-f06` / `007-tilt-up2-f66` | のっぺらぼう |
| down +0 / -15 / +15 / +30 | `007-tilt-down-f00` / `-f03` / `-f69` / `-f66` | のっぺらぼう |
| down -30 | `007-tilt-down-f06` | のっぺらぼう |

- up +0 の入力は、公開済みの `007-tilt-up2-f00` (目を描き直す前) を使った。束が使う `-eyes` 版は公開していない。描き直したのは目だけで、のっぺらぼうでは目を消すので差し支えない
- 編集した動画のフレーム数は、入力に関係なく 81 になる。up +0 の元は 73 フレームなので、番号どうしではなく時刻の比で対応させる (`sources.py` の `match`、眼鏡なし版と同じ規則)

### 上下の動画では B1 と B2 で髪の描き方が変わる

左右の回転では B1 と B2 のずれが 0.7px 以下だったが、上下の動画では髪の線の描き方そのものが変わるフレームがあった (前髪の分け目、毛束の本数)。
差を取ると髪の線が眼鏡の層に入り、眼鏡の画素が通常の 3〜5 倍 (4〜6 万) になった。また B1 の down +30 では、片側の髪が濃い茶色の塊に塗り替わり、それが眼鏡の層に入った。

`faceless_glasses()` に 2 つの制限を足した:

- 元の絵と眼鏡なしの絵 (ng) の差で見つけた眼鏡 (007 の眼鏡の層) を 15px 広げた範囲の外は捨てる。007 の眼鏡の層は瞳と接する所が欠けるが、15px 広げれば覆える
- 眼鏡の芯は、B1 で灰色 40 未満の画素に限る。眼鏡の線は灰色 10 未満、茶色の塊は 60 前後

これで眼鏡の画素はどのキーも 1.0〜1.6 万に収まった。up -15 だけ、右のつるに髪の線が 1 本混じっている。

### 結果

- 上下のキーでも、土台に消し残しや白いにじみが出ない (`media/base-tilt-007-vs-010.jpg`)。007 は up ±15、up +30、down ±15、down -30 で眉の消し残し、up -30 でレンズ脇の白い塊と耳の脇の輪郭の欠けが出ていた
- ビューアで 9 方向と、その間を描いても、つなぎ目は 007 と同じ程度 (`media/viewer-pitch-007-vs-010.jpg`)。yaw 15 pitch +10 の線の二重は、007 にも出ている
- 頬の線が無いのは上下のキーでも同じ。35 キーすべてで頬の線が無い
- 束: `experiments/007-face-driven-avatar/out/010/bundle/` (35 キー)。ビューアの「束 (土台の作り方)」で 007 の束と切り替えられる

ビルドはリポジトリのルートで `bash experiments/010-faceless-base/build.sh`。中身は左右の回転のときの引数に、上下の動画ごとの
`--tilt 向き,yaw,元の動画,ng の動画` と `--tilt-faceless 向き,yaw,B2 の動画,B1 の動画` を足したもの。

- `sources.py` に `--tilt-faceless 向き,yaw,B2 の動画,B1 の動画` を足した。向きと yaw が同じ `--tilt` のフレームに `fl`・`flg` を付ける。付けない上下の動画は 007 の作り方になる (1 つの束の中で混ぜられる)

## 009 の密な対応をかける

009 の `densify.py` (単体ごとのメッシュを 6px おきの格子に置き換え、残りのずれを DIS のフローで足す) を、今の 35 キーの束にそのままかけた。API は使わない。

```bash
D=experiments/007-face-driven-avatar/out
uv run experiments/009-dense-flow/build/densify.py --bundle $D/010/bundle --out $D/010-flow/bundle
uv run experiments/009-dense-flow/build/densify.py --bundle $D/bundle --out $D/007-flow/bundle
```

キーの間の向き (`capture.py --set between`) を、5 つの束で比べた (`media/viewer-between-flow.jpg`。左から 007、010、007 + 密な対応、010 + 密な対応、009 の採用 (101 キー + 密な対応))。

- 密な対応で、頭の外形と前髪の二重の線は減る。007 と 010 のどちらにも同じように効く
- それでも 009 の採用の束のほうが線がはっきりしている。009 は上下の段 (pitch ±10, ±20) がすべて 5° おきのキーで、混ぜる 2 つのキーの差がもともと小さい。35 キーの束は上下のキーが 5 つの向きにしか無い
- ビューアの「束 (土台の作り方)」に、007 + 密な対応、010 + 密な対応、009 の採用の束を足した

~~結論 (2026-12-14): のっぺらぼうの土台はやめ、009 の採用の束 (101 キー + 密な対応) の組み方を流れにする (`wiki/ideas/staged-build-flow.md`)。ビューアの既定の束も 009 の採用の束にした。~~

**取り消し (2026-12-14)**: 下の崩れは、のっぺらぼうの土台という作り方の欠点ではなかった。土台の作り方は決まっていない ([段に分けて自動で確かめる作り方](../../wiki/ideas/staged-build-flow.md))。背景・肌の色と頬の線は、動画編集が画面全体を描き直したため (部品の周りだけ元の絵に重ねれば避けられる見込み、未検証)。輪郭の二重は 35 キーしか無いためで、101 キーの A と同じ条件では比べていない。

上下左右に 7.5° おきに歩いた絵 (`capture.py --set walk`、`media/viewer-walk-abe.jpg`) で見ると、010 の束 (E) には密な対応では直らない崩れがある。

- 背景が四角く灰色に見え、首を振ると四角ごと動く。FLUX Video Edit の出力は背景が 254 → 248 程度に暗くなり、白いページとの差が見える。35 キーの束は 007 の上下の動画も背景が 248 程度で、B にも同じ四角が出る
- 肌の色が変わる。頬の下の肌は 007 の土台で (252, 236, 221)、010 の土台で (243, 226, 210) 程度。動画編集が全体の色を少し暗く、赤寄りにした
- 頬の線 (斜線の点) が消え、大きな頬紅に置き換わった。顔の部品を消す編集が、頬の線も部品として消した。007 の土台は目、眉、口だけを消すので頬の線が残る
- pitch ±15 や yaw ±37.5 で輪郭が二重になる。上下のキーが 5 つの向きにしか無いのが原因で、A (101 キー) には出ない

## 残っている問題

- 頬の線が消える。案: 元の絵 − B1 のうち、目・眉・口の外の暗い所を「頬の記号」の層にする。または頬の線を値で描く部品にする
- 肌の色が元の絵と少しずれる。土台はすべて B2 なので継ぎ目は出ないが、元の絵と並べると違って見える
- 目の検出が外れたキーでは、目も眉も描かれない (yaw ±60 の遠い側)
- ~~上下の動画 (007-tilt-*) は編集していない~~ → 10 本すべて編集した (上の「上下の動画も編集する」)
- B1 と B2 を別々に作ると、上下の動画では髪の描き方が変わる。今は 007 の眼鏡の層の近くに限ることでしのいでいる。B1 から B2 を作れれば (2 回つなげる編集) この差は出ないはず (未確認)
- `prompts/video-remove-glasses.txt` (B1 から B2 を作るプロンプト) は、2 回つなげる編集ができなかったので使っていない
