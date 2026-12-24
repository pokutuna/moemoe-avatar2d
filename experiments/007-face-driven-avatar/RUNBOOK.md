# 手順書: 1 枚絵からアバターの束を作る

キャラの 1 枚絵から、007 のビューアで動かせる束 (bundle) を作る。左右と上下のどちらにも顔を動かせる。キャラは 2 通りある。

- **yokko の着せ替え**: 元の絵 `imgs/yokko-gen.png` の服や眼鏡の有無を変えたもの
- **別のキャラ**: yokko とは別のキャラ。そのキャラの絵 (三面図など) が 1 枚あればよい

| 段階 | すること | 手順 |
| --- | --- | --- |
| 1 | 1 枚絵から、左右の回転動画と、正面で上下を向く動画を作る | 1, 2, 5-2, 5-3 |
| 2 | 回転動画から斜めと真横のフレームを切り出し、設定画にする | 5-4 |
| 3 | 設定画を見本に、上下の段の左右の絵を描かせる。正面に近い 10° の段から先に作り、20° の段はそれを見本にする | 5-4 |
| 4 | その絵から段ごとに回転動画を作り、目と口の高さを段の中でそろえる | 5-5 |
| 5 | 眼鏡を消し、瞳・口・眉・眼鏡を取り出す | 3, 4, 5-5, 6-1 |
| 6 | 全部の絵を 1 つのメッシュでつなぎ、眼鏡の枠を値から描く | 6-2〜6-4 |

ここで**段**は、同じ上下の向き (pitch) の絵の並び。正面の高さの段 (pitch 0) と、±10°、±20° の 5 段ある。
スクリプトでは上下の 4 段を `p+10` `p-10` `p+20` `p-20` と呼ぶ (+ が見上げ)。
左右の角度は、手順 5 までは**名目の角度**で書く。73 フレームで 1 周する動画の、1 フレームを 5° と数えた値で、- が画面の左向き。
正面の近くは回りが遅く、実際の向きはこれより小さい (名目 30° が実測 11〜14°、45° が 27° ほど)。束にするとき (6-2) に、絵から測った向きに置き換える。

この流れにした理由と試した結果は [011 の README](../011-shape-keys-drawing-keys/README.md) と
[wiki](../../wiki/ideas/staged-build-flow.md) にある。

## 2 つのモード

| モード | すること |
| --- | --- |
| **止めない** | 検査の数と一覧の絵を、実行する人が下の各手順の基準で判断し、外れたら作り直して最後まで進む |
| **止める** | 止めないモードと同じことをしたうえで、5-4 と 5-5 の「止めるモードのとき」で、一覧の絵を依頼した人に見せて返事を待つ |

どちらにするかは、依頼に書いてあればそれに従う。書いていなければ、次のコマンドの出力で決める。

```bash
ls experiments/007-face-driven-avatar/characters/<name>.json
```

- `No such file or directory` (初めて作るキャラ): 止めるモード
- パスが出る (前に作ったことのあるキャラ): 止めないモード

## 完了の条件

次の 4 つがそろえば完了。`<final>` は、眼鏡ありの絵なら `<name>-rims`、眼鏡なしの絵なら `<name>-shared`。

1. `experiments/007-face-driven-avatar/out/<final>/bundle/manifest.json` があり、
   `jq -c .shared_mesh` が `null` でない値 (`{"root":…,"step":6,"refine":6}`) を出す
2. `experiments/007-face-driven-avatar/out/<final>/` に `sheet-viewer-basic.jpg`、`sheet-viewer-expr.jpg`、`sheet-viewer-pitch.jpg` がある
3. `out/<final>/flicker.json` と `out/<name>-dist/flicker.json` があり、手順 7-3 の合格の基準を満たす
4. ブラウザで `http://localhost:8124/007-face-driven-avatar/?bundle=out/<final>/bundle/manifest.json` を開くと、
   右側の情報欄に「キー <N> 枚 (yaw …, pitch -20〜20°)」と出て、キャラが表示される。`<N>` は手順 6-2 で記録したキーの数

上下の段を作らないとき (値の決め方を参照) は、2 の `sheet-viewer-pitch.jpg` と 4 の「pitch -20〜20°」は要らない。

途中で止める終わり方 (下の各手順の「止める」) に当たったら、そこで止めて、どの手順のどの観察で止めたかを記録する。

## 値の決め方

| 値 | 決め方 | 使う所 |
| --- | --- | --- |
| `<name>` | 実行する人が決める。英小文字・数字・ハイフンだけの短い名前 (例: `yokko-hoodie`、`whale`)。`rows-yokko` は試運転で使用済み | 出力先 `out/<name>`、設定ファイル、動画のファイル名 |
| モード | 上の「2 つのモード」で決まる | 手順 5 |
| 上下の段 | 依頼に「左右だけでよい」と書いてあれば作らない。無ければ作る | 手順 5 を飛ばすか |
| キャラの種類 | 依頼で決まる。yokko の着せ替えか、別のキャラか | 手順 1, 5-1 の分かれ道 |
| `<change>` | yokko の着せ替えのとき、実行する人が決める。元の絵から何を変えるか (例: 「ピンクのシャツを紺のパーカーにする」) | 手順 1 のプロンプト |
| `<sheet>` | 別のキャラのとき、依頼で渡される。そのキャラの絵のパス (例: `imgs/whale-maid-sheet.png`) | 手順 1 |
| `<design>` | 別のキャラのとき、`<sheet>` を見て英語で書く。髪型・髪の色・飾り・服の特徴を 5 つ前後 (例: `maid headdress, ahoge, whale-fin ears, light blue bows, long wavy blue hair, maid outfit collar`) | 手順 1 のプロンプト |
| `<ref>` | 手順 1 で決まる。参照画像のパス | 手順 2 |
| `<orbit>` | 手順 2 で決まる。`imgs/<name>-orbit.mp4` | 手順 3, 4 |
| `<orbit-ng>` | 手順 3 で決まる。眼鏡を消した回転動画のパス | 手順 4 |
| 眼鏡の有無 | 手順 1 の参照画像を見て決まる | 手順 3, 4-3, 5, 6-4 の分かれ道 |
| `<N>` | 手順 6-2 で決まる。束のキーの数 | 完了の条件 |

## 前提

参照画像は次を満たすこと。外れると layers.py / bundle.py が部品を見つけられない。

- 正方形、白い背景、バストアップ。`imgs/yokko-gen.png` と同じ構図 (頭が画面の上半分に大きく入る)
- 黒か濃い色の線画で、口が線で描いてある
- 目が開いていて、瞳 (虹彩) が白目とまつげから見分けられる。瞳の色は問わない (黒い楕円でも、色のついたグラデーションでもよい)

yokko の着せ替えでは、画面右に肩へ垂れるおさげが揺れる (おさげは茶色の髪の色で見つけている)。別のキャラや、髪の色を変えた絵では
おさげの層ができず、髪は揺れない。ほかは動く。

費用 (OpenRouter) の目安:

| 手順 | 眼鏡あり | 眼鏡なし |
| --- | --- | --- |
| 1 参照画像 | $0.14 | $0.14 |
| 3 回転動画の眼鏡を消す | $0.09 | なし |
| 5-2 正面の上下の絵 | $0.25 | $0.13 |
| 5-3 正面で上下を向く動画 4 本 | $0.24 | $0.24 |
| 5-4 左右の絵 (4 段) | $0.52 | $0.52 |
| 5-5 眼鏡を消す (4 段、2 枚ずつ) | $0.97 | なし |
| 合計 (作り直しなし) | 約 $2.2 | 約 $1.0 |

作り直しは、絵 1 枚につき約 $0.13。回転動画 (手順 2 の 1 本と 5-5 の 20 本) は HF Space で作り、OpenRouter の費用はかからない
(HF アカウントの ZeroGPU の割り当てを使う)。手順 4、6、7 はこのマシンだけで動く。手順 6 は 125 キーで 25 分ほど、手順 7 は 1 時間ほどかかる。

## 共通の準備

以下のコマンドはすべてリポジトリのルートで、同じ端末で実行する。`<name>` を決めたら最初に次を実行する。端末を開き直したら、もう一度実行する。

```bash
set -a; . ./.env; set +a
N=<name>
A=experiments/007-face-driven-avatar; D=experiments/011-shape-keys-drawing-keys/build; O=$A/out/$N
export AVATAR_OUT=out/$N
rows() { uv run $A/build/rows.py "$@"; }
sheet() { uv run tools/gen_image.py -m google/gemini-nano-banana-3 -i "$1" --prompt-file "$2" --aspect-ratio 1:1 --resolution 4K --name "$3" -o "$4"; }
```

- `AVATAR_OUT` は build スクリプトの出力先 (007 のディレクトリからの相対パス)。付いていないと既定の `out/` (今の束) を上書きする。
  `echo $AVATAR_OUT` が `out/<name>` を出すことを確かめる。別の出力先で動かすコマンドには、下でその都度 `AVATAR_OUT=…` を付けてある
- `rows` は上下の段を作るスクリプト。`rows --help` に全部の使い方が出る
- `sheet <入力の絵> <プロンプト> <名前> <出力先>` は、格子のシートを画像モデルに描かせる。出力は `<出力先>/<日時>-<名前>.jpg` で、コマンドの最後にパスが出る
- `.env` に `OPENROUTER_API_KEY` が入っていること。手順 1、3、5 で使う
- `~/.cache/huggingface/token` があること (HF にログイン済み)。手順 2、4-2、5-5、6-1 で使う。無ければ `uvx --from huggingface_hub hf auth login` でログインする
- `eyes_sam.py` は初回に SAM 2 のモデル (`facebook/sam2.1-hiera-large`、約 900MB) を HF から落とす
- 静的サーバを `experiments/` で動かしておく。`curl -sI http://localhost:8124/007-face-driven-avatar/` が `200` を返せば動いている。
  返さなければ、別の端末で次を実行する。リポジトリのルートでは立てない (`.env` が読める URL になる)

```bash
cd experiments && python3 -m http.server 8124
```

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

### 線画や平らな塗りの絵のとき

陰影の無い絵を回転動画にすると、板を回したように薄くなり、横顔ができない (犬の線画で確かめた)。
塗りと立体の陰影を足した絵を参照画像にする。陰影を描かせた絵をそのまま使うと、線や眉まで描き変わるので、明るさだけを移す。

1. 元の線画に平らな色を付けた絵を作る (`<line>`)。線の形が元の絵と同じであること
2. `<line>` を `gen_image.py` に渡し、線・顔・ポーズを変えずに立体の陰影だけを付けた絵 (`<shaded>`) を描かせる。
   頭の丸み、鼻先の出っ張りとその下の影、耳の厚みと頭に落ちる影を文で頼む
3. `<shaded>` の明るさだけを `<line>` の塗りに掛ける。線は `<line>` のまま残る

   ```bash
   uv run $A/build/shade_ref.py --line <line> --shaded <shaded> --out imgs/<name>-ref-shaded.png
   ```

`imgs/<name>-ref-shaded.png` を `<ref>` とする。

足した陰影と色は、立体に回すためだけに使う。最後の束には残さず、4-1 と 4-2 の後に `flatten.py` で元の線画の見た目に戻す。
耳など、頭と分けたい部分には頭と違う色を塗っておく (頭の上の線を消すときの手がかりになる)。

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

板を回したように横で薄くなるときは、種を変えても直らない。手順 1 の「線画や平らな塗りの絵のとき」で陰影を足した絵を作り、この手順をやり直す。

ほかの理由で満たさなければ、`gen_orbit.py` に `--seed` で既定 (904231) と違う値を付けてもう一度生成する。3 回続けて満たさなければ止める。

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

## 手順 4: 回転動画を部品に分け、絵が前提を満たすか確かめる

ここまでの絵で瞳・口・眼鏡を取り出せるかを、上下の段に費用をかける前に確かめる。

### 4-1. フレームを展開し、瞳と口の位置のヒントを確かめる

```bash
uv run $A/build/sources.py --orbit <orbit> --orbit-ng <orbit-ng>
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
  4-2 へ
- そうでなければ、`0000.png` で瞳の中心と口の中心の座標 (x, y) を測り、4-1 の `sources.py` に次のように付けて実行し直す。
  その後、上のコマンドの座標も同じ値に変えて `hints.png` を作り直し、もう一度見る

  ```bash
  uv run $A/build/sources.py --orbit <orbit> --orbit-ng <orbit-ng> \
    --eyes "<左の瞳のx>,<y>;<右の瞳のx>,<y>" --mouth "<口のx>,<y>"
  ```

- 動物などで、黒い鼻が口の線とつながっている絵では、`sources.py` に `--nose` も付ける。鼻を土台に残し、口だけを部品にする。
  付けないと、鼻が口と一緒に消える

### 4-2. 瞳のマスクを作る

SAM 2 で瞳 (虹彩) のマスクを作り、回転動画の各フレームへ追う。4-3 の `layers.py` は、このマスクがあれば瞳にそれを使う。

```bash
uv run $A/build/eyes_sam.py
```

出力に次の行があること。

- `orbit/0000 eye (<x>,<y>): area <A>, solidity <S>` が 2 行 (瞳ごと)。どちらも S が 0.9 以上
- `orbit-left: 17 frames, hidden eyes <H>` と `orbit-right: …`。H は 0〜4 (横を向いて奥の目が隠れたフレームの数)
- 最後が `<フレーム数> frames -> …/out/<name>/eye-masks.npz`

`out/<name>/eye-masks.jpg` を開く。各段は左が元の絵、右がマスクを重ねた絵 (赤が画面左の瞳、青が画面右の瞳)。
6 段 (2 つのクリップの先頭・中ほど・最後) すべてで、赤と青がそれぞれ瞳の色のついた所を覆い、まつげ・髪・白目に広がっていないこと。
奥の目が隠れた段で色が無いのはよい。

満たさなければ、4-1 のヒントを見直して 4-1 から実行し直す。ヒントが瞳の内側にあるのに満たさなければ止める。

線画に陰影を足して回したキャラでは、ここで次を実行し、以降の `<name>` を `<name>-flat` に替える (`N` を設定し直して「共通の準備」を実行する)。
陰影と塗りを消し、白地と黒い線と舌の色だけの絵にする。瞳のマスクも写る。`--open-top` は、元の線画で頭の上が開いているときだけ付ける。
`out/<name>-flat/frames/orbit/0000.png` が元の線画と同じに見えることを確かめる

```bash
uv run $A/build/flatten.py --src out/$N --dst out/$N-flat --open-top
```

### 4-3. 層に分ける

```bash
uv run $A/build/layers.py
uv run $A/build/sheet.py
```

`layers.py` の出力の 1 行目が `瞳: eye-masks.npz を使う` であること。続けて 1 フレームごとに 1 行出す。
`pose=[0.0, 0.0]` から `pose=[±50.0, 0.0]` までの行について確認する。

- `eyes=oo` (瞳が 2 つ) であること
- `mouth=o` であること
- 眼鏡ありの絵のときは `glasses=` の数が 0 より大きいこと。眼鏡なしの絵のときは `glasses=` が無いか 0 であること
- 最後の行 `keys N, debris px total M, keys with debris K, ...` を記録する (消した跡の汚れ。yokko は上下のキーを含む 43 キーで K=4、クジラは 33 キーで K=7)。
  K が N の 1/4 を超えたら、`debris=` の大きい行の `out/<name>/layers/<id>/debris.png` (汚れの画素) と `base.jpg` を README の「残っている問題」に記録して先へ進む

`out/<name>/sheet-layers.jpg` を開く。各行は左から「元 / 土台 / 土台+瞳+眼鏡 / 土台+眼鏡 / 眼鏡だけ」。

- 2 列めの土台で、瞳と口が消えている
- 3 列めが 1 列めとほぼ同じに見える
- 5 列めに眼鏡の枠だけが出ていて、髪の線や瞳が混ざっていない (眼鏡なしの絵なら 5 列めは白)

満たさない行があれば、4-1 のヒントを見直して 4-1 から実行し直す。ヒントが合っているのに満たさなければ止める
(絵が前提を外れている。原因の当たりは [004](../004-orbit-eye-part/README.md) と [006](../006-ai-part-removal/README.md) の README にある)。

## 手順 5: 上下の段を作る

上下の段を作らないときは、この手順を飛ばして手順 6 へ。

### 5-1. キャラの設定ファイルを書く

`$A/characters/<name>.json` がすでにあれば、5-2 へ。無ければ、キャラの種類で分かれる。

- **yokko の着せ替え**: `characters/yokko.json` を写し、`looks` と `body` の文を `<change>` に合わせて直す。眼鏡を外した版なら、
  `glasses` を `false` にし、`looks` と `sides` の `right` の文から眼鏡 (`glasses`、`temple`) の記述を消す

  ```bash
  cp $A/characters/yokko.json $A/characters/$N.json
  ```

- **別のキャラ**: 次の形で新しく書く。値は `<ref>` と `<orbit>` を見て英語で書く。`ear` と `neck` は yokko の絵の位置に合わせた直しなので書かない

  ```json
  {
   "subject": "girl",
   "looks": "wavy light blue hair and bangs, the same maid headdress, the same blue gradient eyes, the same small smile",
   "eyes": "large irises with a blue gradient and white highlights",
   "paint": "soft gradient colors and shading",
   "body": "the shoulders and maid outfit collar",
   "glasses": false,
   "sides": {"left": [], "right": []},
   "inner": {}
  }
  ```

  | 項目 | 書くこと |
  | --- | --- |
  | `subject` | キャラを指す名詞 |
  | `looks` | 髪の色と形、飾り、目、口。同じに保ちたい見た目を全部。眼鏡があれば眼鏡も |
  | `eyes` | 瞳の描き方 |
  | `paint` | 塗り方。影の無い塗りなら `flat colors`、グラデーションや影があれば `soft gradient colors and shading` |
  | `body` | 絵の下に見えている体と服 |
  | `glasses` | `<ref>` に眼鏡が描かれていれば `true` |
  | `sides` | 空のままにする。5-4 で、直らない所があったときに足す |
  | `inner` | 空のままにする。5-5 で、使う範囲を変えるときに足す |

確認: 次がエラーなく 3 つのパスを出すこと。

```bash
rows prompt grid; rows prompt bridge up; rows prompt bridge down
```

### 5-2. 正面の上下の絵を作る

中段に回転動画の 5 フレームを入れた 5x5 のシートを作り、上下の段を描かせる。使うのは中央の列 (正面) だけ。

```bash
rows canvas
sheet $O/rows/front/canvas.png $O/rows/prompts/grid.txt grid $O/rows/front/gen
```

眼鏡ありの絵なら、描かせたシートの眼鏡を消す。

```bash
rows prompt noglasses grid
sheet <grid の出力> $O/rows/prompts/noglasses-grid.txt grid-ng $O/rows/front/gen
```

切り出す。眼鏡なしの絵では `--ng` を付けない。

```bash
rows fronts --sheet <grid の出力> --ng <grid-ng の出力>
```

`out/<name>/rows/front/review.jpg` (左から +20°、+10°、0°、-10°、-20°) を開き、次をすべて満たすこと。

1. `中段のずれ` の行に `<- 見る` が付いていない
2. 5 つとも顔が左右を向いていない。鼻と口の中心が、顔の輪郭の中央にある
3. 左へ行くほど上を向いている。目と口の高さが +20° で一番高く、-20° で一番低い
4. 目・髪型・服が中央の絵と同じ
5. 眼鏡ありの絵なら、`rows/front/ng/` の 4 枚で眼鏡だけが消えている

満たさなければ、1〜4 は `sheet` の 1 つめから、5 は眼鏡を消す所からやり直す。3 回続けて満たさなければ止める。

### 5-3. 正面で上下を向く動画を作る

5-2 の絵を 10° ずつつなぐ動画を 4 本作る。瞳・口・線を、正面から上下の絵へ追うために使う。

```bash
rows videos front
```

`$O/rows/front/` に `*-bridge-p+00-p+10.mp4`、`*-bridge-p+10-p+20.mp4`、`*-bridge-p+00-p-10.mp4`、`*-bridge-p-10-p-20.mp4` ができる。
各動画を再生し、瞬きせず、顔が左右に回らずに、最初の絵から最後の絵まで動くこと。
瞬きは一瞬なので、3 コマおきくらいの細かさで並べて見る。
瞬きする動画は、種を変えても直らないことが多い。`$O/rows/prompts/bridge-up.txt` と `bridge-down.txt` の「No blinking, …」の文を、
「Both eyes stay wide open as the same <目の見た目> in every single frame.」のように肯定で書き直してから作り直す。
頭が止まっている間だけ瞬きするなら、そのコマを `ffmpeg` の `select` で抜いた動画を、新しい日時の名前で置いてもよい (名前の順で最後の動画が使われる)。
満たさない動画は `rows videos front --only p+00-p+10 --seed 2` のように、名前と前と違う種を付けて作り直す。1 本につき 3 回続けて満たさなければ止める。

### 5-4. 段の左右の絵を描かせる

5-4 と 5-5 は、まず `p+10` と `p-10` で行い、両方終わってから `p+20` と `p-20` で行う (20° の段は 10° の段のできた絵を見本にする)。
以下の `R` にその段の名前を入れ、段ごとに実行する。

```bash
R=p+10
rows design $R
rows prompt tilt $R
sheet $O/rows/$R/design.png $O/rows/prompts/tilt-$R.txt design $O/rows/$R/gen
rows cells $R --sheet <design の出力>
```

`design.png` は 4x4 の設定画で、1・3 行めが見本の段、2・4 行めがこの段 (正面だけ入っている)。描かせたシートから、
±30° と ±45° の絵を `rows/<段>/cells/` に切り出す (±60° は角度の並びを読ませるために描かせるだけで、使わない)。

`out/<name>/rows/<段>/review-cells.jpg` を開く。各列は上から「見本の段 / 描いた絵 / 違いの印」で、
赤が見本に無い線、青が見本から消えた線、橙が色の違い。次をすべて満たすこと。

1. `そのまま残すマスのずれ` の行に `<- 見る` が付いていない
2. `<- 見る` の付いた角度で、印の所の線や色が見本と本当に違っていない。線が傾きで動いただけなら満たしたとみなす
3. 耳の形、耳に髪がかかる範囲、髪の先が終わる位置、耳の前のあごの線の有無が、すぐ上の見本と同じ (この違いは検査に出ないことがある)
4. 左右の向きが見本と同じで、上下の傾きが正面の絵 (`rows/front/orig/<段>.png`) と同じくらいついている

1 を満たさなければ、`sheet` からやり直す。2〜4 を満たさない角度があれば、その角度だけを描き直す (例は ±45° のうち左と、右の 30°)。

```bash
rows redo $R --yaw -45 30
sheet $O/rows/$R/redo.png $O/rows/prompts/tilt-$R.txt redo $O/rows/$R/gen
rows cells $R --sheet <redo の出力> --yaw -45 30
```

同じ角度が 2 回続けて同じ理由で外れたら、見本の形を文で足してから描き直す。設定ファイルの `sides` の `left` (左向き、シートの 2 行め) か
`right` (右向き、4 行め) に、見本の絵の形を英語で 1 文書き、`rows prompt tilt $R` を実行し直す。書き方の例は `characters/yokko.json` にある。
1 つの段で描き直しが 5 回を超えたら止める。

鼻と口がつながった絵で、鼻の形だけが何度描いても変わる (上を向くと平たい鼻になる) ときは、見本の鼻と口を描いた絵へ移す。
`--at` には、置き換える角度ごとに見本の絵での口のだいたいの位置を書く。費用はかからない。

```bash
uv run $A/build/mouth_from_model.py $R --at="-45=338,440" --at="30=470,440"
```

**止めるモードのとき**: 2 つの段の `review-cells.jpg` がどちらも上を満たしたら、依頼した人に 2 枚を見せ、描き直す絵があるかを聞いて返事を待つ。
`p+10` と `p-10` のときは `rows/front/review.jpg` も見せる。

- 「よい」: 5-5 へ
- 描き直す段と角度を指された: 上の `redo` のコマンドでその角度だけを描き直し、もう一度見せる。理由も言われたら `sides` に足す
- 正面の絵を指された: 5-2 の `sheet` からやり直す (5-3 と、この段の 5-4 もやり直しになる)

### 5-5. 段の回転動画を作り、高さをそろえる

正面・±30°・±45° の絵から、回転動画を 1 段につき 5 本作る。

```bash
rows videos $R
```

できている動画は飛ばすので、ZeroGPU の割り当てを使い切ったというエラーで止まったら、エラーに出る待ち時間の後に同じコマンドを実行する。
最後に `できなかった動画:` の行が出ずに終わること。

使うフレームを取り出す。

```bash
rows frames $R
```

`out/<name>/rows/<段>/sheet-front.png` (3x3) と `sheet-side.png` (5x5) を開き、回る向きを確かめる。

- `sheet-front.png`: 2〜5 マスめが画面の左を、6〜9 マスめが右を、だんだん大きく向いている
- `sheet-side.png`: 1〜9 マスめが画面の左を向いてだんだん真横へ、10〜14 マスめが左 10° から 30° へ、15〜21 マスめが右を向いてだんだん真横へ、22〜25 マスめが右 15° から 30° へ並んでいる

逆へ回る動画があれば、そのファイルを手順 2 の逆再生のコマンドで置き換え、`rows frames $R` を実行し直す。

眼鏡ありの絵なら、2 枚の眼鏡を消して切る。眼鏡なしの絵なら、この 5 行は飛ばす。

```bash
rows prompt noglasses front
rows prompt noglasses side
sheet $O/rows/$R/sheet-front.png $O/rows/prompts/noglasses-front.txt ng-front $O/rows/$R/gen
sheet $O/rows/$R/sheet-side.png $O/rows/prompts/noglasses-side.txt ng-side $O/rows/$R/gen
rows ng $R --front <ng-front の出力> --side <ng-side の出力>
```

確認: `rows ng` の出力に `<- 見る` が付いた行が無く、描かせた 2 枚のどのマスにも眼鏡 (枠とつる) が残っていないこと。
満たさないシートは `sheet` で描き直す。同じシートが 3 回続けて満たさなければ止める。

目と口の高さを測り、正面の動画に合わせる (1 段 15 分ほど)。

```bash
rows sources --measure $R
AVATAR_OUT=out/$N/rows/$R/measure uv run $A/build/eyes_sam.py
AVATAR_OUT=out/$N/rows/$R/measure uv run $A/build/layers.py
rows fit $R
```

`rows fit` は動画ごとに、縦に動かした量 (`頭・目・口・あごの移動`) を出し、`rows/<段>/review-frames.jpg` を書く。
`目か口を測れたフレームが無い` で止まったら、その動画を下の「動画の作り直し」で作り直す。

`review-frames.jpg` を開く。見方は `review-cells.jpg` と同じで、使うフレームが yaw の順に並ぶ。見出しの最後が動画の名前。次を満たすこと。

1. `<- 見る` の付いたフレームで、印の所の線や色が見本と本当に違っていない
2. 隣のフレームと、耳の形・髪の先・あごの線がつながっている
3. 首と体に、隣のフレームに無い物が増えていない (検査はあごより下を見ない)。線どうしの細いすき間が黒くつぶれるだけなら満たしたとみなす

満たさないフレームがあれば、次の順に直す。

1. **使う範囲を変える**: 満たさないのが `front` か `left-in` / `right-in` の、正面に近い側のフレームだけのとき。設定ファイルの `inner` に、
   その段と側の `[正面の動画を使う最後の角度, 横の動画を使う最初の角度]` を書く (書かなければ `[15, 20]`)。
   1 つめは `front` の満たしているフレームのうち一番外の角度、2 つめは `left-in` / `right-in` の満たしているフレームのうち一番内の角度
   (1 つめより大きく、30 以下)。例: `"inner": {"p-20": {"left": [15, 25]}}`。書いたら `rows fit $R` を実行し直す
2. **動画の作り直し**: 1 で直らないとき。その動画だけを前と違う種で作り、`rows frames $R` からやり直す

   ```bash
   rows videos $R --only left --seed 2
   ```

動画の作り直しは 1 つの段につき 2 回まで。それでも残るフレームは、段と角度と違う所を README の「残っている問題」に記録して先へ進む。

**止めるモードのとき**: 2 つの段の `review-frames.jpg` を依頼した人に見せ、作り直す所があるかを聞いて返事を待つ。

- 「よい」: 次の段 (`p+20` と `p-20`) の 5-4 へ。4 段とも終わっていれば 5-6 へ
- 段と角度を指された: 上の 1、2 の順で直し、もう一度見せる

### 5-6. 5 段をまとめる

```bash
rows sources
```

出力に `pitch -20`、`-10`、`+0`、`+10`、`+20` の 5 行が出て、`+0` は 33 枚、`inner` を書いていない段は 29 枚であること。
`inner` を書いた段は、書いた範囲の分だけ 29 枚から増減する (例: `"left": [15, 25]` なら 20° が抜けて 1 枚減る)。

## 手順 6: 束を作る

### 6-1. 部品に分ける

```bash
uv run $A/build/eyes_sam.py
uv run $A/build/layers.py
uv run $A/build/sheet.py
AVATAR_OUT=$O uv run $D/outline.py
```

`outline.py` は奥の瞳が顔の輪郭に触れているキーの、瞳を消した跡を直す。土台の絵を書き換えるので、`layers.py` を実行するたびにその後で 1 回だけ実行する。
`outline.py` の `AVATAR_OUT` だけは、リポジトリのルートからのパス。

確認は手順 4-2 (`eye-masks.jpg` の段は、クリップの数だけ増える) と 4-3 (`sheet-layers.jpg`) の項目と同じ。
上下の段を作ったときは、続けて高さのずれを出す。

```bash
rows heights
```

`6px を超えるキー <数> 枚` が 0 枚ならそのまま進む。1 枚以上なら、並んだキーの段と動画を見る。

- 同じ段・同じ動画 (`rows-<段>/<動画>-…`) のキーが 3 枚以上ある: その動画だけ高さが外れている。その段の 5-5 の「目と口の高さを測り」からやり直す。
  やり直しても同じなら、記録して先へ進む
- それ以外: 1 枚ずつの測り間違いなので、そのまま進む

### 6-2. 束にまとめる

```bash
uv run $A/build/bundle.py --max-yaw 60 --measure-yaw
```

口が左右で非対称な絵 (犬) では、`--measure-yaw` の測り方が偏る (名目 -45° を -57°、+50° を +41° と測った)。
そのときは鼻など左右の中央にある点の横のずれを見て、回転が等速なら `--measure-yaw` を付けない。
端のキーで輪郭が崩れているときは `--max-yaw` を下げる (犬は 55)。

`--measure-yaw` は、絵から測った向きでキーを選ぶ (回転の速さが一定でない動画でも、キーがほぼ 5° おきに並ぶ)。
出力の最後が `<N> keys, <単体の数> simplices -> …/out/<name>/bundle` であること。`<N>` を記録する
(上下の段を作った yokko は 124〜125、左右だけなら 21〜25)。

```bash
jq '{keys: (.keys|length), yaw: ([.keys[].pose[0]]|[min,max]), pitch: ([.keys[].pose[1]]|unique), ponytail: ([.keys[]|select(.ponytail)]|length), glasses: ([.keys[]|select(.glasses)]|length), mouth: ([.keys[]|select(.mouth)]|length)}' $O/bundle/manifest.json
```

- `keys` と `mouth` が `<N>`
- `yaw` の最小が -45 以下、最大が 45 以上
- `pitch` が、上下の段を作ったときは `[-20,-10,0,10,20]`、作らないときは `[0]`
- `glasses` が、眼鏡ありの絵なら `<N>`、眼鏡なしの絵なら 0
- `ponytail`: yokko の着せ替えで髪の色を変えていなければ `<N>`。0 なら止める。別のキャラや髪の色を変えた絵では見ない

### 6-3. 1 つのメッシュでつなぐ (125 キーで 11〜18 分)

密なメッシュの束 `out/<name>-dist` を作り、眉を土台から取り出してから、全キーで 1 つのメッシュを共有する束 `out/<name>-shared` を作る。

```bash
uv run experiments/009-dense-flow/build/densify.py --bundle $O/bundle --out $O-dist/bundle --signal dist
AVATAR_OUT=out/$N-dist uv run $A/build/brows.py --sheet
uv run experiments/009-dense-flow/build/shared.py --bundle $O-dist/bundle --out $O-shared/bundle --near 13
```

- `densify.py` の最後の 2 行が `folded …, line offset …px, >3px …%` と `-> …/out/<name>-dist/bundle` であること
- `brows.py` の出力の 1 行めで分かれる
  - `眉 <本数> 本 / キー <キーの数>`: 眉を見つけて消した。続く `見つからない:` の行は前髪に隠れた眉なので、そのまま進む。
    `out/<name>-dist/sheet-brows.jpg` で、左の赤く塗った所が眉であり、右の絵で眉が消えていることを確かめる。
    眉でない所 (前髪の線、眼鏡の枠) が赤ければ、表情で線が動いて見えるだけなので、README の「残っている問題」に記録して進む
  - `眉が見つかったのは目 … のうち …% (< 50%)。眉が見えない絵として、眉の層は作らない`: 表情で眉が動かないだけで、ほかは動く。そのまま進む
- `shared.py` の最後の 2 行が `<P> points, <T> tris, folded <F>, line offset <X>px, >3px <Y>% (…s)` と `-> …/out/<name>-shared/bundle` であること。
  F、X、Y を記録する。F は「どれかのキーで裏返る三角形」の数で、横を大きく向いたキーで奥に隠れる髪に出る。ここでは止めない

### 6-4. 眼鏡の枠を値から描く (眼鏡ありの絵だけ)

眼鏡なしの絵ではこの手順を飛ばす。`<final>` は `<name>-shared`。

```bash
uv run $D/glasses.py --bundle $O-shared/bundle --sources $O/sources.json --out $O/glasses.json
uv run $D/bake.py --bundle $O-shared/bundle --values $O/glasses.json --out ../007-face-driven-avatar/out/$N-rims --rims
```

`<final>` は `<name>-rims`。`out/<name>/glasses.jpg` (キーごとの絵に、当てはめた枠を赤で重ねた一覧) を開き、どのキーでも赤い線が枠の上にあること。
外れたキーがあれば、その段と角度を README の「残っている問題」に記録して進む。

`bake.py` は、出力先に `bundle/` があると `がもうある` と出して止まる。作り直すときは、先に古い方の名前を変える。

```bash
mv $O-rims $O-rims-old-$(date +%Y%m%d-%H%M%S)
```

## 手順 7: ビューアと数で確かめる

`F` に `<final>` を入れる。端末を開き直したら、これも実行し直す。

```bash
F=<final>
jq -c .shared_mesh $A/out/$F/bundle/manifest.json
```

出力が `{"root":…,"step":6,"refine":6}` であること。

### 7-1. 一覧を撮る

```bash
AVATAR_OUT=out/$F uv run $A/build/capture.py --set all
```

`out/<final>/sheet-viewer-*.jpg` を開いて確かめる。

- basic: 9 コマすべてにキャラが出ていて、左右の向き・口の開き・閉じ目・ウインクが見出しのとおりになっている。
  口や輪郭が二重になっていない。閉じた目の下に、瞳の色や灰色のまだらが残っていない
- tilt: 「眼鏡なし」のコマで眼鏡が消えている (眼鏡なしの絵ならどのコマにも眼鏡が無い)
- expr: 列の見出し (neutral, smile, angry, jito, sad, kira) のとおりに目と口が変わっている。kira は瞳の中に白い星と丸が見える。
  眉が二重に見えるコマや、眉が動かないコマがあっても、表情の値が絵に合っていないだけなので満たしたとみなす
- pitch (上下の段を作ったときだけ): 1 段めの 3 コマが上向き、3 段めの 3 コマが下向きで、顔が二重に透けていない

満たさなければ、どのコマが違うかを記録して止める。

### 7-2. ちらつきと滑らかさを測る (束ごとに 10〜20 分)

```bash
AVATAR_OUT=out/$F uv run $A/build/flicker.py
AVATAR_OUT=out/$N-dist uv run $A/build/flicker.py
```

どちらも出力の最後の行が `hold pops/s P (simplex switches S), sweep spike max R, move rough M spike max V` の形であること。
束ごとに P、S、R、M、V を記録する。

### 7-3. 合格の基準

次をすべて満たせば合格。

| 基準 | 意味 |
| --- | --- |
| `<final>` の P が 1 未満 | 顔を止めたときに線がちらつかない |
| `<final>` の M が `<name>-dist` の M の 1.1 倍以下 | 顔を動かしたときの滑らかさが、密なメッシュの束より悪くない |
| `<final>` の V が `<name>-dist` の V の 1.1 倍以下 | 顔を動かしたときの跳びが、密なメッシュの束より大きくない |

M と V は動かし方の経路とキャラの絵で大きさが変わるので、同じ絵の `<name>-dist` と比べる。1.1 倍の余裕は、差が出ないはずの 2 つの束で出た差
(M で 2%、V で 3% ほど) の 3 倍以上に取った。S と R は記録するだけで、基準にしない
(理由は [wiki](../../wiki/findings/tracking-flicker-at-simplex-edges.md))。

これまでの値 (比べる目安。合否には使わない):

| 束 | 上下のキー | P | M | V | R | folded |
| --- | --- | --- | --- | --- | --- | --- |
| yokko 共有メッシュ、上下の段あり (`out/rows-yokko-rims`) | あり | 0.00 | 0.338 | 4.1 | 21.51 | 1412 |
| yokko 密なメッシュ、上下の段あり (`out/rows-yokko-dist`、遊びあり) | あり | 0.16 | 0.508 | 29.9 | 2.64 | 1075 |
| yokko 共有メッシュ (`009/out/orbit-keys-yaw-shared6`) | あり | 0.02 | 0.392 | 8.6 | 3.78 | 52 |
| yokko 密なメッシュ (`009/out/orbit-keys-yaw-dist`、遊びあり) | あり | 0.05 | 0.546 | 22.1 | 2.31 | 287 |
| クジラ 共有メッシュ (`out/whale-shared`) | なし | 0.13 | 0.449 | 25.9 | 4.05 | 794 |
| クジラ 密なメッシュ (`out/whale-dist`、遊びあり) | なし | 0.13 | 0.441 | 26.5 | 3.35 | 52 |
| 犬 共有メッシュ (`out/dog-shared`) | なし | 0.03 | 0.456 | 13.4 | 13.36 | 0 |
| 犬 密なメッシュ (`out/dog-dist`、遊びあり) | なし | 0.03 | 0.437 | 14.8 | 2.73 | 0 |
| 線画の犬 共有メッシュ (`out/dog-flat-shared`) | なし | 0.63 | 0.350 | 16.1 | 4.0 | 0 |
| 線画の犬 密なメッシュ (`out/dog-flat-dist`、遊びあり) | なし | 未測定 | 0.342 | 14.2 | 未測定 | 0 |

満たさない基準があれば、その値と `out/<final>/flicker.jpg` (一番ちらついたコマ、一番跳んだコマ、動かして一番跳んだコマの前後) を
README の「残っている問題」に記録して止める。

最後にブラウザで完了の条件の 4 を確かめる。

```text
http://localhost:8124/007-face-driven-avatar/?bundle=out/<final>/bundle/manifest.json
```

## やり直すとき

どこからやり直すかは、変えた物で決まる。矢印の先を順に全部やり直す。

| 変えた物 | やり直す所 |
| --- | --- |
| 設定ファイルの `sides` | その段の 5-4 → 5-5 → 5-6 → 6 → 7 |
| 設定ファイルの `inner` | その段の `rows fit` → 5-6 → 6 → 7 |
| `p+10` か `p-10` の絵か動画 | その段の続き → 同じ側の 20° の段 (`p+20` か `p-20`) の 5-4 から → 5-6 → 6 → 7 |
| `p+20` か `p-20` の絵か動画 | その段の続き → 5-6 → 6 → 7 |
| 正面の絵 (5-2) | 5-3 から全部 |
| 回転動画 (手順 2、3) | 手順 4 から全部 |

- 回転動画を作り直したときは、`out/<name>/frames/` の名前を変えてから 4-1 を実行する (`sources.py` は、フレームがあると展開し直さない)。
  正面で上下を向く動画を作り直したときは、`out/<name>/rows/front/frames/` も同じ
- 4-1 の `sources.py` を実行し直すと `out/<name>/sources.json` が左右だけに戻る。手順 6 の前に `rows sources` を実行し直す
- `rows videos` は、できている動画を飛ばす。作り直すときは `--only` で名前を指す。同じ名前の動画が複数あると、一番新しい物を使う
- `eyes_sam.py`、`layers.py`、`bundle.py`、`densify.py`、`shared.py` は、前の出力を上書きするか消して作り直す。`bake.py` だけは上書きしない (6-4)
- `eyes_sam.py` の `eye-masks.npz` が無いと、`layers.py` は瞳を絵の黒いかたまりから探す。黒く塗った瞳の絵でしか取れないので、移さない
- 生成の記録 (モデル・プロンプト・費用) は出力の横の `.json` と `outputs/log.jsonl` に残る
- 公開バケットに置いた動画を取り下げるときは次を実行する。眼鏡を消した動画を作り終えた後なら、取り下げても手順 4 以降に影響しない

  ```bash
  gcloud storage rm gs://pokutuna-public/moemoe-avatar2d/<name>-orbit.mp4
  ```

- `gen_image.py` / `gen_video.py` が `401` で失敗したら API キーが無効 (期限切れなど)。OpenRouter でキーを作り直して `.env` を更新し、共通の準備からやり直す
- `out/` は gitignore されているので、作った束はコミットされない。設定ファイル `characters/<name>.json` はコミットの対象になる
