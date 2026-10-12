# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

# moemoe-avatar2d

1 枚のキャラ画像から作る 2D アバターのプロジェクト。リグを手で組まず、動画生成モデルで角度ごとの絵を作り、
2D モーフィングでつなぐ。既存のソフト (第一候補は Inochi2D) でそのまま使える形で配布することを目指す。

## 現在の段階

- まだコードは無い。計画の前提を段階的に調査し、`wiki/` にまとめている
- `INITIAL_PLAN.md` は着手前に書いた計画の原本で、未検証の前提を含む。確定した方針として扱わない。
  調査で確かめたこと、変わった方針は `wiki/` に書く

## wiki — 知識ベース

調べたこと、試した結果、ハマったこと、設計判断は `wiki/` に貯める。会話で終わらせず、
セッションを跨いで再利用したい知識ができたら wiki に書く。

入口は `wiki/index.md`。書式・置き場所のルールは `.claude/rules/wiki.md` (paths: `wiki/**`) にあり、
`wiki/` 配下を扱うと自動で読み込まれる。

## ドキュメント

- `wiki/research/2d-avatar-ivy432hz.md` — 発想の元になった事例。`INITIAL_PLAN.md` の「元ネタの判明事項」と食い違う点があり、こちらが一次資料に基づく
