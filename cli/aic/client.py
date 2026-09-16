"""aic HTTP 客户端：所有请求带 Bearer + X-JW-Source: cli（受平台治理与审计）。"""

from __future__ import annotations

from typing import Any

import httpx

from aic import config


def _headers(source: str = "cli") -> dict[str, str]:
    h = {"X-JW-Source": source}
    tok = config.token()
    if tok:
        h["Authorization"] = f"Bearer {tok}"
    return h


def request(method: str, path: str, *, source: str = "cli", **kwargs: Any) -> Any:
    url = f"{config.api_url().rstrip('/')}{path}"
    resp = httpx.request(method, url, headers=_headers(source), timeout=30, **kwargs)
    resp.raise_for_status()
    if resp.status_code == 204 or not resp.content:
        return None
    return resp.json()
