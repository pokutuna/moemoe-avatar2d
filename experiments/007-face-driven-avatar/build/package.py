# /// script
# requires-python = ">=3.12"
# ///
"""人に渡す zip を作る。ビューアと束 1 つ、起動スクリプト、説明書を入れる。元のファイルは変えない。

    uv run --script experiments/007-face-driven-avatar/build/package.py [--bundle <manifest.json>] [--name <名前>]

出力は out/dist/<名前>.zip。展開して start.command (macOS) か start.bat (Windows) を開くと、
手元だけのサーバ (localhost) が立ち、ブラウザでビューアが開く。
"""

import argparse
import json
import re
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_BUNDLE = ROOT.parent / "009-dense-flow/out/orbit-keys-yaw-shared6/bundle/manifest.json"
PORT = 8124

# macOS: 標準の ruby で配る (ruby が無くなった版では python3)
START_COMMAND = f"""#!/bin/sh
cd "$(dirname "$0")/app" || exit 1
url="http://localhost:{PORT}/"
(sleep 1; open "$url") &
echo "$url をブラウザで開く。終わるときはこの窓を閉じる"
if /usr/bin/ruby -e 'require "webrick"' 2>/dev/null; then
  exec /usr/bin/ruby -run -e httpd . -p {PORT} -b 127.0.0.1
fi
exec python3 -m http.server {PORT} --bind 127.0.0.1
"""

START_BAT = """@echo off
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0serve.ps1"
pause
"""

# Windows: 何も入れなくてよいように PowerShell で配る。localhost だけで受ける
SERVE_PS1 = f"""$ErrorActionPreference = "Stop"
$root = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot "app"))
$types = @{{ ".html" = "text/html; charset=utf-8"; ".js" = "text/javascript; charset=utf-8"; ".json" = "application/json"; ".png" = "image/png"; ".jpg" = "image/jpeg" }}
$listener = New-Object Net.HttpListener
$listener.Prefixes.Add("http://localhost:{PORT}/")
$listener.Start()
Write-Host "http://localhost:{PORT}/ (close this window to stop)"
Start-Process "http://localhost:{PORT}/"
while ($listener.IsListening) {{
  $c = $listener.GetContext()
  try {{
    $rel = [Uri]::UnescapeDataString($c.Request.Url.AbsolutePath).TrimStart("/")
    if ($rel -eq "") {{ $rel = "index.html" }}
    $path = [IO.Path]::GetFullPath((Join-Path $root $rel))
    if ($path.StartsWith($root + [IO.Path]::DirectorySeparatorChar) -and (Test-Path -LiteralPath $path -PathType Leaf)) {{
      $type = $types[[IO.Path]::GetExtension($path).ToLower()]
      if ($type) {{ $c.Response.ContentType = $type }}
      $bytes = [IO.File]::ReadAllBytes($path)
      $c.Response.ContentLength64 = $bytes.Length
      $c.Response.OutputStream.Write($bytes, 0, $bytes.Length)
    }} else {{ $c.Response.StatusCode = 404 }}
    $c.Response.Close()
  }} catch {{ }}
}}
"""

README = f"""2D アバター ビューア
====================

起動
----
1. zip を展開する
2. macOS は start.command、Windows は start.bat を開く
   - macOS で「開発元を確認できない」と出たら、システム設定 > プライバシーとセキュリティ で「このまま開く」
3. ブラウザで http://localhost:{PORT}/ が開く。黒い窓は開いたままにする (閉じると止まる)

動かす
------
右の欄の「入力」で選ぶ。
- まね: 何もしなくても動く
- スライダー: 手で動かす
- カメラ: カメラを許可し、正面を向いて「いまを正面にする」。初回はネット接続が要る (顔認識の部品を取りに行く)
- VTS: VTube Studio で「Allow Plugin API access」を入れ、出てくる確認を許可する

表情は数字キー 1〜6。H キーで操作欄を隠す / 出す。

配信と録画
----------
- OBS: ソース「ブラウザ」を足し、URL に次を入れる。幅と高さは同じ値 (例 768 x 768)
      http://localhost:{PORT}/?ui=0&bg=transparent&input=vts
  input は emulator (まね) / vts / camera / slider。OBS の中ではカメラが使えないことがある
- カメラで動かして録画する: ブラウザで開き、背景を「緑」にして H で操作欄を隠し、
  窓を取り込んでクロマキーで抜く。窓は前に出しておく (隠れると動きが遅くなる)

うまくいかないとき
------------------
- ポート {PORT} を他のソフトが使っていると起動できない
- index.html を直接開いても動かない
"""


def referenced(manifest: dict) -> list[str]:
    out = []
    for k in manifest["keys"]:
        out.append(k["base"])
        out += [e["src"] for e in k["eyes"] if e]
        if k.get("glasses"):
            out.append(k["glasses"]["src"])
        if k.get("ponytail"):
            out.append(k["ponytail"]["mask"])
    out += [s["mesh"]["src"] for s in manifest["simplices"] if s.get("mesh")]
    return out


def viewer_html() -> str:
    html = (ROOT / "index.html").read_text()
    # 束は 1 つだけ。選ぶ欄は隠す
    html, n = re.subn(
        r'<section>\s*<h2>束 \(土台の作り方\)</h2>.*?</section>',
        '<section hidden><select id="bundle"><option value="bundle/manifest.json"></option></select>'
        '<p id="bundleDesc"></p></section>',
        html,
        flags=re.S,
    )
    assert n == 1, "束の欄が見つからない"
    for old, new in [
        ("007 顔で動かすアバター", "2D アバター"),
        ("experiments/ で python3 -m http.server 8124 を実行し、http://localhost:8124/007-face-driven-avatar/ を開く",
         "start.command (macOS) か start.bat (Windows) で開く"),
    ]:
        assert old in html, old
        html = html.replace(old, new)
    return html


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--bundle", type=Path, default=DEFAULT_BUNDLE)
    ap.add_argument("--name", default="moemoe-avatar")
    args = ap.parse_args()

    manifest = json.loads(args.bundle.read_text())
    bundle_dir = args.bundle.parent
    out = ROOT / "out/dist" / f"{args.name}.zip"
    out.parent.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        def text(path: str, body: str, mode: int = 0o644) -> None:
            info = zipfile.ZipInfo(f"{args.name}/{path}", date_time=(2026, 1, 1, 0, 0, 0))
            info.external_attr = (0o100000 | mode) << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, body)

        text("start.command", START_COMMAND, 0o755)
        text("start.bat", START_BAT.replace("\n", "\r\n"))
        # Windows の PowerShell 5 とメモ帳が読めるように BOM と CRLF
        text("serve.ps1", "\ufeff" + SERVE_PS1.replace("\n", "\r\n"))
        text("README.txt", "\ufeff" + README.replace("\n", "\r\n"))
        text("app/index.html", viewer_html())
        for js in sorted((ROOT / "js").glob("*.js")):
            z.write(js, f"{args.name}/app/js/{js.name}")
        z.write(args.bundle, f"{args.name}/app/bundle/manifest.json")
        for rel in sorted(set(referenced(manifest))):
            z.write(bundle_dir / rel, f"{args.name}/app/bundle/{rel}")

    print(f"{out} ({out.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
