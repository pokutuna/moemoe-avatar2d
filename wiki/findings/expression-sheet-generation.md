---
type: Finding
title: 表情シートを画像生成で作る
description: 元の絵 1 枚から 3x3 の表情シートを画像生成で作った。手動で切り替える表情と生成のサンプルに使う 9 種 (笑顔・怒り・悲しみ・驚き・困り・照れ・キラキラ目・ジト目・恐怖) を、口を固定した版と口も変える版の 2 枚に分ける。Codex の内蔵画像生成 (2 回目) と Nano Banana 3 を比べ、ユーザーの評価は Codex の版が上 (ジト目だけは Nano Banana 3 が良い)。Nano Banana 3 は線の粗さ・構図が元の絵に近く、口固定の版は 9 マスの位置が 1-2px 以内で揃うが、表情の出来では選ばれなかった。プロンプト全文を載せる
tags: [image-generation, openrouter]
timestamp: 2026-12-13T23:45:00+09:00
sources:
  - imgs/yokko-gen.png
  - outputs/images/20261213-214508-sheet-expressions.png
  - outputs/images/20261213-215901-expr9-mouth-fixed.png
  - outputs/images/20261213-215901-expr9-mouth-free.png
  - outputs/images/20261213-221732-expr9-nb3-mouth-fixed.jpg
  - outputs/images/20261213-221726-expr9-nb3-mouth-free.jpg
  - outputs/images/cmp-orig-nb3-codex-angry.png
---

# 表情シートを画像生成で作る

2026-12-13 に試した。方針は [設定画を画像生成で作るノウハウ](../research/character-sheet-generation.md) に沿う。
三面図は画像生成で描かせず回転動画から切り出す ([三面図は回転動画から切り出す](character-sheet-from-orbit.md))。
`outputs/` は git 管理外なので、下の画像はリポジトリには無い。

## 結論

- ~~モデルは Nano Banana 3 (`google/gemini-nano-banana-3`) を使う。元の絵との近さで Codex の内蔵画像生成より良い~~
  - 訂正 (同日): 両方を見たユーザーの評価は「前 (Codex) の方が良い、ジト目はいいけど」。表情シートは Codex の 2 回目の版を使い、ジト目は Nano Banana 3 の版を使う。線や構図の近さ (測れる指標) と、表情として良いかは一致しなかった
- 表情は使い道から選ぶ: 手動で切り替える表情 (トラッキングでは取れないもの) と、以後の画像・動画生成に渡すサンプル。9 種は 笑顔 / 怒り / 悲しみ / 驚き / 困り / 照れ / キラキラ目 / ジト目 / 恐怖
- 口の扱いで 2 枚に分ける
  - 手動切り替え用: 口を元の閉じた笑顔の線で固定し、眉・目・頬・漫画の記号だけで表情を作る。口は 007 が描くので、ここからは眉・目・記号を部品として取る
  - 生成のサンプル用: 口も表情に合わせて変え、顔全体で感情が読める絵にする
- 漫画の記号 (怒りマーク、汗、涙、頬の斜線、瞳のきらめき、青い縦線) は表情の一部として描かせてよい

## Nano Banana 3 (ジト目だけ採用)

`tools/gen_image.py -m google/gemini-nano-banana-3 -i imgs/yokko-gen.png --prompt-file <下のプロンプト> --resolution 2K`。2 枚を並列で、各 20 秒ほど、合計 $0.13。

| 用途 | ファイル (`outputs/images/`) |
| --- | --- |
| 手動切り替え (口固定) | `20261213-221732-expr9-nb3-mouth-fixed.jpg` |
| 生成のサンプル (口も変える) | `20261213-221726-expr9-nb3-mouth-free.jpg` |

- 2048×2048 の JPEG。2 枚とも 1 回で通った
- 線の太さと揺らぎ、顔の形、構図 (頭の大きさ、肩の切れ方) が元の絵とほぼ同じ。比較は `outputs/images/cmp-orig-nb3-codex-angry.png` (左から元の絵、Nano Banana 3、Codex の「怒り」)
- 口固定の版は、各マスの線のある範囲 (外接矩形) が 9 マスで 1-2px 以内で一致した。マスを等分に切るだけで部品の差分が取れそう (未検証)
- 口も変える版は、列ごとに横へ最大 21px、行ごとに縦へ最大 28px ずれた。大きさは同じなので平行移動で合わせられる
- 表情は Codex の版より強く出る (悲しみの下がった口と涙、恐怖の青ざめなど)
- Nano Banana 3 の版が選ばれなかった理由は聞いていない。推測: 表情が強すぎる (怒りの鼻筋の影、悲しみの口)、記号が大きく眼鏡に重なる、キャラがマスいっぱいで窮屈
- 気になる点
  - 恐怖の青い縦線と影が眼鏡のレンズにかかっている。部品として切り出すなら、記号と眼鏡が重なる
  - 口固定の版の恐怖は、瞳の周りに震えの線がある。眼鏡の外にもはみ出している
  - 照れの頬の斜線が赤く、元の絵の黒い短い線とは違う (指示どおり)

### プロンプト

共通部分:

```text
The attached image is the one and only reference for this character: identity, art style, colors and front-facing composition. Reproduce her exactly.

Character (identical in every cell): round wide face, big head and small upper body, brown hair with side-swept bangs, one ponytail hanging over the shoulder on the image's right side with a pink hair tie, thin black oval glasses, black oval pupils with two small white highlights, pink crew-neck top, pink blush with short black lines on the cheeks.

Style: the same simple flat 2D illustration as the reference. Keep the thick, slightly wobbly hand-drawn black outlines exactly as rough as the reference — do not smooth or clean up the lines. Flat colors only; no new shading, gradients, rendering or hair detail. Plain pure white background, flat lighting.

Layout: one square expression sheet, an invisible evenly spaced 3x3 grid with 9 copies of the character. Every cell is the same front-facing bust-up as the reference, with the same size, the same position inside its cell, the same head-top and shoulder height. Leave clear white space between cells; no character touches another. No grid lines, no text, no labels, no numbers.

Locked in all 9 cells: face outline, hair, bangs, ponytail, hair tie, body, top, head-to-body ratio, pose, colors, and the glasses. The glasses keep the exact oval lens shape and position of the reference in every cell; they never bend, squash or follow the eyebrows or eyelids. Eyes and eyelids are drawn inside the lenses as separate lines; eyebrows sit on the skin above the frames without touching them.

Manga symbols (anger vein mark, sweat drop, tears, blush hatching, sparkles in the eyes, blue vertical gloom lines) may be drawn as part of an expression.

Expressions, in reading order (do not write their names):
Top row: 1 happy, 2 angry, 3 sad
Middle row: 4 surprised, 5 troubled, 6 embarrassed
Bottom row: 7 sparkling eyes, 8 half-lidded deadpan stare (jito-me), 9 frightened
```

手動切り替え用 (口固定) は、共通部分の後ろにこれを足す:

```text
MOUTH IS FIXED: in all 9 cells the mouth is the reference's closed smile — the same single black curve with the same shape, position, length and thickness. Never open it or change it, even for angry, sad, surprised or frightened. Show each emotion only with eyebrows, eyes, cheeks and manga symbols:
1 happy: both eyes closed as upward arcs (^ ^), relaxed happy brows
2 angry: inner brow ends pulled down, sharp narrowed eyes, red anger vein mark near the temple
3 sad: inner brow ends raised, watery eyes, a small tear
4 surprised: brows raised high, eyes wide open with small pupils
5 troubled: brows in a worried slant, uneasy eyes, one small sweat drop
6 embarrassed: soft brows, eyes slightly lowered, deeper pink blush with hatching
7 sparkling eyes: large pupils with star-shaped sparkle highlights, delighted brows
8 jito-me: upper eyelids lowered flat to cover half the eye, flat brows, unimpressed look
9 frightened: brows raised and wavering, tiny pupils, blue vertical gloom lines on the forehead, a sweat drop
```

生成のサンプル用 (口も変える) は、共通部分の後ろにこれを足す:

```text
The mouth changes with each emotion, so the whole face reads clearly. Draw mouths in the same flat style; the inside of an open mouth is a flat pink/dark fill like the reference's palette.
1 happy: both eyes closed as upward arcs (^ ^), wide open smiling mouth
2 angry: inner brow ends pulled down, sharp narrowed eyes, red anger vein mark near the temple, downturned frown
3 sad: inner brow ends raised, watery eyes, a small tear, downturned mouth
4 surprised: brows raised high, eyes wide open with small pupils, small round open "o" mouth
5 troubled: brows in a worried slant, uneasy eyes, one small sweat drop, wavy mouth
6 embarrassed: soft brows, eyes slightly lowered, deeper pink blush with hatching, small wavy mouth
7 sparkling eyes: large pupils with star-shaped sparkle highlights, delighted brows, open happy mouth
8 jito-me: upper eyelids lowered flat to cover half the eye, flat brows, flat straight mouth
9 frightened: brows raised and wavering, tiny pupils, blue vertical gloom lines on the forehead, a sweat drop, trembling wavy open mouth
```

## Codex の内蔵画像生成 (2 回目を採用)

Codex CLI (gpt-6.1-sol) に、内蔵の画像生成 (`image_gen`) で描かせた。API キーも OpenRouter も使わず、2 枚で 2 分ほど。プロンプトは画像と同名の `.txt`。

### 1 回目: 一般的な 9 種

`outputs/images/20261213-214508-sheet-expressions.png` (1254×1254)。

- 通常・笑顔 (^^)・驚き・困り (汗)・怒り・照れ・悲しい (涙)・真顔・ウインク。眉・目・頬だけを変え、口は固定
- 表情は一般的な目安 (最低 4 種 + 驚き・照れ・泣き・真顔) から選んだだけで、使い道から決めていない。笑顔 (^^) とウインクは 007 が描く目でもう出せる
- 1 回目は眼鏡の形が崩れた。崩れた点を名指しで直す指示を足した 2 回目で直った

### 2 回目: 使い道で選んだ 9 種

`outputs/images/20261213-215901-expr9-mouth-fixed.png` と `-mouth-free.png` (1254×1254)。表情と口の扱いは Nano Banana 3 と同じ。

- どの表情も読み取れる。口固定の版は、ジト目で眼鏡の上縁が潰れたので 1 回作り直した
- 線が元の絵より滑らかで、キャラが元の絵より小さく描かれる (1 マス 418px にキャラ幅 321-325px)。ユーザーの評価は「さっきよりは良いが、やや微妙」だったが、Nano Banana 3 の版と比べた後は「前の方が良い」
- 9 マスの位置は列ごとに横へ最大 11px、行ごとに縦へ最大 6px ずれた
- 背景は `#FEFEFE` で、純白ではない

## 関連

- [設定画を画像生成で作るノウハウ](../research/character-sheet-generation.md)
- [三面図は回転動画から切り出す](character-sheet-from-orbit.md)
- [表情を部品の値の組にする](expression-as-part-values.md) — 007 で表情をボタンで切り替えた。シートの絵は使わず、値と描き方を手で決めた
- [口を描いた部品にする](mouth-as-drawn-part.md)
- [目を描いた部品にする](eyes-as-drawn-part.md)
- [元絵づくりの画像生成モデルと手法](../research/image-generation-models.md)
