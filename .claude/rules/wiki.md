---
paths:
  - "wiki/**"
---

# wiki/ 運用ルール

`wiki/` は OKF (Open Knowledge Format) v0.2 のミニマルプロファイルで運用する知識バンドル。
このプロジェクトの調査・学び・アイデアを蓄積する。

## 最初にやること

wiki/ を参照・更新するときは、まず `wiki/index.md` を読む。重要ページとディレクトリ構成が分かる。
ページの探索は対象ディレクトリを絞って `ls`/`fd` で行い、内容の見当は各ページ frontmatter の `description` で付ける。
`wiki/` 全体の frontmatter 一覧は必要な場合だけ取得する。

## 構成と置き場所の判断

| 場所 | type | 内容 |
| --- | --- | --- |
| `wiki/references/` | `Reference` | 従う手順・制約・前提知識 |
| `wiki/research/` | `Research` | 実際に読んだ外部資料・公式コードから得た調査結果 |
| `wiki/findings/` | `Finding` | 経験から得た理解・因果・教訓 |
| `wiki/notes/` | `Note` | wiki に残す特定の作業・調査・障害の時点記録 |
| `wiki/ideas/` | `Idea` | これから試す案 |

迷ったら、次で分類する:

1. 従うルール・規約か → `references/`
2. 実際に読んだ外部資料・公式コードの調査結果か → `research/`
3. 経験から得た理解・因果・教訓を、今後参照できる形で残すか → `findings/`
4. 特定の作業・調査・障害を、wiki に時点記録として残すか → `notes/`
5. これからやりたいことか → `ideas/`

`notes/` は経緯・観測、`findings/` はそこから得た理解・教訓を記録する。同じ出来事から両方作ってよい。
`findings/` の元は `notes/` に限らず、作業の成果物、`research/`、外部資料など何でもよい。

## ページの育て方

`research/` と `findings/` はテーマ単位で**追記**して育てる。

- 新規ページを作るのは、既存ページのどのテーマにも収まらないときだけ
- 追記時は既存の見出し構成に沿い、`timestamp` を更新する
- `notes/` は必要な場合だけ作る。作業中は追記し、完了後は原則固定する
- `research/` は実際に読んだ資料に基づいて書き、会話や一般論で内容を補わない

## アイデアから記録までの流れ

1. アイデアを `wiki/ideas/<slug>.md` に書く
2. 試した結果、wiki に残す価値があれば、経緯は `notes/yyyymmdd-<slug>.md`、発見は `findings/` に記録する。
   必要に応じて `research/` や `references/` にも整理する。wiki の記録は必須ではない
3. 元の idea ページの `status` を更新する

## 新規ページの作成手順

1. `cp wiki/template.md wiki/<dir>/<slug>.md` — slug は小文字ケバブ (例: `sprite-pipeline.md`)
   - `notes/` は `yyyymmdd-<slug>.md` 形式 (例: `20261012-initial-setup.md`)、その他は日付なし
   - note の日付は、記録を始めた日または最初に重要な結果を得た日とする
2. frontmatter を埋める (下記規約)
3. 全作業の前提になるような特に重要なページなら、`wiki/index.md` の「重要」セクションに載せる (通常は不要)

## frontmatter 規約

| フィールド | 扱い | 内容 |
| --- | --- | --- |
| `type` | 必須 | `Reference` / `Research` / `Finding` / `Note` / `Idea` (ディレクトリ対応表のとおり) |
| `title` | 必須 | ページタイトル |
| `description` | 必須 | 1 行要約。ページを開かず内容を判断するために使う |
| `tags` | 推奨 | 小文字ケバブの配列 |
| `timestamp` | 推奨 | ISO 8601。作成時に設定し、実質的な内容更新時に更新する |
| `resource` | 任意 | このページが説明する対象。リポジトリ内ならルートからのパス、外部ライブラリなら公式リポジトリ URL |
| `sources` | `references/` `research/` では必須。`findings/` では推奨 | 実際に読んだ出典の URL・ファイルパス。`research/` の外部 URL は未読のものや検索結果を載せない |
| `status` | 任意 | `Idea` のみ: `open` / `doing` / `done` / `dropped` |

新しいタグを作る前に既存の使用例を確認し (`rg '^tags:' wiki/`)、表記ゆれを作らない。

## 本文の規約

- 外部情報に基づく主張には出典 (URL) を添える
- `research/` では、資料に書かれている事実と自分の推測・解釈を分け、後者は明記する
- `findings/` には、可能な範囲で根拠となる成果物・note へのリンクを添える
- 未確認の仮説は断定せず、未確認であることを明記する
- 新しい結果が過去の記述と異なるときは、条件や変更理由を残し、古い記述を黙って消さない
- wiki/ 内の他ページへは**相対リンク** (例: `../references/foo.md`)
- リポジトリ内のファイルへの言及はリポジトリルートからのパス (例: `src/foo.ts`)
- リンク先ページが未執筆でもリンクしてよい (書くべき知識のマーカーになる)
- 見出しと箇条書き中心で簡潔に。英数字・記号は半角

## やらないこと

- `log.md` は作らない。wiki に残す作業ログは `notes/yyyymmdd-<slug>.md` に置く
- `wiki/` 直下に新規ページを増やさない (`index.md`, `template.md` のみ)
- 重要度をファイルの場所で表現しない。重要なページは `index.md` の「重要」セクションに載せる。ファイルの移動はリンク切れの元
