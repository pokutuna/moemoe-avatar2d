# /// script
# requires-python = ">=3.11"
# dependencies = ["playwright", "pillow"]
# ///
"""ビューアを headless の Chromium で開き、決めた値で描いた絵を並べた一覧を作る (確認用)。

    uv run build/capture.py [--url http://localhost:8123/experiments/007-face-driven-avatar/] [--set NAME]

先に静的サーバ (リポジトリのルートで python -m http.server 8123) を立てておく。
出力: out/sheet-viewer-<NAME>.jpg (AVATAR_OUT を指定したらその下)
"""

import argparse
import base64
import io
import os
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

FONT = "/System/Library/Fonts/ヒラギノ角ゴシック W3.ttc"
EXP = Path(__file__).resolve().parent.parent
OUT = EXP / os.environ.get("AVATAR_OUT", "out")
Z = dict(yaw=0, pitch=0, roll=0, blinkL=0, blinkR=0, jaw=0, pucker=0, gazeX=0, gazeY=0)

SETS = {
    # 最低限: 左右の向き + まばたき + 口
    "basic": [
        ("yaw -55", dict(yaw=-55)),
        ("yaw -30 口", dict(yaw=-30, jaw=0.4)),
        ("yaw -12 閉じ目", dict(yaw=-12, blinkL=1, blinkR=1)),
        ("正面", dict()),
        ("正面 半目", dict(blinkL=0.5, blinkR=0.5)),
        ("正面 う", dict(jaw=0.2, pucker=1)),
        ("yaw 12 ウインク", dict(yaw=12, blinkR=1)),
        ("yaw 33 口", dict(yaw=33, jaw=0.5)),
        ("yaw 55", dict(yaw=55)),
    ],
    # 細部の確認 (_map: メッシュの穴とおさげの重みを色で出す、_warp: メッシュを使うか)
    "detail": [
        ("yaw 33 口", dict(yaw=33, jaw=0.5)),
        ("yaw 33 穴を表示", dict(yaw=33, jaw=0.5, _map=True)),
        ("yaw 33 メッシュなし", dict(yaw=33, jaw=0.5, _warp=False)),
        ("yaw -42", dict(yaw=-42)),
        ("yaw -42 穴を表示", dict(yaw=-42, _map=True)),
        ("yaw 47", dict(yaw=47, _map=True)),
    ],
    # 上下・傾き・視線
    "tilt": [
        ("pitch +20", dict(pitch=20)),
        ("pitch -20", dict(pitch=-20)),
        ("roll +15", dict(roll=15)),
        ("roll -15", dict(roll=-15)),
        ("yaw 30 roll 12", dict(yaw=30, roll=12)),
        ("yaw -30 pitch 15", dict(yaw=-30, pitch=15)),
        ("視線 左上", dict(gazeX=-1, gazeY=-1)),
        ("視線 右下", dict(gazeX=1, gazeY=1)),
        ("眼鏡なし", dict(_glasses=False, jaw=0.3)),
    ],
    # 上下のキーがある束で、yaw × pitch の 9 方向とその間
    "pitch": [
        ("yaw -30 pitch +20", dict(yaw=-30, pitch=20)),
        ("yaw 0 pitch +20", dict(pitch=20)),
        ("yaw 30 pitch +20", dict(yaw=30, pitch=20)),
        ("yaw -30", dict(yaw=-30)),
        ("正面", dict()),
        ("yaw 30", dict(yaw=30)),
        ("yaw -30 pitch -20", dict(yaw=-30, pitch=-20)),
        ("yaw 0 pitch -20", dict(pitch=-20)),
        ("yaw 30 pitch -20", dict(yaw=30, pitch=-20)),
        ("yaw 15 pitch +10", dict(yaw=15, pitch=10)),
        ("yaw -15 pitch -10 口", dict(yaw=-15, pitch=-10, jaw=0.4)),
        ("pitch +20 閉じ目", dict(pitch=20, blinkL=1, blinkR=1)),
        ("pitch -20 眼鏡なし", dict(pitch=-20, _glasses=False)),
        ("yaw 45 pitch +15 (範囲外)", dict(yaw=45, pitch=15)),
        ("yaw -45 pitch -15 (範囲外)", dict(yaw=-45, pitch=-15)),
    ],
    # yaw 15 で pitch を 0 → 20 に動かしたときのつながり (色の切り替わりが急すぎないか)
    "sweep": [
        (f"yaw 15 pitch {v:+g}", dict(yaw=15, pitch=v))
        for v in (0, 2.5, 5, 7.5, 10, 12.5, 15, 17.5, 20)
    ],
    # キーとキーのちょうど間 (008 の 15° × 10° の格子なら全部が格子の中央)。二重の線が出やすい所
    "between": [
        (f"yaw {y:+g} pitch {p:+g}", dict(yaw=y, pitch=p))
        for p in (15, 5, -5, -15)
        for y in (-22.5, 7.5, 22.5)
    ],
    # between と同じ向きで、メッシュの穴 (捨てた三角形) を色で出す
    # 上下左右に細かく歩いて、どこで崩れるかを見る (束どうしの比較用)
    "walk": [
        (f"yaw {y:+g} pitch {p:+g}", dict(yaw=y, pitch=p))
        for p in (15, 7.5, 0, -7.5, -15)
        for y in (-37.5, -22.5, -7.5, 7.5, 22.5, 37.5)
    ],
    "between-map": [
        (f"yaw {y:+g} pitch {p:+g} 穴", dict(yaw=y, pitch=p, _map=True))
        for p in (15, 5, -5, -15)
        for y in (-22.5, 7.5, 22.5)
    ],
    # 色の混ぜ方の鋭さ (_sharp) を変えて、キーの間の二重の線を比べる
    "sharp": [
        ("yaw 15 pitch +10 鋭さ 1", dict(yaw=15, pitch=10, _sharp=1)),
        ("yaw 15 pitch +10 鋭さ 3", dict(yaw=15, pitch=10, _sharp=3)),
        ("yaw 15 pitch +10 鋭さ 6", dict(yaw=15, pitch=10, _sharp=6)),
        ("yaw -15 pitch +10 鋭さ 1", dict(yaw=-15, pitch=10, _sharp=1)),
        ("yaw -15 pitch +10 鋭さ 3", dict(yaw=-15, pitch=10, _sharp=3)),
        ("yaw -15 pitch +10 鋭さ 6", dict(yaw=-15, pitch=10, _sharp=6)),
        ("yaw 22 pitch -5 鋭さ 1", dict(yaw=22, pitch=-5, _sharp=1)),
        ("yaw 22 pitch -5 鋭さ 3", dict(yaw=22, pitch=-5, _sharp=3)),
        ("yaw 22 pitch -5 鋭さ 6", dict(yaw=22, pitch=-5, _sharp=6)),
    ],
    # 表情 (行: 向き、列: ふつう・笑顔・怒り・ジト目・悲しみ)
    "expr": [
        (f"{lab} {ex}", dict(**pose, _expr=ex))
        for lab, pose in (
            ("正面", {}),
            ("yaw -30", dict(yaw=-30)),
            ("yaw 30", dict(yaw=30)),
            ("yaw 50", dict(yaw=50)),
            ("pitch +20", dict(pitch=20)),
            ("pitch -20", dict(pitch=-20)),
            ("yaw 20 roll 12 口", dict(yaw=20, roll=12, jaw=0.4)),
        )
        for ex in ("neutral", "smile", "angry", "jito", "sad")
    ],
}
COLS = {"expr": 5, "walk": 6}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--url", default="http://localhost:8123/experiments/007-face-driven-avatar/"
    )
    ap.add_argument("--set", default="basic", choices=list(SETS) + ["all"])
    ap.add_argument("--cell", type=int, default=384)
    ap.add_argument("--engine", default="chromium", choices=["chromium", "webkit"],
                    help="webkit で iPhone の Safari に近い描画を見る (要 playwright install webkit)")
    ap.add_argument("--ctl", action="append", default=[], metavar="ID=VALUE",
                    help="ビューアの入力 (スライダーなど) をこの値に固定する。何度でも (例: --ctl occSharp=12)")
    ap.add_argument("--tag", default="", help="出力のファイル名に付ける印 (設定を変えて比べる用)")
    ap.add_argument("--crop", help="x,y,w,h: 描いた絵 (768 四方) のこの範囲だけを並べる (細部の確認)")
    a = ap.parse_args()
    try:
        font = ImageFont.truetype(FONT, 18)
    except OSError:
        font = ImageFont.load_default()
    names = list(SETS) if a.set == "all" else [a.set]
    with sync_playwright() as pw:
        if a.engine == "webkit":
            b = pw.webkit.launch()
        else:
            b = pw.chromium.launch(
                args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader"]
            )
        pg = b.new_page(viewport={"width": 1200, "height": 900})
        pg.on("console", lambda m: m.type == "error" and print("console:", m.text))
        rel = OUT.relative_to(EXP).as_posix()
        pg.goto(f"{a.url}?bundle={rel}/bundle/manifest.json")
        pg.wait_for_function("window.app && window.app.bundle && window.app.params")
        ctl = dict(c.split("=", 1) for c in a.ctl)
        pg.evaluate(
            "ctl => { for (const [k, v] of Object.entries(ctl)) document.getElementById(k).value = v; }", ctl
        )
        for name in names:
            cells = []
            for label, vals in SETS[name]:
                vals = {**Z, **vals}
                opts = dict(
                    glasses=vals.pop("_glasses", True),
                    showMap=vals.pop("_map", False),
                    warp=vals.pop("_warp", True),
                )
                sharp = vals.pop("_sharp", 4)
                expr = vals.pop("_expr", "neutral")
                # 最初の絵は向きが 0 から寄っていく途中で撮れることがある (描くのが遅い設定で起きた) ので長めに待つ
                wait = 1500 if not cells else 400
                url = pg.evaluate(
                    """async ([vals, opts, sharp, expr, wait]) => {
                      const s = document.getElementById('source');
                      if (s.value !== 'slider') { s.value = 'slider'; s.dispatchEvent(new Event('change')); }
                      for (const [k, v] of Object.entries(opts)) document.getElementById(k).checked = v;
                      document.getElementById('blendSharp').value = sharp;
                      for (const [k, v] of Object.entries(vals)) document.getElementById(k).value = v;
                      app.tail.reset();
                      app.expr.set(expr);
                      app.expr.value = { ...app.expr.target };
                      await new Promise(r => setTimeout(r, wait));
                      return document.getElementById('view').toDataURL('image/png');
                    }""",
                    [vals, opts, sharp, expr, wait],
                )
                im = Image.open(
                    io.BytesIO(base64.b64decode(url.split(",")[1]))
                ).convert("RGB")
                if a.crop:
                    x, y, w, h = map(int, a.crop.split(","))
                    im = im.crop((x, y, x + w, y + h))
                im = im.resize((a.cell, round(a.cell * im.height / im.width)), Image.LANCZOS)
                ImageDraw.Draw(im).text((6, 6), label, fill=(200, 0, 0), font=font)
                cells.append(im)
            cols = COLS.get(name, 3)
            rows = (len(cells) + cols - 1) // cols
            ch = cells[0].height
            sheet = Image.new("RGB", (cols * a.cell, rows * ch), "white")
            for i, c in enumerate(cells):
                sheet.paste(c, ((i % cols) * a.cell, (i // cols) * ch))
            suffix = ("" if a.engine == "chromium" else f"-{a.engine}") + (f"-{a.tag}" if a.tag else "")
            path = OUT / f"sheet-viewer-{name}{suffix}.jpg"
            sheet.save(path, quality=90)
            print(path)
        b.close()


if __name__ == "__main__":
    main()
