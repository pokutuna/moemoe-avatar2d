---
okf_version: "0.2"
---

# moemoe-avatar2d wiki

moemoe-avatar2d の知識ベース。
運用ルールは `.claude/rules/wiki.md` を参照。ここは全ページの一覧ではなく、重要ページへの入口とする。

## 重要

<!-- 全作業の前提になるページだけを載せる。例: - [references/foo.md](references/foo.md) — 1 行説明 -->
- [references/video-generation-route.md](references/video-generation-route.md) — 動画生成は OpenRouter 経由。それで使えない手段と費用の目安
- [research/avatar-deformation-techniques.md](research/avatar-deformation-techniques.md) — 基礎知識。クロスフェード・ワープ・モーフィング・流れ場・メッシュ変形などの用語と、アバターの方式の比較
- [research/inochi2d.md](research/inochi2d.md) — 配布形式 Inochi2D の全体像・制限 (macOS で Creator が起動しない等)。INP 形式・Session・ブラウザ経路の各ページへの入口

## 分類

| 場所 | 内容 |
| --- | --- |
| `references/` | 従う手順・制約・前提知識 |
| `research/` | 読んだ資料に基づく調査。テーマ単位で育てる |
| `findings/` | 経験から得た理解・因果・教訓。テーマ単位で育てる |
| `notes/` | wiki に残す作業・調査・障害の経緯。日付付きで記録する |
| `ideas/` | これから試す案 |

## 探索

- ページ一覧は `rg --files wiki/` で見る
- OKF の frontmatter から対象ページの `title` と `description` を取得するには `wiki/scripts/list-pages.sh` を使う。`DIR` は対象ディレクトリ、`WORDS` は絞り込み語 (正規表現)。通常は対象を絞って実行する

指定したディレクトリの `title` と `description` を一覧する:

```sh
wiki/scripts/list-pages.sh DIR=wiki/research                   # research/ のみ
wiki/scripts/list-pages.sh DIR=wiki/research WORDS='foo|bar'   # 語で絞る
```
