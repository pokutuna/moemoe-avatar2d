#!/usr/bin/env bash
# 008 のシートの上下の段で、左右の隣どうしのマスを先頭 + 末尾を固定した短い動画でつなぐ。
# 中間のフレームを足すキーにし、残りのフレームは対応点を追うのに使う。
# 使い方: リポジトリのルートで `set -a; . ./.env; set +a` してから
#   bash experiments/009-dense-flow/build/gen_hbridges.sh [pitch ...]
# できている動画は飛ばす。作り直すときは REDO="p+10-y+00-y+15 ..." で名前を渡す (新しい方が使われる)。
# 同じ指示で作り直すときは SEED=2 などで seed を変える (同じ指示と seed では同じ動画が返る見込み。未確認)。
# 向きを書かない指示 (prompts/bridge-turn.txt) では、半分ほどが逆へ回ってから戻ったので、右へ回ると書く。
# yaw が増えると顔は絵の右を向く
set -euo pipefail
D=experiments/009-dense-flow
CELLS=experiments/008-grid-keys/out/cells/orig
PITCHES=${*:-"10 20 -10 -20"}
mkdir -p $D/out/videos
run() { # pitch from_yaw to_yaw
  local name; name=$(printf "hb-p%+03d-y%+03d-y%+03d" $1 $2 $3)
  if [[ " ${REDO:-} " != *" ${name#hb-} "* ]] && ls $D/out/videos/*-$name.mp4 >/dev/null 2>&1; then
    echo "skip $name"; return
  fi
  uv run tools/gen_video.py -m alibaba/wan-3.0 \
    --first-frame "$(printf "%s/p%+03d_y%+03d.png" $CELLS $1 $2)" \
    --last-frame "$(printf "%s/p%+03d_y%+03d.png" $CELLS $1 $3)" \
    --prompt-file $D/prompts/bridge-turn-right.txt --aspect-ratio 1:1 --resolution 480p --duration 2 --seed ${SEED:-1} \
    --no-audio --name $name -o $D/out/videos 2>&1 | tail -2
}
for p in $PITCHES; do
  run $p -30 -15 & run $p -15 0 & run $p 0 15 & run $p 15 30 &
  wait
done
