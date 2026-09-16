"""aic CLI 配置：读写 ~/.config/jw/config.toml（apiUrl / token / project）。"""

from __future__ import annotations

import os
import pathlib
import tomllib

CONFIG_DIR = pathlib.Path(os.path.expanduser("~/.config/jw"))
CONFIG_FILE = CONFIG_DIR / "config.toml"

DEFAULT_API = "http://localhost:8000/api/v1"


def load() -> dict:
    if not CONFIG_FILE.exists():
        return {}
    with CONFIG_FILE.open("rb") as f:
        return tomllib.load(f)


def save(data: dict) -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    lines = []
    for key, value in data.items():
        if value is None:
            continue
        lines.append(f'{key} = "{value}"')
    CONFIG_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")


def api_url() -> str:
    return os.environ.get("JW_API_URL") or load().get("apiUrl") or DEFAULT_API


def token() -> str:
    return os.environ.get("JW_TOKEN") or load().get("token") or ""


def current_project() -> str | None:
    return load().get("project")
