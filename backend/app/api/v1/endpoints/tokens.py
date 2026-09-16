from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status

from app.core.security import Principal, current_principal, hash_secret, new_token
from app.repositories import get_repositories
from app.schemas.token import (
    AccessToken,
    AccessTokenCreate,
    AccessTokenCreated,
    AccessTokenPublic,
)

router = APIRouter()


def _public(token: AccessToken) -> AccessTokenPublic:
    return AccessTokenPublic.model_validate(token, from_attributes=True)


@router.get("", response_model=list[AccessTokenPublic], summary="访问令牌列表")
async def list_tokens(principal: Principal = Depends(current_principal)) -> list[AccessTokenPublic]:
    tokens = await get_repositories().tokens.list()
    return [_public(t) for t in tokens]


@router.post("", response_model=AccessTokenCreated, status_code=status.HTTP_201_CREATED, summary="签发访问令牌")
async def create_token(
    payload: AccessTokenCreate,
    principal: Principal = Depends(current_principal),
) -> AccessTokenCreated:
    """签发 PAT。明文令牌仅此次返回，之后只存哈希。"""
    token_id, secret, full = new_token()
    record = AccessToken(
        id=token_id,
        name=payload.name,
        owner=payload.owner or principal.user,
        scopes=payload.scopes,
        created_at=datetime.now(timezone.utc),
        last_used_at=None,
        revoked=False,
        secret_hash=hash_secret(secret),
    )
    await get_repositories().tokens.add(record)
    return AccessTokenCreated(**_public(record).model_dump(by_alias=False), token=full)


@router.delete("/{token_id}", status_code=status.HTTP_204_NO_CONTENT, summary="吊销访问令牌")
async def revoke_token(
    token_id: str,
    principal: Principal = Depends(current_principal),
) -> None:
    repos = get_repositories()
    record = await repos.tokens.get(token_id)
    if record is None:
        raise HTTPException(status_code=404, detail="token not found")
    record.revoked = True
    await repos.tokens.update(record)
