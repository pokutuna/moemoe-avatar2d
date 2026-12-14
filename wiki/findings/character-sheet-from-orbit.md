---
type: Finding
title: 三面図は回転動画から切り出す
description: キャラの三面図 (正面・横・背面) は、画像生成で描かせるより、すでにある 360° 回転動画からフレームを切り出したほうが元の絵に近い。Codex の内蔵画像生成で描かせた三面図は、線が滑らかになって顔の形も変わった。表情シートは別ページ
tags: [image-generation, video-generation]
timestamp: 2026-12-13T23:00:00+09:00
sources:
  - imgs/yokko-orbit.mp4
  - imgs/yokko-gen.png
  - outputs/images/orbit-turnaround-8.png
  - outputs/images/20261213-214508-sheet-turnaround.png
---

# 三面図は回転動画から切り出す

2026-12-13 に、表情差分の前に作る設定画 ([設定画を画像生成で作るノウハウ](../research/character-sheet-generation.md)) を試した。
`outputs/` は git 管理外なので、下の画像はリポジトリには無い。同じコマンドで作り直せる。

## 結論

- 三面図は、手順書 (`experiments/007-face-driven-avatar/RUNBOOK.md` の手順 2) で作る 360° 回転動画から切り出す。画像生成で描かせない
- 画像生成は、回転動画では作れないもの (表情差分など) に使う

## 回転動画から切り出す

回転動画は 73 フレームで 1 周するので、`i` 番目のフレームが `5i°` ([回転動画の向き](orbit-video-yaw.md))。45° おきなら 0, 9, 18, ..., 63 番。

```bash
ffmpeg -v error -y -i imgs/yokko-orbit.mp4 \
  -vf "select='eq(n\,0)+eq(n\,9)+eq(n\,18)+eq(n\,27)+eq(n\,36)+eq(n\,45)+eq(n\,54)+eq(n\,63)',scale=384:384,tile=4x2:padding=8:color=white" \
  -frames:v 1 -fps_mode vfr outputs/images/orbit-turnaround-8.png
```

- 線の粗さ・顔の形・配色が元の絵と同じ。横顔と背面も破綻せず、おさげは全角度で同じ側にある
- 180° 付近の背面は髪の塊に見える。手順書で崩れが無いと確かめるのは正面から左右 60° までなので、背面は参考程度
- 費用は 0 (動画はもうある)

## 画像生成で描かせた三面図 (採用しない)

Codex CLI (gpt-6.1-sol) に、内蔵の画像生成 (`image_gen`) で `imgs/yokko-gen.png` を参照させて描かせた。プロンプトは `outputs/images/20261213-214508-sheet-turnaround.txt`。

- 横長 1672×941。バストアップの正面・3/4・横・背面と、眼鏡・髪留めの拡大
- 髪・眼鏡・服・配色は揃ったが、線が滑らかになり手描き感が薄れた。正面の顔の形も元の絵と違う
- これを基準にすると、以後の生成が元の絵から少しずつずれていく。ユーザーの評価も「いまいち、回転動画のほうがいい」

## 表情シート

画像生成の出番である表情シートは [表情シートを画像生成で作る](expression-sheet-generation.md) にまとめた。

## 関連

- [設定画を画像生成で作るノウハウ](../research/character-sheet-generation.md)
- [回転動画の向き](orbit-video-yaw.md)
- [向きのキーを 1 枚のシートで生成する](keyframe-sheet-generation.md)
- [表情シートを画像生成で作る](expression-sheet-generation.md)
