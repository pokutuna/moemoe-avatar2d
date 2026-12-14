#!/bin/bash
# リポジトリのルートで実行する。010 の束 (左右 + 上下) を experiments/007-face-driven-avatar/out/010 に作る。
# outputs/videos/ にある 010-tilt-*-b1/b2 の動画を out/videos/010/ に写してから使う。B2 と B1 がそろわない上下の動画は 007 の作り方になる
set -e
D=experiments/007-face-driven-avatar
V=$D/out/videos
F=$V/010
mkdir -p $F
for v in up2-f00 up-f69 up2-f66 up-f03 up-f06 down-f00 down-f69 down-f66 down-f03 down-f06; do
  for b in b1 b2; do
    src=$(ls outputs/videos/*-010-tilt-$v-$b.mp4 2>/dev/null | tail -n 1)
    [ -n "$src" ] && cp $src $F/tilt-$v-$b.mp4
  done
done
ng() { ls $V/ng/*-007-tilt-$1-ng.mp4 | tail -n 1; }
T=()
FL=()
add() { # 向き yaw 動画名 (trim) ng のっぺらぼうの元の名前
  T+=(--tilt "$1,$2,$V/trim/007-tilt-$3.mp4,$4")
  # 両方そろわない動画は 007 の作り方 (元の絵から部品を消す) のまま
  if [ -f $F/tilt-$5-b2.mp4 ] && [ -f $F/tilt-$5-b1.mp4 ]; then
    FL+=(--tilt-faceless "$1,$2,$F/tilt-$5-b2.mp4,$F/tilt-$5-b1.mp4")
  else
    echo "のっぺらぼう版が無い: $5" >&2
  fi
}
add up 0 up2-f00-eyes $V/ng/007-tilt-up2-f00-eyes-ng.mp4 up2-f00
add up -15 up-f03 $(ng up-f03) up-f03
add up 15 up-f69 $(ng up-f69) up-f69
add up -30 up-f06 $(ng up-f06) up-f06
add up 30 up2-f66 $(ng up2-f66) up2-f66
for p in "0 f00" "-15 f03" "15 f69" "-30 f06" "30 f66"; do
  set -- $p
  add down $1 down-$2 $(ng down-$2) down-$2
done
export AVATAR_OUT=out/010
uv run $D/build/sources.py --orbit imgs/yokko-orbit.mp4 \
  --orbit-ng experiments/006-ai-part-removal/media/flux-video-edit-glasses.mp4 \
  --orbit-faceless $F/orbit-faceless.mp4 --orbit-faceless-glasses $F/orbit-faceless-glasses.mp4 \
  "${T[@]}" "${FL[@]}"
uv run $D/build/layers.py
uv run $D/build/bundle.py --max-yaw 60
uv run $D/build/brows.py
