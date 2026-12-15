# 手順書: 参照画像を差し替えてアバターを作り直す

キャラの 1 枚絵 (服や眼鏡の有無を変えたもの) から、007 のビューアで動かせる束 (bundle) を作る。
流れは「参照画像 → 360° 回転動画 → 眼鏡を消した回転動画 → sources / layers / bundle → ビューアで確認」。

## 完了の条件

次の 3 つがそろえば完了。

1. `experiments/007-face-driven-avatar/out/<name>/bundle/manifest.json` がある
2. `experiments/007-face-driven-avatar/out/<name>/sheet-viewer-basic.jpg` と `sheet-viewer-tilt.jpg` がある
3. ブラウザで `http://localhost:8123/experiments/007-face-driven-avatar/?bundle=out/<name>/bundle/manifest.json` を開くと、
   右側の情報欄に「キー 25 枚 (yaw -60〜60°)」と出て、キャラが表示される

上下の向き (pitch) のキーも作るときは、手順 6 まで実行する。そのときは 3 の「キー 25 枚 (yaw -60〜60°)」が
「キー 35 枚 (yaw -60〜60°, pitch -20〜20°)」になり、`sheet-viewer-pitch.jpg` もそろえば完了。
手順 6 を実行するかは依頼の時点で決めておく (費用が手順 1〜3 の数十倍かかる)。

途中で止める終わり方 (下の各手順の「止める」) に当たったら、そこで止めて、どの手順のどの観察で止めたかを記録する。

## 値の決め方

| 値 | 決め方 | 使う所 |
| --- | --- | --- |
| `<name>` | 実行する人が決める。英小文字・数字・ハイフンだけの短い名前 (例: `yokko-hoodie`) | 出力先 `out/<name>`、動画のファイル名 |
| `<change>` | 実行する人が決める。元の絵から何を変えるか (例: 「ピンクのシャツを紺のパーカーにする」) | 手順 1 のプロンプト |
| `<ref>` | 手順 1 で決まる。参照画像のパス | 手順 2 |
| `<orbit>` | 手順 2 で決まる。`imgs/<name>-orbit.mp4` | 手順 3, 4 |
| `<orbit-ng>` | 手順 3 で決まる。眼鏡を消した回転動画のパス | 手順 4 |
| 眼鏡の有無 | 手順 1 の参照画像を見て決まる | 手順 3, 6 の分かれ道 |
| `<looks>` | 手順 6 で、`<ref>` を見て英語で書く。眼鏡と服 (例: `thin black glasses and a navy hoodie`、眼鏡なしなら `a navy hoodie`) | 手順 6 のプロンプト |

## 前提

参照画像は次を満たすこと。外れると layers.py / bundle.py が部品を見つけられない。

- 正方形、白い背景、バストアップ。`imgs/yokko-gen.png` と同じ構図 (頭が画面の上半分に大きく入る)
- 黒く太い線画、平らな塗り
- 瞳が黒い楕円 (線より太い黒のかたまり)
- 髪は茶色で、画面右に肩へ垂れるおさげがある (おさげは色で見つけている。髪の色を変えるとおさげは揺れなくなるが、他は動く)

費用 (OpenRouter): 手順 1 が約 $0.14、手順 3 (眼鏡あり) が約 $0.09、手順 6 が約 $5.2 (眼鏡なしの絵なら約 $4.0。作り直しがあれば増える)。手順 2 は HF Space で、OpenRouter の費用はかからない
(ブラウザでログインしている HF アカウントの ZeroGPU 割り当てを使う)。

## 共通の準備

以下のコマンドはすべてリポジトリのルートで実行する。

```bash
set -a; . ./.env; set +a
```

- `.env` に `OPENROUTER_API_KEY` が入っていること。手順 1 と 3 で使う
- 静的サーバをリポジトリのルートで動かしておく。`curl -sI http://localhost:8123/` が `200` を返せば動いている。返さなければ、別の端末で次を実行する

```bash
python3 -m http.server 8123
```

- build スクリプトの出力先は環境変数 `AVATAR_OUT` で決まる (007 のディレクトリからの相対パス)。手順 4 と 5 では必ず `AVATAR_OUT=out/<name>` を付ける。付け忘れると既定の `out/` (今の束) を上書きする

## 手順 1: 参照画像を作る

元の絵 `imgs/yokko-gen.png` を、変えたい所だけ変えた絵にする。

すでに条件を満たす参照画像があるときは、それを `<ref>` としてこの手順を飛ばす。

```bash
uv run tools/gen_image.py -m google/gemini-3-pro-image -i imgs/yokko-gen.png --name <name> \
  --prompt "Edit this illustration: <change>. Keep everything else exactly the same: the pose, framing, face, eyes, glasses, hair, ponytail, line art style, colors and the plain white background. Square image."
```

- 出力は `outputs/images/<日時>-<name>.png`。コマンドの最後に出るパスを `<ref>` とする
- 眼鏡を外した版を作るときは `<change>` を「remove the glasses」にし、プロンプトの「glasses,」を消す

確認: `<ref>` を開き、次をすべて満たすこと。

- 前提の各項目
- 顔・髪・おさげの形が元の絵と同じで、`<change>` で頼んだ所だけが変わっている

満たさなければ、同じコマンドをもう一度実行する (結果は毎回変わる)。3 回続けて満たさなければ止める。

眼鏡の有無をここで記録する (`<ref>` に眼鏡が描かれているか)。

## 手順 2: 360° 回転動画を作る

ブラウザで HF Space [pablodawson/minimax-h3-360-orbit](https://huggingface.co/spaces/pablodawson/minimax-h3-360-orbit) を開く。
HF にログインした状態で使う (ZeroGPU の割り当てはログインしたアカウントに付く)。

設定:

| 項目 | 値 |
| --- | --- |
| 先頭の画像 (first frame) | `<ref>` |
| 末尾の画像 (last frame) | `<ref>` (先頭と同じ) |
| 解像度 | 768×768 |
| フレーム数 | 73 |
| ステップ | 28 |
| LoRA 強度 | 1.0 |
| プロンプト | 下のテキスト (学習時のキャプションそのまま) |

```text
One frozen instant. Only the camera moves. In a continuous 360 orbit. Preserve every person and object in exactly the same world position, orientation, shape and pose throughout the shot. Airborne objects remain suspended at the captured height and angle: no wobbling, shaking, spinning, drifting, falling or continued action. Keep faces, hands, clothing, liquids and the background motionless while retaining their natural appearance. Camera parallax is the only source of apparent movement. No cuts, zoom, morphing or added objects.
```

生成は 2 分ほどかかる。できた動画をダウンロードし、`imgs/<name>-orbit.mp4` に置く。これが `<orbit>`。

確認 1: 次のコマンドの出力が `768,768,73` であること。

```bash
ffprobe -v error -select_streams v -count_frames -show_entries stream=width,height,nb_read_frames -of csv=p=0 imgs/<name>-orbit.mp4
```

違っていたら、Space の設定を表と見比べて作り直す。

確認 2: 動画を再生し、次を満たすこと。

- カメラがキャラの周りを 1 周して正面に戻る
- 正面から左右 60° くらいまでの間で、顔・眼鏡・おさげが崩れていない

満たさなければ、Space でもう一度生成する。3 回続けて満たさなければ止める。

回る向きを見る。再生を始めた直後に、キャラの顔が画面の左と右のどちらを向いていくかで分かれる。

- 左を向いていく: そのまま手順 3 へ (sources.py はこの向きを前提にしている)
- 右を向いていく: 逆再生にして置き換える。先頭と末尾がどちらも正面なので、逆にしても正面から始まる

  ```bash
  ffmpeg -v error -i imgs/<name>-orbit.mp4 -vf reverse -an imgs/<name>-orbit-rev.mp4 && mv imgs/<name>-orbit-rev.mp4 imgs/<name>-orbit.mp4
  ```

  その後、確認 1 の `ffprobe` をもう一度実行し、`768,768,73` であることを確かめる

## 手順 3: 眼鏡を消した回転動画を作る

手順 1 で記録した眼鏡の有無で分かれる。

### 眼鏡なしの絵のとき

この手順は何もしない。`<orbit-ng>` は `<orbit>` と同じパス (`imgs/<name>-orbit.mp4`) にする。手順 4 へ。

### 眼鏡ありの絵のとき

動画編集モデル (FLUX Video Edit) は入力動画を https の URL でしか受け取らない。そのため回転動画を公開バケットに置く。
**この操作で回転動画は誰でも読める URL になる。**

1. gcloud にログインしていることを確かめる。`gcloud auth list` の `ACTIVE` の列に `*` の付いた行があればよい。無ければ `gcloud auth login` を実行してから進む

2. アップロードする。

   ```bash
   gcloud storage cp imgs/<name>-orbit.mp4 gs://pokutuna-public/moemoe-avatar2d/<name>-orbit.mp4
   ```

3. 公開されたかを確かめる。

   ```bash
   curl -sI https://storage.googleapis.com/pokutuna-public/moemoe-avatar2d/<name>-orbit.mp4 | head -1
   ```

   - `200` を含む行が出たら 4 へ
   - `403` などが出たら、そのオブジェクトだけ公開にする。その後もう一度 3 の `curl` を実行する

     ```bash
     gcloud storage objects update gs://pokutuna-public/moemoe-avatar2d/<name>-orbit.mp4 --add-acl-grant=entity=AllUsers,role=READER
     ```

     このコマンドがエラーになる、または実行後も `200` にならないときは止める (バケットの設定を変える必要があり、この手順の範囲外)

4. 眼鏡を消す (約 $0.09、数分かかる)。

   ```bash
   uv run tools/gen_video.py -m black-forest-labs/flux-video-edit \
     -v https://storage.googleapis.com/pokutuna-public/moemoe-avatar2d/<name>-orbit.mp4 \
     --prompt-file experiments/006-ai-part-removal/prompts/video-glasses.txt --name <name>-noglasses
   ```

   出力は `outputs/videos/<日時>-<name>-noglasses.mp4`。コマンドの最後に出るパスを `<orbit-ng>` とする。

確認 1: 手順 2 の確認 1 と同じ `ffprobe` を `<orbit-ng>` に実行し、出力が `768,768,73` であること。
フレーム数が違うと、元の動画とフレームの番号が合わず、眼鏡の層が作れない。違っていたら止める。

確認 2: `<orbit-ng>` を再生し、全フレームで眼鏡 (枠とつる) が消えていて、瞳・髪・服が元の動画と同じであること。
眼鏡が残るフレームや、瞳が描き変わったフレームがあれば 4 をもう一度実行する。2 回続けて満たさなければ止める。

## 手順 4: 束を作る

### 4-1. フレームを展開し、瞳と口の位置のヒントを確かめる

```bash
AVATAR_OUT=out/<name> uv run experiments/007-face-driven-avatar/build/sources.py --orbit <orbit> --orbit-ng <orbit-ng>
```

出力の最後が `clips: ['orbit-left', 'orbit-right'], keys/clip: 17` であること。

正面のフレームに、ヒントの位置 (既定: 瞳 `266,385` と `490,385`、口 `370,515`) を赤い十字で描いて確かめる。

```bash
uv run --with pillow python -c "
from PIL import Image, ImageDraw
p = 'experiments/007-face-driven-avatar/out/<name>/frames/orbit/0000.png'
im = Image.open(p).convert('RGB'); d = ImageDraw.Draw(im)
for x, y in [(266, 385), (490, 385), (370, 515)]:
    d.line([(x-15, y), (x+15, y)], fill='red', width=3); d.line([(x, y-15), (x, y+15)], fill='red', width=3)
im.save('experiments/007-face-driven-avatar/out/<name>/hints.png')"
```

`out/<name>/hints.png` を開いて見る。

- 3 つの十字がそれぞれ、画面左の瞳・画面右の瞳・口の線の上か、そのすぐ近く (瞳 1 つぶん以内) にあれば、4-2 へ
- 離れていたら、`0000.png` で瞳の中心と口の中心の座標 (x, y) を測り、4-1 の `sources.py` を次のように付けて実行し直す。
  その後、上のコマンドの座標も同じ値に変えて `hints.png` を作り直し、もう一度見る

  ```bash
  AVATAR_OUT=out/<name> uv run experiments/007-face-driven-avatar/build/sources.py --orbit <orbit> --orbit-ng <orbit-ng> \
    --eyes "<左の瞳のx>,<y>;<右の瞳のx>,<y>" --mouth "<口のx>,<y>"
  ```

### 4-2. 層に分ける

```bash
AVATAR_OUT=out/<name> uv run experiments/007-face-driven-avatar/build/layers.py
AVATAR_OUT=out/<name> uv run experiments/007-face-driven-avatar/build/sheet.py
```

`layers.py` は 1 フレームごとに 1 行出す。`pose=[0.0, 0.0]` から `pose=[±60.0, 0.0]` までの行について確認する。

- `eyes=oo` (瞳が 2 つ) であること。ただし |yaw| が 55 以上の行は、奥の目が隠れるので `eyes=o-` か `eyes=-o` でもよい
- `mouth=o` であること
- 眼鏡ありの絵のときは `glasses=` の数が 0 より大きいこと。眼鏡なしの絵のときは 0 であること
- 最後の行 `keys N, debris px total M, keys with debris K, ...` を記録する (消した跡の汚れ。いまのキャラでは 109 キーのうち K=3)。K が N の 1 割を超えたら、`debris=` の大きい行の `out/<name>/layers/<id>/debris.png` (汚れの画素) と `base.jpg` を README の「残っている問題」に記録して先へ進む。止めない

`out/<name>/sheet-layers.jpg` を開く。各行は左から「元 / 土台 / 土台+瞳+眼鏡 / 土台+眼鏡 / 眼鏡だけ」。

- 2 列めの土台で、瞳と口が消えている
- 3 列めが 1 列めとほぼ同じに見える
- 5 列めに眼鏡の枠だけが出ていて、髪の線や瞳が混ざっていない (眼鏡なしの絵なら 5 列めは白)

満たさない行があれば、4-1 のヒントを見直して 4-1 から実行し直す。ヒントが合っているのに満たさなければ止める
(絵が前提を外れている。原因の当たりは [004](../004-orbit-eye-part/README.md) と [006](../006-ai-part-removal/README.md) の README にある)。

### 4-3. 束にまとめる

```bash
AVATAR_OUT=out/<name> uv run experiments/007-face-driven-avatar/build/bundle.py --max-yaw 60
```

出力の最後が `25 keys, 24 simplices -> .../out/<name>/bundle` であること。

中身を数える。

```bash
jq '{keys: (.keys|length), ponytail: ([.keys[]|select(.ponytail)]|length), glasses: ([.keys[]|select(.glasses)]|length), mouth: ([.keys[]|select(.mouth)]|length)}' experiments/007-face-driven-avatar/out/<name>/bundle/manifest.json
```

- `keys` と `mouth` が 25
- `glasses` が、眼鏡ありの絵なら 25、眼鏡なしの絵なら 0
- `ponytail` が 25。0 のときはおさげが揺れないだけで、ほかは動く。髪の色を変えた絵ならそのまま進む。変えていないのに 0 なら止める

続けて、表情で動かす眉を測って土台から消す。`bundle.py` を実行し直したら、これも毎回実行し直す。

```bash
AVATAR_OUT=out/<name> uv run experiments/007-face-driven-avatar/build/brows.py --sheet
```

出力の 1 行目が `眉 <本数> 本 / キー <キーの数>` であること。続く `見つからない:` の行は前髪に隠れた眉なので、そのまま進む。
本数が 0 のときは表情で眉が動かないだけで、ほかは動く (眉が前髪の線とつながって描かれた絵など)。
`out/<name>/sheet-brows.jpg` で、左の赤く塗った所が眉であり、右の絵で眉が消えていることを確かめる。
眉でない所 (前髪の線、眼鏡の枠) が赤ければ、表情で線が動いて見えるだけで束はそのまま使える。

## 手順 5: ビューアで確かめる

```bash
AVATAR_OUT=out/<name> uv run experiments/007-face-driven-avatar/build/capture.py --set all
```

`out/<name>/sheet-viewer-basic.jpg`, `sheet-viewer-detail.jpg`, `sheet-viewer-tilt.jpg` ができる。開いて次を確かめる。

- basic: 9 コマすべてにキャラが出ていて、左右の向き・口の開き・閉じ目・ウインクが見出しのとおりになっている。口や輪郭が二重になっていない
- tilt: 「眼鏡なし」のコマで眼鏡が消えている (眼鏡なしの絵ならどのコマにも眼鏡が無い)
- expr (`sheet-viewer-expr.jpg`): 列の見出し (neutral, smile, angry, jito, sad) のとおりに目と口が変わっている。眉が二重に見えるコマや、眉が動かないコマがあっても、表情の値が絵に合っていないだけなので止めない

満たさなければ、どのコマが違うかを記録して止める。

最後に、ブラウザで次を開く。

```text
http://localhost:8123/experiments/007-face-driven-avatar/?bundle=out/<name>/bundle/manifest.json
```

右側の情報欄に「キー 25 枚 (yaw -60〜60°)」と出て、キャラが首を振っていれば完了。

## 手順 6 (上下のキーを作るときだけ): 上・下を向く動画からキーを足す

回転動画の 5 つのフレーム (yaw 0, ±15, ±30°) を先頭に固定し、上を向く動画と下を向く動画を 1 本ずつ、計 10 本作る。
各動画の 72 番のフレーム (3 秒目) が pitch ±20° のキーになる。

| 回転動画のフレーム | 0 | 3 | 6 | 66 | 69 |
| --- | --- | --- | --- | --- | --- |
| yaw (`--tilt` の 2 つめの値) | 0 | -15 | -30 | 30 | 15 |

6-1 で設定するシェル変数 `D` と `O` を 6-6 まで使う (端末を開き直したら 6-1 の 1 行目を実行し直す)。`<NN>` は上の表のフレーム番号の 2 桁 (00, 03, 06, 66, 69)、`<dir>` は `up` か `down`。

### 6-1. 先頭の画像とプロンプトを用意する

```bash
D=experiments/007-face-driven-avatar; O=$D/out/<name>
mkdir -p $O/src $O/prompts $O/videos/trim $O/videos/ng
for n in 00 03 06 66 69; do cp $O/frames/orbit/00$n.png $O/src/f$n.png; done
for f in tilt-up-keep tilt-down tilt-up-fl; do sed 's/thin black glasses and a pink shirt/<looks>/' $D/prompts/$f.txt > $O/prompts/$f.txt; done
```

確認: `rg -n 'girl with brown hair' $O/prompts/` が 3 行出て、どの行も `pink shirt` ではなく `<looks>` の文になっていること。

### 6-2. 動画を作る (1 本 $0.40、1 分ほど)

10 本それぞれについて実行する。`up` のときは `<prompt>` を `tilt-up-keep`、`down` のときは `tilt-down` にする。

```bash
uv run tools/gen_video.py -m minimax/hailuo-3-max --resolution 768p --duration 5 --no-audio \
  --first-frame $O/src/f<NN>.png --prompt-file $O/prompts/<prompt>.txt --name <name>-tilt-<dir>-f<NN> -o $O/videos
```

出力は `$O/videos/<日時>-<name>-tilt-<dir>-f<NN>.mp4`。各動画を再生し、3 秒目の時点で次をすべて満たすこと。

1. 上 (または下) を向いている。あごの下が見える (下なら頭頂が見える)
2. 左右の向きが先頭の画像と同じ。鼻と眼鏡の中央 (眼鏡なしなら両目の中央) の横の位置が、先頭からほぼ動いていない
3. 目の描き方が先頭の画像と同じ (黒い楕円の瞳。白目やまつげが無い)
4. 体・肩が動いていない

- すべて満たす: 6-3 へ
- 2 を満たさない: 同じコマンドをもう一度実行する。2 回続けて満たさず、それが `up` の `f00` なら下の「正面の上向きの作り直し」へ。ほかの動画ならその 1 本は使わない (6-6 の `--tilt` から外す)
- 3 だけを満たさない: そのまま 6-3 へ進み、6-5 で直す
- 1 か 4 を満たさない: もう一度実行する。2 回続けて満たさなければ、その 1 本は使わない

正面の上向きの作り直し (`up` の `f00` だけ、約 $0.71): 上を向いた正面の静止画を作り、先頭 + 末尾の画像として渡す。
`hailuo-3-max` は先頭と末尾の両方を渡すと断られるので `minimax/hailuo-3` を使う。

```bash
uv run tools/gen_image.py -m google/gemini-nano-banana-2.1 -i $O/src/f00.png --prompt-file $D/prompts/up-front-last.txt \
  --aspect-ratio 1:1 --name <name>-up-front-last -o $O/images
uv run --with pillow python -c "from PIL import Image; import sys; Image.open(sys.argv[1]).convert('RGB').resize((768,768), Image.LANCZOS).save(sys.argv[2])" <出力の画像> $O/src/up-front-last.png
uv run tools/gen_video.py -m minimax/hailuo-3 --resolution 2K --duration 5 --no-audio \
  --first-frame $O/src/f00.png --last-frame $O/src/up-front-last.png --prompt-file $O/prompts/tilt-up-fl.txt --name <name>-tilt-up-f00 -o $O/videos
```

`up-front-last.png` が正面を向いていない (左右非対称) なら 1 つめのコマンドからやり直す。できた動画を上の 1〜4 で確かめ、2 を満たさなければ止める。

### 6-3. 80 フレームに切り詰める

FLUX Video Edit は 81 フレームまでしか返さないので、入力を先頭 80 フレームにそろえる (2K の動画も 768 に縮める)。

```bash
ffmpeg -v error -y -i <6-2 の動画> -frames:v 80 -an -vf scale=768:768:flags=lanczos -c:v libx264 -crf 14 -pix_fmt yuv420p $O/videos/trim/<name>-tilt-<dir>-f<NN>.mp4
```

確認: 手順 2 の確認 1 の `ffprobe` を各ファイルに実行し、`768,768,80` であること。

### 6-4. 眼鏡を消す

- 眼鏡なしの絵: 何もしない。6-6 の眼鏡なしの動画には trim の動画と同じパスを渡す
- 眼鏡ありの絵: 手順 3 の 2〜4 と同じことを、trim の各動画に行う。公開先は `gs://pokutuna-public/moemoe-avatar2d/<name>-tilt-<dir>-f<NN>.mp4`、
  `gen_video.py` の `--name` は `<name>-tilt-<dir>-f<NN>-ng`、`-o $O/videos/ng` を付ける (1 本 $0.12)。
  **公開バケットに置いた動画は誰でも読める URL になる**

確認: 出力の各動画で、`ffprobe` のフレーム数が 73 以上で、眼鏡が消えていて、瞳・髪・服が元と同じであること。
満たさなければその 1 本だけ作り直す。2 回続けて満たさなければ、その向きの動画は使わない (6-6 の `--tilt` から外す)。

### 6-5. 目の描き方が変わった動画を直す (6-2 で 3 だけを満たさなかった動画があるときだけ)

72 番のフレームだけを、画像編集で元の目の描き方に直して差し替える。0〜71 番はそのまま使う。動画 1 本につき次を実行する (約 $0.06 × 2)。

```bash
F=$O/fix/<dir>-f<NN>; mkdir -p $F/o $F/n
ffmpeg -v error -i $O/videos/trim/<name>-tilt-<dir>-f<NN>.mp4 -start_number 0 $F/o/%04d.png
ffmpeg -v error -i <6-4 の眼鏡なしの動画> -start_number 0 $F/n/%04d.png
uv run tools/gen_image.py -m google/gemini-nano-banana-2.1 -i $F/o/0072.png -i $O/src/f<NN>.png \
  --prompt-file $D/prompts/upfront-eyes.txt --aspect-ratio 1:1 --name <name>-eyes-<dir>-f<NN> -o $O/images
```

出力の画像を開き、目が黒い楕円 (白目・まつげなし) になっていて、顔の向き・位置・眼鏡がほかは変わっていないこと。
変わっていたら gen_image をもう一度実行する。3 回続けて満たさなければ、その動画は使わない。

満たしたら 768 に縮めて 72 番と差し替える。

```bash
uv run --with pillow python -c "from PIL import Image; import sys; Image.open(sys.argv[1]).convert('RGB').resize((768,768), Image.LANCZOS).save(sys.argv[2])" <出力の画像> $F/o/0072.png
```

眼鏡なしの 72 番を作る。

- 眼鏡なしの絵: `cp $F/o/0072.png $F/n/0072.png`
- 眼鏡ありの絵: 次を実行し、眼鏡だけが消えて、まつげが足されていないことを確かめてから、上と同じ縮小のコマンドで `$F/n/0072.png` に保存する

  ```bash
  uv run tools/gen_image.py -m google/gemini-nano-banana-2.1 -i $F/o/0072.png \
    --prompt-file $D/prompts/remove-glasses-still.txt --aspect-ratio 1:1 --name <name>-eyes-<dir>-f<NN>-ng -o $O/images
  ```

73 フレームの動画にまとめる。6-6 ではこの 2 本を trim と ng の動画の代わりに渡す。

```bash
ffmpeg -v error -y -framerate 24 -i $F/o/%04d.png -frames:v 73 -c:v libx264 -crf 14 -pix_fmt yuv420p $F/fixed.mp4
ffmpeg -v error -y -framerate 24 -i $F/n/%04d.png -frames:v 73 -c:v libx264 -crf 14 -pix_fmt yuv420p $F/fixed-ng.mp4
```

### 6-6. 束を作り直す

手順 4-1 の `sources.py` のコマンドに、使う動画ごとに `--tilt <dir>,<yaw>,<動画>,<眼鏡なしの動画>` を足して実行する。
`<yaw>` は 6 の表の値。例 (正面の上向き):

```bash
AVATAR_OUT=out/<name> uv run $D/build/sources.py --orbit <orbit> --orbit-ng <orbit-ng> \
  --tilt up,0,$O/videos/trim/<name>-tilt-up-f00.mp4,$O/videos/ng/<日時>-<name>-tilt-up-f00-ng.mp4 \
  --tilt down,0,... (残りの本数ぶん)
```

4-1 で `--eyes` `--mouth` を付けたなら、ここでも同じ値を付ける。

確認: `jq -c '[.clips[].name]' $O/sources.json` に、`orbit-left`, `orbit-right` と、渡した本数ぶんの `tilt-up+0` のような名前が出ること。

続けて 4-2 の `layers.py` と `sheet.py`、4-3 の `bundle.py`、手順 5 の `capture.py` をそのまま実行する。

- `bundle.py` の出力の最後が `<25 + 使った動画の本数> keys` であること (10 本すべてなら `35 keys, 56 simplices`)
- `out/<name>/sheet-viewer-pitch.jpg` を開く。1 段目の 3 コマが上向き、3 段目の 3 コマが下向きで、顔が二重に透けていないこと。
  「範囲外」と書いたコマ (|yaw| > 30 で上下を付けたもの) は二重に透けてもよい (キーが無い範囲)
- 二重に透けるコマがあれば記録する。それ以上の対処はこの手順の範囲外 (README の「残っている問題」)

最後に、カメラで顔を止めたときの線のちらつきを測る (30 分ほど。8123 の静的サーバが動いていること)。

```bash
AVATAR_OUT=out/<name> uv run experiments/007-face-driven-avatar/build/flicker.py \
  --url http://localhost:8123/experiments/007-face-driven-avatar/
```

出力の最後の行 `hold pops/s P (simplex switches S), sweep spike max R, move rough M spike max V` を記録し、次を確かめる。
この手順の束は単体ごとに別のメッシュを持つので、ビューアは単体の遊び (`simplexHold`) を入れて描く。
目安は同じ作りの束 (`experiments/009-dense-flow/out/orbit-keys-yaw-dist`) で測った値 (P 0.05、S 0、M 0.546。遊びも溶かしも無い描き方では P 9.72、S 435)。

- S が 0
- P が 3 未満

満たさなければ、値と `out/<name>/flicker.jpg` (一番ちらついたコマの前後) を記録する。それ以上の対処はこの手順の範囲外

## やり直すとき

- 手順 4 は何度でもやり直せる。ただし **`sources.py` は `out/<name>/frames/` にフレームがあると展開し直さない**。
  手順 2 か 3 で動画を作り直したときは、`out/<name>/frames/` を消してから 4-1 を実行する
- `bundle.py` は毎回 `out/<name>/bundle/` を消して作り直す。`layers.py` は `out/<name>/layers/` を上書きする
- 手順 1 と 3 は実行のたびに費用がかかる。生成の記録 (モデル・プロンプト・費用) は出力の横の `.json` と `outputs/log.jsonl` に残る
- 公開バケットに置いた動画を取り下げるときは次を実行する。眼鏡を消した動画を作り終えた後なら、取り下げても手順 4 以降に影響しない

  ```bash
  gcloud storage rm gs://pokutuna-public/moemoe-avatar2d/<name>-orbit.mp4
  ```

  手順 6 で置いた動画も同じく、眼鏡なしの動画を作り終えた後なら取り下げてよい (`gcloud storage rm 'gs://pokutuna-public/moemoe-avatar2d/<name>-tilt-*.mp4'`)
- 手順 6 で動画を作り直したときは、`out/<name>/frames/tilt-<dir><yaw>` と `tilt-<dir><yaw>-ng` (例: `tilt-up+0`) を消してから 6-6 を実行する

- `gen_image.py` / `gen_video.py` が `401` で失敗したら API キーが無効 (期限切れなど)。OpenRouter でキーを作り直して `.env` を更新し、共通の準備からやり直す
- `out/` は gitignore されているので、作った束はコミットされない
