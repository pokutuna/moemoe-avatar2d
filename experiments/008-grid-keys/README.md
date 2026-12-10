# 008 grid keys

007 の上下のキーの間に出る二重の透けを減らす実験。上下のキーを 1 本ずつ別の動画で作るのをやめ、
**向きのキーを 1 枚のシートにまとめて画像生成で描かせる**。元ネタ ([あいびぃ氏の事例](../../wiki/research/2d-avatar-ivy432hz.md)) の 3x3 を、その先の 5x5 (yaw −30〜30° × pitch −20〜20°) まで広げた。

- 入力シート: 007 の回転動画の実フレーム (yaw −30, −15, 0, 15, 30°) を中段に並べ、上下 2 段ずつを空けた 5x5 の絵
- 画像生成: Nano Banana 3 (`google/gemini-nano-banana-3`, 4K) に空いた段を描かせる。中段はほぼそのまま残る
- 眼鏡なし: できたシートを丸ごと 1 回の編集で眼鏡なしにする (25 マス全部が 1 回で消えた)
- つなぐ動画: 上下の隣どうしのマス (pitch 0→±10, ±10→±20) を、先頭と末尾を固定した 2 秒の動画 (Wan 3.0) でつなぐ。動画のフレームは対応点を追うためだけに使い、キーにはしない
- 束: 007 の `layers.py` / `bundle.py` / ビューアをそのまま使う (中段の 25 キー + シートの 20 キー = 45 キー)

ゴールと入力 (まね・スライダー・カメラ) は 007 と同じ。

## 結果

![007 と 008 の、キーとキーのちょうど間の向き](out/compare-between.jpg)

`out/compare-between.jpg` (生成物なのでリポジトリには入らない。下の手順で作り直せる)。
どれも yaw −22.5, 7.5, 22.5° × pitch +15, +5, −5, −15° で、008 の格子では全部が 4 つのキーのちょうど真ん中になる。

- **キーそのものがきれいになった**。007 の上下のキーにあった、目の崩れ・まつげが増える問題が無い。シートの中で 25 マスが同じ絵柄で描かれ、眼鏡を消しても目が変わらない
- **目・眼鏡が二重に透けなくなった** (007 の左上 yaw −22.5 pitch +15 では瞳と眼鏡が二重。背景の灰色のしみも無くなった)
- **頭の外形のうすい二重線は残った**。pitch ±15 (±10 と ±20 の間) の頭のてっぺん・ほおの輪郭に、灰色のもう 1 本の線が出る
- 右の列 (yaw +22.5) は、はじめ yaw +30 の列のつなぐ動画が作れず直接つないでいたため、pitch ±5 であごやほおの線が二重になった。動画を足して作り直すと、ほかの列と同じになった (2026-12-11)
- **つなぐ動画が要る**: 動画を使わずマスどうしを直接 LK で追う束 (`out/direct/`) は、目・眼鏡・口がはっきり二重になる (上の右)

### 対応点の追い方の比べ

`build/compare_hops.py`。隣り合うマスで、角を 300 個ほど取って追い、往復で戻る点の数と戻りの誤差 (p90) を数えた。

| 区間 | 直接 LK で 1 歩 | つなぐ動画を 2 フレームおきにたどる |
| --- | --- | --- |
| pitch 0 → ±10 | 225〜251 点残る、誤差 0.33〜0.46px | 157〜258 点、0.20〜1.23px |
| pitch ±10 → ±20 | 156〜187 点、0.44〜0.67px | 154〜227 点、0.51〜0.93px |

数だけ見ると直接の方が良く見えるが、束にすると直接の方がはっきり二重になる。
線画では、平行に並ぶ別の線に乗り移っても往復で戻ってしまう (往復の検査を通る外れ) と考えている (推測。点ごとの正誤は確かめていない)。
動画で少しずつたどる方が、こうした乗り移りが起きにくい。

### 画像生成で分かったこと

- **Nano Banana 3 は中段を崩さない**。中段のマスの入力とのずれは 0.5px 以内、倍率 1.000、色の差 (MAE) 約 3
- **外の段を小さく描く**。上下 10° の段は約 0.95 倍、20° は約 0.9 倍。そのままだと上下でキーの頭の大きさが変わり、混ぜると輪郭が二重になる。`cut_sheet.py` で、同じ列の中段と頭の幅が同じになるよう、マスの下端 (肩) を軸に拡大した (±10 は約 1.05 倍、±20 は 1.10〜1.13 倍)
- **±20° の段は少し横を向きすぎる**。例えば yaw 15 pitch +20 のマスは、yaw 15 pitch +10 より耳が大きく見え、yaw 20〜25° くらいに見える (目視)。yaw 15 で pitch を 0 → 20 に動かすと、途中から顔が少し右へ回る (`out/sheet-viewer-sweep.jpg`)
- Nano Banana 2.1 でも 3x3 は描けたが、Nano Banana 3 の方がマスどうしの絵柄がそろい、上を向いた絵に白目が見える (`out/gen/` の 3x3 の 2 枚)
- シートの眼鏡は 1 回の編集で 25 マス全部から消えた。007 で動画編集 (FLUX) が足したまつげは出なかった

### 動画生成 (つなぐ動画) で分かったこと

- Wan 3.0 (`alibaba/wan-3.0`)、480p、1:1、2 秒、seed 1、音なし: 640x640、30fps、60 フレーム、1 本 $0.06
- 最初の試し (汎用の指示) では途中で首を振ったり傾けたりした。`prompts/bridge-{up,down}.txt` で向きを書き、左右に回さない・傾けないと書いた
- 試しの 1 本 (yaw 0, pitch 0→10) をフレームごとに往復で追うと、273 点中 177 点が残り、戻りの誤差は中央値 0.19px、p90 0.81px。頭のてっぺんの外形の点は途中で消えた。上の「頭の外形のうすい二重線」はこれと合っている (推測)

### 007 の `layers.py` に足したこと

シートのマスどうしは離れているので、瞳と口を前のフレームの位置の近くで探すと、±20° のマスで見失った。
前の位置の近くに無いときだけ、前のフレームから LK で動いた先を予想して、その近くを探すようにした (`flow_at`)。
007 の `layers.py` をやり直し、43 キーの瞳と口の見つかり方と位置 (2px 以内) が変わらないことを確かめた。

## 使い方

ビューア: リポジトリのルートで `python3 -m http.server 8123` を実行し、`http://localhost:8123/experiments/008-grid-keys/` を開く (007 のビューアに 008 の束を渡すページへ移る)。
直接つないだ束は `http://localhost:8123/experiments/007-face-driven-avatar/?bundle=../008-grid-keys/out/direct/bundle/manifest.json`。

### 作り直す

007 の素材 (`experiments/007-face-driven-avatar/out/frames/orbit/` と `out/sources.json`) が先に要る。
API を呼ぶ手順は、リポジトリのルートで `set -a; . ./.env; set +a` してから実行する (`OPENROUTER_API_KEY`)。

```bash
D=experiments/008-grid-keys
# 1. 入力シート (中段 = 回転動画のフレーム)
uv run $D/build/make_canvas.py --yaws=-30,-15,0,15,30 --rows 5 --lines -o $D/out/canvas-5x5.png
# 2. 上下の段を描かせる → out/gen/<日時>-grid5x5-nb3.jpg
uv run tools/gen_image.py -m google/gemini-nano-banana-3 -i $D/out/canvas-5x5.png \
    --prompt-file $D/prompts/grid-5x5.txt --aspect-ratio 1:1 --resolution 4K --name grid5x5-nb3 -o $D/out/gen
# 3. シートの眼鏡を消す → out/gen/<日時>-grid5x5-nb3-ng.jpg
uv run tools/gen_image.py -m google/gemini-nano-banana-3 -i $D/out/gen/<日時>-grid5x5-nb3.jpg \
    --prompt-file $D/prompts/remove-glasses-sheet.txt --aspect-ratio 1:1 --resolution 4K --name grid5x5-nb3-ng -o $D/out/gen
# 4. マスに切り、中段に大きさをそろえる → out/cells/
uv run $D/build/cut_sheet.py --sheet $D/out/gen/<日時>-grid5x5-nb3.jpg --sheet-ng $D/out/gen/<日時>-grid5x5-nb3-ng.jpg
# 5. 上下の隣どうしをつなぐ動画 (20 本、$1.2) → out/videos/。できている区間は飛ばす
bash $D/build/gen_bridges.sh
# 6. 007 の形の sources.json にまとめ、007 のスクリプトで束を作る
uv run $D/build/sources.py                      # 動画の無い区間は直接つなぐ (そう表示する)
cd experiments/007-face-driven-avatar
export AVATAR_OUT=../008-grid-keys/out
uv run build/layers.py
uv run build/bundle.py --max-yaw 60
uv run build/capture.py --set between           # pitch, sweep も。静的サーバが要る
```

直接つなぐ束は `sources.py --hop direct --out experiments/008-grid-keys/out/direct` のあと `AVATAR_OUT=../008-grid-keys/out/direct` で同じように作る。

| スクリプト | 出力 |
| --- | --- |
| `build/make_canvas.py` | 入力シート (中段だけ描いた絵) |
| `build/measure.py` | マスの切り出しと頭の外接矩形 (`cut_sheet.py` が使う)。単体で動かすと中段のずれと各マスの頭の大きさを出す |
| `build/cut_sheet.py` | `out/cells/{orig,ng}/p<pitch>_y<yaw>.png`、`out/cells/cells.json` (拡大率と移動量)、`out/cells/sheet.jpg` |
| `build/gen_bridges.sh` | `out/videos/<日時>-br-y<yaw>-p<from>-p<to>.mp4` |
| `build/sources.py` | `out/sources.json`、`out/frames/<動画>/` |
| `build/compare_hops.py` | 対応点の追い方の比べ (上の表) |

## 残っていること

- **頭の外形のうすい二重線**。外形の点がつなぐ動画の途中で消える。形がそろったキーどうしなので、輪郭を弧長で対応させる方法が効くかもしれない (未確認)
- **±20° の段が横を向きすぎる**。プロンプトで yaw を保つよう書き足すか、±20 の段だけ作り直す (未確認)
- **格子の外 (|yaw| > 30° で上下を向く) は崩れる**。yaw ±60° の中段のキーと yaw ±30° の上下のキーを結ぶ細長い三角形で混ぜるため (`out/sheet-viewer-pitch.jpg` の最後の 2 つ)。007 の「範囲外」と同じ

## 費用

| 項目 | 費用 |
| --- | --- |
| 3x3 シート (Nano Banana 2.1 / 3、各 1 枚) | $0.060 + $0.074 |
| 5x5 シート (Nano Banana 3, 4K) | $0.128 |
| 5x5 シートの眼鏡を消す | $0.122 |
| つなぐ動画 (試し 1 本 + 20 本、Wan 3.0) | $0.06 + $1.20 |
| 計 | 約 $1.64 |
