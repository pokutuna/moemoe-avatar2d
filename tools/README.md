# tools

標準ライブラリだけの Python スクリプト。`uv run tools/<script>.py --help` で使い方を表示する。
出力は `outputs/` (gitignore 済み) に置く。

| スクリプト | 内容 |
| --- | --- |
| `gen_image.py` | OpenRouter の Image API で画像を作る (既定は Nano Banana 2.1)。参照画像は `-i` で複数渡せる |
| `gen_video.py` | OpenRouter の Video API で動画を作る / 編集する (既定は FLUX Video Edit)。入力動画は https の URL で渡す (data URL は断られる)。`--first-frame` / `--last-frame` で先頭・末尾のフレームを画像で固定する (`frame_images`。参照 `-i` と両方送ると固定が優先され、参照は効かない)。`--no-audio` で音声を付けない |
| `frames.py` | 動画からフレームを抜く (`--frames 0,3,6` / `--every N`)。`--sheet COLS` で一覧画像も作る |
| `genlib.py` | 共通部分 (API 呼び出し、生成記録) |

- API キーは環境変数 `OPENROUTER_API_KEY` に入れる。リポジトリには置かない
- 生成のたびに、出力の横に同名の `.json` (モデル・プロンプト・パラメータ・入力の sha256・費用) を書き、`outputs/log.jsonl` にも 1 行追記する
- `--dry-run` で送る内容だけ確かめられる (画像は data URL の代わりにパスで表示)

ブラウザで見る実験は `experiments/` にある (各ディレクトリの README を参照)。
