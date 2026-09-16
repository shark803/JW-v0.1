"""端点层的 HTTP 辅助：把上游集成错误映射为对前端安全的状态码。

关键约束：前端 axios 拦截器把 **任意 401** 视为会话失效并强制登出（见 frontend/src/api/client.ts）。
因此调用 GitLab / 模型网关等上游时，上游返回的 401/403（多为「令牌/密钥无效」这类配置问题）
绝不能原样透传，否则用户点「连接测试」就被踢回登录页。统一映射为 502（Bad Gateway，
表示上游集成失败，与本平台会话无关）。
"""

from __future__ import annotations

from fastapi import HTTPException

# 上游鉴权失败：不能透传给 SPA（会被当作会话失效登出）
_SESSION_CODES = {401, 403}


def upstream_error(status_code: int, message: str) -> HTTPException:
    """把上游服务错误转成 HTTPException；上游 401/403 收敛为 502。"""
    code = 502 if status_code in _SESSION_CODES else status_code
    return HTTPException(status_code=code, detail=message)
