# 手順書: 参照画像を差し替えてアバターを作り直す

キャラの 1 枚絵 (服や眼鏡の有無を変えたもの) から、007 のビューアで動かせる束 (bundle) を作る。
流れは「参照画像 → 360° 回転動画 → 眼鏡を消した回転動画 → sources / layers / bundle → ビューアで確認」。

## 完了の条件

次の 3 つがそろえば完了。

1. `experiments/007-face-driven-avatar/out/<name>/bundle/manifest.json` がある
2. `experiments/007-face-driven-avatar/out/<name>/sheet-viewer-basic.jpg` と `sheet-viewer-tilt.jpg` がある
3. ブラウザで `http://localhost:8123/experiments/007-face-driven-avatar/?bundle=out/<name>/bundle/manifest.json` を開くと、
   右側の情報欄に「キー 25 枚 (yaw -60〜60°)」と出て、キャラが表示される

途中で止める終わり方 (下の各手順の「止める」) に当たったら、そこで止めて、どの手順のどの観察で止めたかを記録する。

## 値の決め方

| 値 | 決め方 | 使う所 |
| --- | --- | --- |
| `<name>` | 実行する人が決める。英小文字・数字・ハイフンだけの短い名前 (例: `yokko-hoodie`) | 出力先 `out/<name>`、動画のファイル名 |
| `<change>` | 実行する人が決める。元の絵から何を変えるか (例: 「ピンクのシャツを紺のパーカーにする」) | 手順 1 のプロンプト |
| `<ref>` | 手順 1 で決まる。参照画像のパス | 手順 2 |
| `<orbit>` | 手順 2 で決まる。`imgs/<name>-orbit.mp4` | 手順 3, 4 |
| `<orbit-ng>` | 手順 3 で決まる。眼鏡を消した回転動画のパス | 手順 4 |
| 眼鏡の有無 | 手順 1 の参照画像を見て決まる | 手順 3 の分かれ道 |

## 前提

参照画像は次を満たすこと。外れると layers.py / bundle.py が部品を見つけられない。

- 正方形、白い背景、バストアップ。`imgs/yokko-gen.png` と同じ構図 (頭が画面の上半分に大きく入る)
- 黒く太い線画、平らな塗り
- 瞳が黒い楕円 (線より太い黒のかたまり)
- 髪は茶色で、画面右に肩へ垂れるおさげがある (おさげは色で見つけている。髪の色を変えるとおさげは揺れなくなるが、他は動く)

費用 (OpenRouter): 手順 1 が約 $0.14、手順 3 (眼鏡あり) が約 $0.09。手順 2 は HF Space で、OpenRouter の費用はかからない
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

## 手順 5: ビューアで確かめる

```bash
AVATAR_OUT=out/<name> uv run experiments/007-face-driven-avatar/build/capture.py --set all
```

`out/<name>/sheet-viewer-basic.jpg`, `sheet-viewer-detail.jpg`, `sheet-viewer-tilt.jpg` ができる。開いて次を確かめる。

- basic: 9 コマすべてにキャラが出ていて、左右の向き・口の開き・閉じ目・ウインクが見出しのとおりになっている。口や輪郭が二重になっていない
- tilt: 「眼鏡なし」のコマで眼鏡が消えている (眼鏡なしの絵ならどのコマにも眼鏡が無い)

満たさなければ、どのコマが違うかを記録して止める。

最後に、ブラウザで次を開く。

```text
http://localhost:8123/experiments/007-face-driven-avatar/?bundle=out/<name>/bundle/manifest.json
```

右側の情報欄に「キー 25 枚 (yaw -60〜60°)」と出て、キャラが首を振っていれば完了。

## やり直すとき

- 手順 4 は何度でもやり直せる。ただし **`sources.py` は `out/<name>/frames/` にフレームがあると展開し直さない**。
  手順 2 か 3 で動画を作り直したときは、`out/<name>/frames/` を消してから 4-1 を実行する
- `bundle.py` は毎回 `out/<name>/bundle/` を消して作り直す。`layers.py` は `out/<name>/layers/` を上書きする
- 手順 1 と 3 は実行のたびに費用がかかる。生成の記録 (モデル・プロンプト・費用) は出力の横の `.json` と `outputs/log.jsonl` に残る
- 公開バケットに置いた動画を取り下げるときは次を実行する。眼鏡を消した動画を作り終えた後なら、取り下げても手順 4 以降に影響しない

  ```bash
  gcloud storage rm gs://pokutuna-public/moemoe-avatar2d/<name>-orbit.mp4
  ```

- `gen_image.py` / `gen_video.py` が `401` で失敗したら API キーが無効 (期限切れなど)。OpenRouter でキーを作り直して `.env` を更新し、共通の準備からやり直す
- `out/` は gitignore されているので、作った束はコミットされない
