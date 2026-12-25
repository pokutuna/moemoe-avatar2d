# /// script
# requires-python = ">=3.12"
# ///
"""人に渡す zip (dist/moemoe-avatar.zip) を作る。起動スクリプト、説明書、web/ を入れる。

    uv run --script app/package.py
"""

import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
NAME = "moemoe-avatar"
FILES = ["start.command", "start.bat", "serve.ps1", "README.txt"]


def main() -> None:
    if not (ROOT / "web/bundle/manifest.json").exists():
        sys.exit("web/bundle/ が無い。先に import_bundle.py で束を取り込む")
    out = ROOT / "dist" / f"{NAME}.zip"
    out.parent.mkdir(exist_ok=True)
    web = sorted(p for p in (ROOT / "web").rglob("*") if p.is_file() and not p.name.startswith("."))
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        # z.write は実行権限も zip に残す (start.command 用)
        for p in [ROOT / f for f in FILES] + web:
            z.write(p, f"{NAME}/{p.relative_to(ROOT).as_posix()}")
    print(f"{out} ({out.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
