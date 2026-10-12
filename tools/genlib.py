"""OpenRouter 呼び出しと生成記録の共通部分。標準ライブラリだけで動く。"""

from __future__ import annotations

import base64
import hashlib
import json
import mimetypes
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

API_BASE = "https://openrouter.ai/api/v1"
REPO_ROOT = Path(__file__).resolve().parent.parent
OUTPUTS = REPO_ROOT / "outputs"
LOG_PATH = OUTPUTS / "log.jsonl"


def api_key() -> str:
    key = os.environ.get("OPENROUTER_API_KEY")
    if not key:
        sys.exit("OPENROUTER_API_KEY が設定されていません")
    return key


def request(
    method: str, path: str, body: dict | None = None, timeout: float = 600
) -> dict:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(
        f"{API_BASE}{path}",
        data=data,
        method=method,
        headers={
            "Authorization": f"Bearer {api_key()}",
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as res:
            return json.load(res)
    except urllib.error.HTTPError as e:
        sys.exit(f"HTTP {e.code} {method} {path}\n{e.read().decode(errors='replace')}")


def download(path: str, dest: Path, timeout: float = 600) -> None:
    req = urllib.request.Request(
        f"{API_BASE}{path}", headers={"Authorization": f"Bearer {api_key()}"}
    )
    with urllib.request.urlopen(req, timeout=timeout) as res:
        dest.write_bytes(res.read())


def data_url(path: Path) -> str:
    mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    return f"data:{mime};base64,{base64.b64encode(path.read_bytes()).decode()}"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def describe_input(path: Path) -> dict:
    return {"path": rel(path), "sha256": sha256(path)}


def rel(path: Path) -> str:
    path = path.resolve()
    try:
        return str(path.relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def stamp() -> str:
    return datetime.now().strftime("%Y%m%d-%H%M%S")


def out_dir(kind: str, override: str | None) -> Path:
    d = Path(override) if override else OUTPUTS / kind
    d.mkdir(parents=True, exist_ok=True)
    return d


def write_record(record_path: Path, record: dict) -> None:
    """出力の横に JSON を置き、outputs/log.jsonl にも 1 行追記する (費用の集計用)。"""
    record_path.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n")
    OUTPUTS.mkdir(parents=True, exist_ok=True)
    with LOG_PATH.open("a") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


def read_prompt(prompt: str | None, prompt_file: str | None) -> str:
    if prompt_file:
        return Path(prompt_file).read_text().strip()
    if prompt:
        return prompt
    sys.exit("--prompt か --prompt-file を指定してください")
