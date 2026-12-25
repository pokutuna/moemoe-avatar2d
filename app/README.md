# 2D アバター アプリ

人に渡して使うためのアプリ。`experiments/` を参照せず、このディレクトリだけで動く。
ビューアは `experiments/007-face-driven-avatar/` から切り出したもので、以後は別々に直す。

| 場所 | 中身 |
| --- | --- |
| `web/` | ビューア (ビルドなし) |
| `web/bundle/` | 絵とメッシュ (約 93 MB、git に入れていない) |
| `start.command`, `start.bat`, `serve.ps1` | `web/` を localhost:8124 で配ってブラウザを開く |
| `README.txt` | 受け取った人向けの説明 |
| `import_bundle.py` | 作った束を `web/bundle/` に取り込む |
| `package.py` | 配る zip を `dist/` に作る |

## 使う

clone した直後は `web/bundle/` が無い。束を 1 つ取り込む (束の作り方は実験側にある)。

```bash
uv run --script app/import_bundle.py <束の manifest.json>
```

起動は `app/start.command` (macOS) か `app/start.bat` (Windows)。

```bash
uv run --script app/package.py
```

## 制限

- カメラの入力は MediaPipe を CDN から読むので、ネット接続が要る
- Windows の起動と OBS での表示は未確認
- 渡す前に、キャラの権利と、絵を作った動画生成モデルの利用条件を確かめる
