from datetime import datetime, timezone
from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import RedirectResponse

from app.core.config import settings
from app.core.security import (
    Principal,
    current_principal,
    hash_secret,
    make_state,
    new_token,
    verify_password,
    verify_state,
)
from app.repositories import get_repositories
from app.schemas.token import AccessToken
from app.schemas.user import LoginRequest, LoginResponse, Role, User, UserPublic

router = APIRouter()


async def _issue_session(owner: str) -> str:
    """签发会话令牌（复用访问令牌存储），返回明文。"""
    token_id, secret, full = new_token()
    session = AccessToken(
        id=token_id,
        name="session",
        owner=owner,
        scopes=["*"],
        created_at=datetime.now(timezone.utc),
        last_used_at=None,
        revoked=False,
        secret_hash=hash_secret(secret),
    )
    await get_repositories().tokens.add(session)
    return full


@router.post("/login", response_model=LoginResponse, summary="用户登录")
async def login(payload: LoginRequest) -> LoginResponse:
    """本地用户名/密码登录，校验通过后签发会话令牌（复用访问令牌机制）。"""
    repos = get_repositories()
    matches = await repos.users.list(username=payload.username)
    user = matches[0] if matches else None
    if user is None or user.disabled or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="用户名或密码错误")
    full = await _issue_session(user.username)
    return LoginResponse(token=full, user=UserPublic.model_validate(user, from_attributes=True))


@router.get("/me", response_model=UserPublic, summary="当前登录用户")
async def me(principal: Principal = Depends(current_principal)) -> UserPublic:
    repos = get_repositories()
    matches = await repos.users.list(username=principal.user)
    if not matches:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="用户不存在")
    return UserPublic.model_validate(matches[0], from_attributes=True)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT, summary="登出")
async def logout(principal: Principal = Depends(current_principal)) -> None:
    if principal.token_id is None:
        return
    repos = get_repositories()
    token = await repos.tokens.get(principal.token_id)
    if token is not None:
        token.revoked = True
        await repos.tokens.update(token)


# ---- SSO / OIDC（授权码流，PRD §2.2） ----


async def _sso():
    """读取系统设置中的 SSO 配置，未启用/缺配置时报错。"""
    sso = (await get_repositories().settings.get()).sso
    if not sso.enabled:
        raise HTTPException(status_code=400, detail="SSO 未启用")
    authorize = sso.authorize_endpoint or f"{sso.issuer_url.rstrip('/')}/protocol/openid-connect/auth"
    token = sso.token_endpoint or f"{sso.issuer_url.rstrip('/')}/protocol/openid-connect/token"
    userinfo = sso.userinfo_endpoint or f"{sso.issuer_url.rstrip('/')}/protocol/openid-connect/userinfo"
    if not sso.client_id or not authorize:
        raise HTTPException(status_code=400, detail="SSO 配置不完整")
    return sso, authorize, token, userinfo


@router.get("/oidc/authorize", summary="发起 SSO 登录（重定向到 IdP）")
async def oidc_authorize() -> RedirectResponse:
    sso, authorize, _t, _u = await _sso()
    params = {
        "client_id": sso.client_id,
        "redirect_uri": settings.oidc_redirect_uri,
        "response_type": "code",
        "scope": sso.scopes,
        "state": make_state(),
    }
    return RedirectResponse(url=f"{authorize}?{urlencode(params)}", status_code=307)


@router.get("/oidc/callback", summary="SSO 回调：换取令牌、映射用户、签发会话")
async def oidc_callback(code: str = Query(...), state: str = Query(...)) -> RedirectResponse:
    if not verify_state(state):
        raise HTTPException(status_code=400, detail="state 校验失败")
    sso, _a, token_endpoint, userinfo_endpoint = await _sso()

    async with httpx.AsyncClient(timeout=15) as client:
        tok_resp = await client.post(
            token_endpoint,
            data={
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": settings.oidc_redirect_uri,
                "client_id": sso.client_id,
                "client_secret": settings.oidc_client_secret,
            },
            headers={"Accept": "application/json"},
        )
        tok_resp.raise_for_status()
        access_token = tok_resp.json().get("access_token")
        info_resp = await client.get(
            userinfo_endpoint, headers={"Authorization": f"Bearer {access_token}"}
        )
        info_resp.raise_for_status()
        info = info_resp.json()

    username = info.get("preferred_username") or info.get("email") or info.get("sub")
    if not username:
        raise HTTPException(status_code=400, detail="无法从 IdP 获取用户名")
    display = info.get("name") or username

    repos = get_repositories()
    matches = await repos.users.list(username=username)
    if matches:
        user = matches[0]
    else:
        # JIT 首次登录自动建用户（默认角色由配置决定）
        user = User(
            id=f"user_{username}",
            username=username,
            display_name=display,
            role=Role(settings.oidc_default_role),
            disabled=False,
            password_hash="",  # SSO 用户无本地密码
        )
        await repos.users.add(user)

    full = await _issue_session(user.username)
    return RedirectResponse(url=f"{settings.frontend_url}/login?token={full}", status_code=307)
