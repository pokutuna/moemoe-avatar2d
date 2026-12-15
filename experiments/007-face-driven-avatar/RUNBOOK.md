# 手順書: 参照画像からアバターの束を作る

キャラの 1 枚絵から、007 のビューアで動かせる束 (bundle) を作る。キャラは 2 通りある。

- **yokko の着せ替え**: 元の絵 `imgs/yokko-gen.png` の服や眼鏡の有無を変えたもの
- **別のキャラ**: yokko とは別のキャラ。そのキャラの絵 (三面図など) が 1 枚あればよい

流れは「参照画像 → 360° 回転動画 → 眼鏡を消した回転動画 → sources / 瞳のマスク / layers / bundle (まばらなメッシュの束) →
密なメッシュの束 → 全キーで 1 つのメッシュを共有する束 → ビューアと数で確かめる」。

最後に作る**共有メッシュの束**は、全キーが 1 つの格子を共有する束 (009 の 6、[wiki](../../wiki/ideas/shared-canonical-mesh.md))。
向きの三角形 (単体) の境で形が跳ばないので、カメラで顔を動かしたときに線が滑らかに動く。途中のまばらな束と密な束は、
共有メッシュの束を作るための材料で、手順 7 で比べる相手にも使う。

## 完了の条件

次の 4 つがそろえば完了。

1. `experiments/007-face-driven-avatar/out/<name>-shared/bundle/manifest.json` があり、
   `jq -c .shared_mesh` が `null` でない値 (`{"root":…,"step":6,"refine":6}`) を出す
2. `experiments/007-face-driven-avatar/out/<name>-shared/` に `sheet-viewer-basic.jpg` と `sheet-viewer-expr.jpg` がある
3. `out/<name>-shared/flicker.json` と `out/<name>-dist/flicker.json` があり、手順 7-4 の合格の基準を満たす
4. ブラウザで `http://localhost:8124/007-face-driven-avatar/?bundle=out/<name>-shared/bundle/manifest.json` を開くと、
   右側の情報欄に「キー <N> 枚 (yaw …)」と出て、キャラが表示される。`<N>` は手順 4-4 で記録したキーの数

上下の向き (pitch) のキーも作るときは、手順 6 を手順 7 の前に実行する。そのときは 4 の情報欄に「pitch -20〜20°」も出て、
`out/<name>-shared/sheet-viewer-pitch.jpg` もそろえば完了。手順 6 は yokko の着せ替えのときだけ実行できる
(プロンプトが yokko の見た目を前提にしている)。実行するかは依頼の時点で決めておく (費用が手順 1〜3 の数十倍かかる)。

途中で止める終わり方 (下の各手順の「止める」) に当たったら、そこで止めて、どの手順のどの観察で止めたかを記録する。

## 値の決め方

| 値 | 決め方 | 使う所 |
| --- | --- | --- |
| `<name>` | 実行する人が決める。英小文字・数字・ハイフンだけの短い名前 (例: `yokko-hoodie`、`whale`) | 出力先 `out/<name>`、動画のファイル名 |
| キャラの種類 | 依頼で決まる。yokko の着せ替えか、別のキャラか | 手順 1, 4-4, 6 の分かれ道 |
| `<change>` | yokko の着せ替えのとき、実行する人が決める。元の絵から何を変えるか (例: 「ピンクのシャツを紺のパーカーにする」) | 手順 1 のプロンプト |
| `<sheet>` | 別のキャラのとき、依頼で渡される。そのキャラの絵のパス (例: `imgs/whale-maid-sheet.png`) | 手順 1 |
| `<design>` | 別のキャラのとき、`<sheet>` を見て英語で書く。髪型・髪の色・飾り・服の特徴を 5 つ前後 (例: `maid headdress, ahoge, whale-fin ears, light blue bows, long wavy blue hair, maid outfit collar`) | 手順 1 のプロンプト |
| `<ref>` | 手順 1 で決まる。参照画像のパス | 手順 2 |
| `<orbit>` | 手順 2 で決まる。`imgs/<name>-orbit.mp4` | 手順 3, 4 |
| `<orbit-ng>` | 手順 3 で決まる。眼鏡を消した回転動画のパス | 手順 4 |
| 眼鏡の有無 | 手順 1 の参照画像を見て決まる | 手順 3, 4-3, 4-4 の分かれ道 |
| `<hints>` | 手順 4-1 で決まる。`sources.py` に付けた `--eyes` と `--mouth` (付けなければ無し) | 手順 4-1, 6-6 |
| `<N>` | 手順 4-4 で決まる。束のキーの数 | 完了の条件、手順 5 |
| `<looks>` | 手順 6 で、`<ref>` を見て英語で書く。眼鏡と服 (例: `thin black glasses and a navy hoodie`、眼鏡なしなら `a navy hoodie`) | 手順 6 のプロンプト |

## 前提

参照画像は次を満たすこと。外れると layers.py / bundle.py が部品を見つけられない。

- 正方形、白い背景、バストアップ。`imgs/yokko-gen.png` と同じ構図 (頭が画面の上半分に大きく入る)
- 黒か濃い色の線画で、口が線で描いてある
- 目が開いていて、瞳 (虹彩) が白目とまつげから見分けられる。瞳の色は問わない (黒い楕円でも、色のついたグラデーションでもよい)

yokko の着せ替えでは、画面右に肩へ垂れるおさげが揺れる (おさげは茶色の髪の色で見つけている)。別のキャラや、髪の色を変えた絵では
おさげの層ができず、髪は揺れない。ほかは動く。

費用 (OpenRouter): 手順 1 が約 $0.14、手順 3 (眼鏡あり) が約 $0.09、手順 6 が約 $5.2 (眼鏡なしの絵なら約 $4.0。作り直しがあれば増える)。手順 2 は HF Space で、OpenRouter の費用はかからない
(HF アカウントの ZeroGPU 割り当てを使う)。手順 4〜7 はこのマシンだけで動き、費用はかからない。時間は手順 4 が 10 分、手順 7 が 30〜40 分ほど
(手順 6 のキーがあると手順 7 は 1 時間ほど)。

## 共通の準備

以下のコマンドはすべてリポジトリのルートで実行する。

```bash
set -a; . ./.env; set +a
```

- `.env` に `OPENROUTER_API_KEY` が入っていること。手順 1 と 3 で使う
- `~/.cache/huggingface/token` があること (HF にログイン済み)。手順 2 と 4-2 で使う。無ければ `uvx --from huggingface_hub hf auth login` でログインする
- 手順 4-2 は初回に SAM 2 のモデル (`facebook/sam2.1-hiera-large`、約 900MB) を HF から落とす
- 静的サーバを `experiments/` で動かしておく。`curl -sI http://localhost:8124/007-face-driven-avatar/` が `200` を返せば動いている。
  返さなければ、別の端末で次を実行する。リポジトリのルートでは立てない (`.env` が読める URL になる)

```bash
cd experiments && python3 -m http.server 8124
```

- build スクリプトの出力先は環境変数 `AVATAR_OUT` で決まる (007 のディレクトリからの相対パス)。手順 4〜7 では必ず `AVATAR_OUT` を付ける。
  付け忘れると既定の `out/` (今の束) を上書きする。手順 7 では束ごとに `out/<name>-dist`、`out/<name>-shared` と変わる

## 手順 1: 参照画像を作る

すでに前提を満たす参照画像があるときは、それを `<ref>` としてこの手順を飛ばす。キャラの種類で分かれる。

### yokko の着せ替えのとき

元の絵 `imgs/yokko-gen.png` を、変えたい所だけ変えた絵にする。

```bash
uv run tools/gen_image.py -m google/gemini-3-pro-image -i imgs/yokko-gen.png --name <name> \
  --prompt "Edit this illustration: <change>. Keep everything else exactly the same: the pose, framing, face, eyes, glasses, hair, ponytail, line art style, colors and the plain white background. Square image."
```

- 眼鏡を外した版を作るときは `<change>` を「remove the glasses」にし、プロンプトの「glasses,」を消す

### 別のキャラのとき

`<sheet>` だけを入力にして、正面のバストアップを描かせる。`imgs/yokko-gen.png` は入力に入れない
(入れると yokko の簡素な塗りに寄り、元の絵の描き込みが消える)。

```bash
uv run tools/gen_image.py -m google/gemini-3-pro-image -i <sheet> --name <name>-ref \
  --prompt "Draw this exact character (the front view on the left) as a front-facing bust-up portrait: square image, plain white background, the head large and centered in the upper part of the frame, shoulders at the bottom edge, facing the viewer directly, neutral calm expression with a small closed-mouth smile, eyes open looking at the viewer. Keep the original illustration style exactly: the same line art weight and color, the same soft gradient shading on the hair, the same detailed eye rendering, the same colors and character design (<design>). Do not simplify the style. No text, no other views."
```

`<sheet>` が正面の絵 1 枚だけなら、プロンプトの「(the front view on the left)」を消す。

### 確かめる

出力は `outputs/images/<日時>-<name>.png` (別のキャラは `<日時>-<name>-ref.png`)。コマンドの最後に出るパスを `<ref>` とする。
`<ref>` を開き、次をすべて満たすこと。

- 前提の各項目
- yokko の着せ替え: 顔・髪・おさげの形が元の絵と同じで、`<change>` で頼んだ所だけが変わっている
- 別のキャラ: `<design>` に書いた特徴がすべて描かれていて、髪の塗り (グラデーションや光) と目の描き込みが `<sheet>` と同じくらい細かい

満たさなければ、同じコマンドをもう一度実行する (結果は毎回変わる)。3 回続けて満たさなければ止める。

眼鏡の有無をここで記録する (`<ref>` に眼鏡が描かれているか)。

## 手順 2: 360° 回転動画を作る

HF Space [pablodawson/minimax-h3-360-orbit](https://huggingface.co/spaces/pablodawson/minimax-h3-360-orbit) (MiniMax H3 + 360° Orbit LoRA) を
`gen_orbit.py` から呼ぶ。設定 (768×768、73 フレーム、28 ステップ、LoRA 強度 1.0) はスクリプトに入っている。
GPU は `~/.cache/huggingface/token` のアカウントの ZeroGPU の割り当てから使われる。

```bash
uv run experiments/009-dense-flow/build/gen_orbit.py <ref> --name <name>-orbit -o outputs/videos
cp <出力の動画> imgs/<name>-orbit.mp4
```

出力は `outputs/videos/<日時>-<name>-orbit.mp4` (設定と結果は横の `.json`)。生成は数分かかり、Space が混んでいると待たされる。
コマンドの最後から 2 行目は `<動画のパス> (<秒数>s)` の形で出る。その動画のパスを `imgs/<name>-orbit.mp4` に写す。これが `<orbit>`。

- ZeroGPU の割り当てを使い切ったというエラーで止まったら、エラーに出る待ち時間の後に同じコマンドを実行する

確認 1: 次のコマンドの出力が `768,768,73` であること。

```bash
ffprobe -v error -select_streams v -count_frames -show_entries stream=width,height,nb_read_frames -of csv=p=0 imgs/<name>-orbit.mp4
```

違っていたら、`gen_orbit.py` の既定値 (`--steps 28`、`--duration 3`) を変えずにもう一度実行する。2 回続けて違ったら止める。

確認 2: 動画を再生し、次を満たすこと。

- カメラがキャラの周りを 1 周して正面に戻る
- 正面から左右 60° くらいまでの間で、顔・髪・眼鏡・おさげ (あるもの) が崩れていない

満たさなければ、`gen_orbit.py` に `--seed` で既定 (904231) と違う値を付けてもう一度生成する。3 回続けて満たさなければ止める。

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

出力の最後の 2 行が `orbit-left: 17 frames, keys [...] (17)` と `orbit-right: 17 frames, keys [...] (17)` であること。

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

- 瞳の 2 つの十字がそれぞれ画面左と画面右の瞳 (虹彩) の内側にあり、口の十字が口の線の上か、そのすぐ近く (瞳の半径ぶん以内) にあれば、
  4-2 へ。`<hints>` は無し
- そうでなければ、`0000.png` で瞳の中心と口の中心の座標 (x, y) を測り、4-1 の `sources.py` に次のように付けて実行し直す。
  付けた 2 つの引数が `<hints>`。その後、上のコマンドの座標も同じ値に変えて `hints.png` を作り直し、もう一度見る

  ```bash
  AVATAR_OUT=out/<name> uv run experiments/007-face-driven-avatar/build/sources.py --orbit <orbit> --orbit-ng <orbit-ng> \
    --eyes "<左の瞳のx>,<y>;<右の瞳のx>,<y>" --mouth "<口のx>,<y>"
  ```

### 4-2. 瞳のマスクを作る

SAM 2 で瞳 (虹彩) のマスクを作り、回転動画の各フレームへ追う。4-3 の `layers.py` は、このマスクがあれば瞳にそれを使う。

```bash
AVATAR_OUT=out/<name> uv run experiments/007-face-driven-avatar/build/eyes_sam.py
```

出力に次の行があること。

- `orbit/0000 eye (<x>,<y>): area <A>, solidity <S>` が 2 行 (瞳ごと)。どちらも S が 0.9 以上
- `orbit-left: 17 frames, hidden eyes <H>` と `orbit-right: …`。H は 0〜4 (横を向いて奥の目が隠れたフレームの数)
- 最後が `<フレーム数> frames -> …/out/<name>/eye-masks.npz`

`out/<name>/eye-masks.jpg` を開く。各段は左が元の絵、右がマスクを重ねた絵 (赤が画面左の瞳、青が画面右の瞳)。
6 段 (2 つのクリップの先頭・中ほど・最後) すべてで、赤と青がそれぞれ瞳の色のついた所を覆い、まつげ・髪・白目に広がっていないこと。
奥の目が隠れた段で色が無いのはよい。

満たさなければ、4-1 のヒントを見直して 4-1 から実行し直す。ヒントが瞳の内側にあるのに満たさなければ止める。

### 4-3. 層に分ける

```bash
AVATAR_OUT=out/<name> uv run experiments/007-face-driven-avatar/build/layers.py
AVATAR_OUT=out/<name> uv run experiments/007-face-driven-avatar/build/sheet.py
```

`layers.py` の出力の 1 行目が `瞳: eye-masks.npz を使う` であること。続けて 1 フレームごとに 1 行出す。
`pose=[0.0, 0.0]` から `pose=[±50.0, 0.0]` までの行について確認する。

- `eyes=oo` (瞳が 2 つ) であること
- `mouth=o` であること
- 眼鏡ありの絵のときは `glasses=` の数が 0 より大きいこと。眼鏡なしの絵のときは `glasses=` が無いか 0 であること
- 最後の行 `keys N, debris px total M, keys with debris K, ...` を記録する (消した跡の汚れ。yokko は上下のキーを含む 43 キーで K=4、クジラは 33 キーで K=7)。
  K が N の 1/4 を超えたら、`debris=` の大きい行の `out/<name>/layers/<id>/debris.png` (汚れの画素) と `base.jpg` を README の「残っている問題」に記録して先へ進む。止めない

`out/<name>/sheet-layers.jpg` を開く。各行は左から「元 / 土台 / 土台+瞳+眼鏡 / 土台+眼鏡 / 眼鏡だけ」。

- 2 列めの土台で、瞳と口が消えている
- 3 列めが 1 列めとほぼ同じに見える
- 5 列めに眼鏡の枠だけが出ていて、髪の線や瞳が混ざっていない (眼鏡なしの絵なら 5 列めは白)

満たさない行があれば、4-1 のヒントを見直して 4-1 から実行し直す。ヒントが合っているのに満たさなければ止める
(絵が前提を外れている。原因の当たりは [004](../004-orbit-eye-part/README.md) と [006](../006-ai-part-removal/README.md) の README にある)。

### 4-4. 束にまとめる

```bash
AVATAR_OUT=out/<name> uv run experiments/007-face-driven-avatar/build/bundle.py --max-yaw 60 --measure-yaw
```

`--measure-yaw` は、フレームの番号から決めた向きではなく、絵から測った向きでキーを選ぶ (回転の速さが一定でない動画でも、
キーがほぼ 5° おきに並ぶ)。出力の最後が `<N> keys, <N-1> simplices -> .../out/<name>/bundle` であること。`<N>` を記録する
(yokko は 25、クジラは 21)。

中身を数える。

```bash
jq '{keys: (.keys|length), yaw: ([.keys[].pose[0]]|[min,max]), ponytail: ([.keys[]|select(.ponytail)]|length), glasses: ([.keys[]|select(.glasses)]|length), mouth: ([.keys[]|select(.mouth)]|length)}' experiments/007-face-driven-avatar/out/<name>/bundle/manifest.json
```

- `keys` と `mouth` が `<N>`
- `yaw` の最小が -45 以下、最大が 45 以上
- `glasses` が、眼鏡ありの絵なら `<N>`、眼鏡なしの絵なら 0
- `ponytail`: yokko の着せ替えで髪の色を変えていなければ `<N>`。0 なら止める。別のキャラや髪の色を変えた絵では見ない

続けて、表情で動かす眉を測って土台から消す。`bundle.py` を実行し直したら、これも毎回実行し直す。

```bash
AVATAR_OUT=out/<name> uv run experiments/007-face-driven-avatar/build/brows.py --sheet
```

出力の 1 行目で分かれる。

- `眉 <本数> 本 / キー <キーの数>`: 眉を見つけて消した。続く `見つからない:` の行は前髪に隠れた眉なので、そのまま進む。
  `out/<name>/sheet-brows.jpg` で、左の赤く塗った所が眉であり、右の絵で眉が消えていることを確かめる。
  眉でない所 (前髪の線、眼鏡の枠) が赤ければ、表情で線が動いて見えるだけで束はそのまま使える
- `眉が見つかったのは目 … のうち …% (< 50%)。眉が見えない絵として、眉の層は作らない`: 眉が前髪に隠れた絵。表情で眉が動かないだけで、ほかは動く。そのまま進む

## 手順 5: ビューアで確かめる

```bash
AVATAR_OUT=out/<name> uv run experiments/007-face-driven-avatar/build/capture.py --set all
```

`out/<name>/sheet-viewer-*.jpg` ができる。開いて次を確かめる。

- basic: 9 コマすべてにキャラが出ていて、左右の向き・口の開き・閉じ目・ウインクが見出しのとおりになっている。
  口や輪郭が二重になっていない。閉じた目の下に、瞳の色や灰色のまだらが残っていない
- tilt: 「眼鏡なし」のコマで眼鏡が消えている (眼鏡なしの絵ならどのコマにも眼鏡が無い)
- expr: 列の見出し (neutral, smile, angry, jito, sad, kira) のとおりに目と口が変わっている。kira は瞳の中に白い星と丸が見える。眉が二重に見えるコマや、眉が動かないコマがあっても、表情の値が絵に合っていないだけなので止めない

満たさなければ、どのコマが違うかを記録して止める。

最後に、ブラウザで次を開く。

```text
http://localhost:8124/007-face-driven-avatar/?bundle=out/<name>/bundle/manifest.json
```

右側の情報欄に「キー `<N>` 枚 (yaw …)」と出て、キャラが首を振っていれば手順 7 へ (上下のキーも作るなら手順 6 へ)。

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

続けて 4-2 の `eyes_sam.py`、4-3 の `layers.py` と `sheet.py`、4-4 の `bundle.py` と `brows.py`、手順 5 の `capture.py` をそのまま実行する。
`eyes_sam.py` は足したクリップにも瞳のマスクを作る (出力に `tilt-up+0: … hidden eyes …` のような行が増える。10 本で 15 分ほど)。

- `bundle.py` の出力の最後が `<4-4 の <N> + 使った動画の本数> keys` であること (yokko で 10 本すべてなら `35 keys, 56 simplices`)。
  この後は、完了の条件と手順 7 の `<N>` をこの数に読み替える
- `out/<name>/sheet-viewer-pitch.jpg` を開く。1 段目の 3 コマが上向き、3 段目の 3 コマが下向きで、顔が二重に透けていないこと。
  「範囲外」と書いたコマ (|yaw| > 30 で上下を付けたもの) は二重に透けてもよい (キーが無い範囲)
- 二重に透けるコマがあれば記録する。それ以上の対処はこの手順の範囲外 (README の「残っている問題」)

## 手順 7: 共有メッシュの束を作り、数で確かめる

手順 4 の束 (まばらなメッシュ) から、密なメッシュの束 `out/<name>-dist` を作り、それから共有メッシュの束 `out/<name>-shared` を作る。
どちらも元の束を写して作るので、元の束 `out/<name>` は変わらない。手順 4〜6 をやり直したら、この手順も 7-1 からやり直す。

以下では `D=experiments/007-face-driven-avatar` とする。

```bash
D=experiments/007-face-driven-avatar
```

### 7-1. 密なメッシュの束を作る (1 分ほど)

```bash
uv run experiments/009-dense-flow/build/densify.py --bundle $D/out/<name>/bundle --out $D/out/<name>-dist/bundle --signal dist
AVATAR_OUT=out/<name>-dist uv run $D/build/brows.py
```

- `densify.py` の出力が単体ごとに 1 行 (`simplex 0 [...]: … points, … tris, … folded, …`) で、最後の 2 行が
  `folded …, line offset …px, >3px …%` と `-> …/out/<name>-dist/bundle` であること。folded と line offset を記録する
  (yokko は folded 287、クジラは 52)
- `brows.py` の出力の 1 行目が、手順 4-4 の `brows.py` と同じ側 (眉を見つけたか、眉が見えない絵か) であること。
  `brows.py` は元の土台に戻してから眉を消すので、何度実行しても同じ結果になる

### 7-2. 共有メッシュの束を作る (1〜6 分。キーが多いほど長い)

```bash
uv run experiments/009-dense-flow/build/shared.py --bundle $D/out/<name>-dist/bundle --out $D/out/<name>-shared/bundle
AVATAR_OUT=out/<name>-shared uv run $D/build/brows.py
AVATAR_OUT=out/<name>-shared uv run $D/build/capture.py --set all
```

- `shared.py` の出力の最後の 2 行が `<P> points, <T> tris, folded <F>, line offset …px, >3px …% (…s)` と
  `-> …/out/<name>-shared/bundle` であること。F を記録する (yokko 52、クジラ 794)。
  F は「どれかのキーで裏返る三角形」の数で、横を大きく向いたキーで奥に隠れる髪に出る。ここでは止めない
- `jq -c .shared_mesh $D/out/<name>-shared/bundle/manifest.json` が `{"root":…,"step":6,"refine":6}` を出すこと
- `brows.py` は 7-1 と同じ側であること
- `out/<name>-shared/sheet-viewer-basic.jpg` と `sheet-viewer-expr.jpg` を開き、手順 5 の basic と expr の項目を満たすこと。
  満たさないコマがあり、同じコマが手順 5 の `out/<name>/sheet-viewer-*.jpg` では満たしていれば、そのコマを記録して止める

### 7-3. ちらつきと滑らかさを測る (束ごとに 10〜20 分)

静的サーバ (8124) が動いていること。2 つの束を測る。

```bash
AVATAR_OUT=out/<name>-shared uv run $D/build/flicker.py
AVATAR_OUT=out/<name>-dist uv run $D/build/flicker.py
```

どちらも出力の最後の行が `hold pops/s P (simplex switches S), sweep spike max R, move rough M spike max V` の形であること。
束ごとに P, S, R, M, V を記録する。ビューアは、共有メッシュの束では単体の遊び (`simplexHold`) を切り、密なメッシュの束では入れて描く
(どちらも束の manifest から決まる)。

### 7-4. 合格の基準

次をすべて満たせば、共有メッシュの束は合格。

| 基準 | 意味 |
| --- | --- |
| `<name>-shared` の P が 1 未満 | 顔を止めたときに線がちらつかない |
| `<name>-shared` の M が `<name>-dist` の M の 1.1 倍以下 | 顔を動かしたときの滑らかさが、密なメッシュの束より悪くない |
| `<name>-shared` の V が `<name>-dist` の V の 1.1 倍以下 | 顔を動かしたときの跳びが、密なメッシュの束より大きくない |

M と V を密なメッシュの束と比べるのは、値の大きさが動かし方の経路とキャラの絵で変わり、絶対値では決められないため。
1.1 倍の余裕は、形の跳ぶ境が無く差が出ないはずの 2 つの束 (下の表のクジラ) で出た差 (M で 2%、V で 3% ほど) の 3 倍以上に取った。

どれだけ良くなるかは、上下 (pitch) のキーがあるかで違う。上下のキーがある束 (手順 6 を実行した束) は向きの単体が三角形で、
pitch 0 で上下の三角形が辺を共有する。密なメッシュの束では辺の上で形が合わないので単体の遊びが要り、遊びが動かしたときに
形を遅らせて跳ばせる。共有メッシュの束は辺の上で形が合うので、M と V がはっきり小さくなる (yokko で M 0.55 → 0.39)。
上下のキーが無い束は単体が yaw の隣り合う 2 キーの区間で、区間どうしはキーの上 (どちらもそのキーの絵そのもの) でしか接しない。
密なメッシュの束でも形が跳ぶ境が無いので、M と V はほぼ同じになる (クジラ)。

S と R は基準にしない。共有メッシュの束は単体の遊びを入れないので、上下のキーがある束では S (向きの単体が替わった回数) が
数百になるが、境で形が跳ばないので P には出ない (上下のキーが無い束では、止める位置が区間の中なので 0)。
R (一定の速さで掃いたときの跳び) は、遊びを入れた束の方が小さく出る
(遊びは向きを掃く間は効かず、キーの間で色の勝つキーが替わるコマが残るため。値は [wiki](../../wiki/findings/tracking-flicker-at-simplex-edges.md))。

V の最大は、動かす経路の折り返し近くで、カメラの値のフィルタの出力が 2〜3 コマ止まってから動き出すコマに出やすい
(止まったコマの変化が 0 なので、前後の中央値が小さくなる)。このコマは束によらず同じなので、比べる 2 つの束で同じコマに出ていれば、
束の違いではない。`out/<name>-shared/flicker.json` と `out/<name>-dist/flicker.json` の `.move.top_spike[0].frame` で確かめられる。

これまでの値:

| 束 | 上下のキー | P | M | V | R | folded |
| --- | --- | --- | --- | --- | --- | --- |
| yokko 共有メッシュ (`009/out/orbit-keys-yaw-shared6`) | あり | 0.02 | 0.392 | 8.6 | 3.78 | 52 |
| yokko 密なメッシュ (`009/out/orbit-keys-yaw-dist`、遊びあり) | あり | 0.05 | 0.546 | 22.1 | 2.31 | 287 |
| クジラ 共有メッシュ (`out/whale-shared`) | なし | 0.13 | 0.449 | 25.9 | 4.05 | 794 |
| クジラ 密なメッシュ (`out/whale-dist`、遊びあり) | なし | 0.13 | 0.441 | 26.5 | 3.35 | 52 |

満たさない基準があれば、その値と `out/<name>-shared/flicker.jpg` (一番ちらついたコマ、一番跳んだコマ、動かして一番跳んだコマの前後) を
README の「残っている問題」に記録して止める。

最後にブラウザで完了の条件の 4 を確かめる。

```text
http://localhost:8124/007-face-driven-avatar/?bundle=out/<name>-shared/bundle/manifest.json
```

## やり直すとき

- 手順 4 は何度でもやり直せる。ただし **`sources.py` は `out/<name>/frames/` にフレームがあると展開し直さない**。
  手順 2 か 3 で動画を作り直したときは、`out/<name>/frames/` を消してから 4-1 を実行する
- `bundle.py` は毎回 `out/<name>/bundle/` を消して作り直す。`layers.py` は `out/<name>/layers/` を上書きする。
  `densify.py` と `shared.py` も出力先の `bundle/` を消して作り直す
- `eyes_sam.py` は `out/<name>/eye-masks.npz` を上書きする。このファイルを `out/<name>/` から別の場所へ移すと、
  `layers.py` は瞳を絵の黒いかたまりから探す (SAM 2 を入れる前の方法。黒く塗った瞳の絵でしか取れない)
- 手順 4〜6 をやり直したら、手順 7 も 7-1 からやり直す (`out/<name>-dist` と `out/<name>-shared` は元の束を写したもの)
- 手順 1 と 3 は実行のたびに費用がかかる。生成の記録 (モデル・プロンプト・費用) は出力の横の `.json` と `outputs/log.jsonl` に残る
- 公開バケットに置いた動画を取り下げるときは次を実行する。眼鏡を消した動画を作り終えた後なら、取り下げても手順 4 以降に影響しない

  ```bash
  gcloud storage rm gs://pokutuna-public/moemoe-avatar2d/<name>-orbit.mp4
  ```

  手順 6 で置いた動画も同じく、眼鏡なしの動画を作り終えた後なら取り下げてよい (`gcloud storage rm 'gs://pokutuna-public/moemoe-avatar2d/<name>-tilt-*.mp4'`)
- 手順 6 で動画を作り直したときは、`out/<name>/frames/tilt-<dir><yaw>` と `tilt-<dir><yaw>-ng` (例: `tilt-up+0`) を消してから 6-6 を実行する

- `gen_image.py` / `gen_video.py` が `401` で失敗したら API キーが無効 (期限切れなど)。OpenRouter でキーを作り直して `.env` を更新し、共通の準備からやり直す
- `out/` は gitignore されているので、作った束はコミットされない
