---
# このテンプレートをコピーして使う: cp wiki/template.md wiki/<references|research|findings|notes|ideas>/<slug>.md
# 書式ルール: .claude/rules/wiki.md / ファイル名は小文字ケバブ / notes のみ日付を入れる
type: # Reference (references/) | Research (research/) | Finding (findings/) | Note (notes/) | Idea (ideas/)
title: # ページタイトル
description: # 1 行要約。ページを開かず内容を判断するために使う
tags: [] # 小文字ケバブ。例: [rendering, animation]
timestamp: # ISO 8601。例: 2026-10-12T15:00:00+09:00
# resource:  # このページが説明する対象。リポジトリ内ならルートからのパス、外部ライブラリなら公式リポジトリ URL
# sources:   # 実際に読んだ出典 (URL やファイルパス)。references/ と research/ では必須、findings/ では推奨
# status:    # Idea のみ: open | doing | done | dropped
---

# タイトル

<!-- 本文。外部情報に基づく主張には出典 URL を添える -->

## 関連

<!-- 関連ページへの相対リンク。未執筆のページへのリンクも可 -->
