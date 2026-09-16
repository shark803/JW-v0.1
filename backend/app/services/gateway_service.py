"""大模型网关客户端：用平台设置中（加密存储）的密钥真实调用网关。

支持两种协议：
- openai   ：POST {base}/v1/chat/completions，Authorization: Bearer <key>
- anthropic：POST {base}/v1/messages，x-api-key: <key> + anthropic-version
base_url 已含 /v1 时自动去重。密钥解密只在服务内部进行。
"""

from __future__ import annotations

import httpx

from app.core.security import decrypt_secret
from app.repositories import Repositories

ANTHROPIC_VERSION = "2023-06-01"
_TIMEOUT = 60


class GatewayError(Exception):
    def __init__(self, message: str, status_code: int = 502) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


async def _config(repos: Repositories) -> tuple[str, str, str, str]:
    """返回 (base_url, protocol, chat_model, api_key)。未配置时抛错。"""
    g = (await repos.settings.get()).model_gateway
    key = decrypt_secret(g.api_key)
    if not g.base_url or not key:
        raise GatewayError("模型网关未配置 base_url 或 API Key", status_code=400)
    return g.base_url.rstrip("/"), (g.protocol or "openai"), g.chat_model, key


def _join(base: str, path: str) -> str:
    """拼接 URL，base 若已以 /v1 结尾则避免重复。"""
    base = base.rstrip("/")
    p = path
    if base.endswith("/v1") and path.startswith("/v1/"):
        p = path[3:]
    return f"{base}{p}"


async def chat(
    repos: Repositories,
    messages: list[dict],
    *,
    max_tokens: int = 1024,
    system: str | None = None,
) -> str:
    """调用网关 Chat 接口，返回纯文本回复。messages: [{role, content}]。"""
    base, protocol, model, key = await _config(repos)
    try:
        async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
            if protocol == "anthropic":
                body: dict = {"model": model, "max_tokens": max_tokens, "messages": messages}
                if system:
                    body["system"] = system
                resp = await client.post(
                    _join(base, "/v1/messages"),
                    headers={"x-api-key": key, "anthropic-version": ANTHROPIC_VERSION},
                    json=body,
                )
            else:  # openai 兼容
                msgs = ([{"role": "system", "content": system}] if system else []) + messages
                resp = await client.post(
                    _join(base, "/v1/chat/completions"),
                    headers={"Authorization": f"Bearer {key}"},
                    json={"model": model, "messages": msgs, "max_tokens": max_tokens},
                )
    except httpx.HTTPError as e:
        raise GatewayError(f"无法连接模型网关：{e}") from e

    if resp.status_code == 401:
        raise GatewayError("模型网关密钥无效或已过期", status_code=401)
    if resp.status_code >= 400:
        raise GatewayError(f"网关返回异常：HTTP {resp.status_code} {resp.text[:160]}")

    data = resp.json()
    try:
        if protocol == "anthropic":
            parts = data.get("content", [])
            return "".join(p.get("text", "") for p in parts if p.get("type") == "text").strip()
        return data["choices"][0]["message"]["content"].strip()
    except (KeyError, IndexError, TypeError) as e:
        raise GatewayError(f"网关响应解析失败：{str(data)[:160]}") from e


async def test_connection(repos: Repositories) -> dict:
    """连接测试：发一个最小对话，返回协议/模型/样例回复。"""
    base, protocol, model, _key = await _config(repos)
    reply = await chat(
        repos,
        [{"role": "user", "content": "只回复两个字：连通"}],
        max_tokens=16,
    )
    return {"ok": True, "baseUrl": base, "protocol": protocol, "model": model, "reply": reply[:80]}
