# /// script
# requires-python = ">=3.12"
# ///
"""作った束 (絵とメッシュ) を web/bundle/ に取り込む。manifest.json が指すファイルだけをコピーする。

    uv run --script app/import_bundle.py <束の manifest.json>
"""

import json
import shutil
import sys
from pathlib import Path

DEST = Path(__file__).resolve().parent / "web/bundle"


def referenced(manifest: dict) -> set[str]:
    out = set()
    for k in manifest["keys"]:
        out.add(k["base"])
        out |= {e["src"] for e in k["eyes"] if e}
        if k.get("glasses"):
            out.add(k["glasses"]["src"])
        if k.get("ponytail"):
            out.add(k["ponytail"]["mask"])
    out |= {s["mesh"]["src"] for s in manifest["simplices"] if s.get("mesh")}
    return out


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    src = Path(sys.argv[1]).resolve()
    if src.parent == DEST:
        sys.exit("取り込み元と取り込み先が同じ")
    files = referenced(json.loads(src.read_text()))
    # 途中で失敗しても今の束が壊れないよう、別の場所にそろえてから入れ替える
    tmp = DEST.with_name("bundle.tmp")
    shutil.rmtree(tmp, ignore_errors=True)
    for rel in sorted(files | {src.name}):
        (tmp / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(src.parent / rel, tmp / rel)
    if src.name != "manifest.json":
        (tmp / src.name).rename(tmp / "manifest.json")
    shutil.rmtree(DEST, ignore_errors=True)
    tmp.rename(DEST)
    print(f"{DEST}: {len(files)} files")


if __name__ == "__main__":
    main()
