#!/usr/bin/env bash
# 上下の隣どうしのマスを、先頭 + 末尾を固定した短い動画でつなぐ (対応点を追うためだけに使う)。
# 使い方: リポジトリのルートで `set -a; . ./.env; set +a` してから
#   bash experiments/008-grid-keys/build/gen_bridges.sh [yaw ...]
set -euo pipefail
D=experiments/008-grid-keys
ORBIT=experiments/007-face-driven-avatar/out/frames/orbit
YAWS=${*:-"-30 -15 0 15 30"}
cell() { # pitch yaw -> path
  if [ "$1" = 0 ]; then printf "%s/%04d.png" $ORBIT $(( ((-$2 / 5) % 72 + 72) % 72 )); else
  printf "%s/out/cells/orig/p%+03d_y%+03d.png" $D $1 $2; fi
}
run() { # from_pitch to_pitch yaw dir
  local name; name=$(printf "br-y%+03d-p%+03d-p%+03d" $3 $1 $2)
  if ls $D/out/videos/*-$name.mp4 >/dev/null 2>&1; then echo "skip $name"; return; fi
  uv run tools/gen_video.py -m alibaba/wan-3.0 --first-frame "$(cell $1 $3)" --last-frame "$(cell $2 $3)" \
    --prompt-file $D/prompts/bridge-$4.txt --aspect-ratio 1:1 --resolution 480p --duration 2 --seed 1 \
    --no-audio --name $name -o $D/out/videos 2>&1 | tail -2
}
for y in $YAWS; do
  run 0 10 $y up & run 10 20 $y up & run 0 -10 $y down & run -10 -20 $y down &
  wait
done
