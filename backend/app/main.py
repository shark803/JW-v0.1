from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.core.config import settings


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        description="企业内网 AI Coding / FDE 平台后端 API",
    )

    # 前后端分离：开发期允许前端开发服务器跨域
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(api_router, prefix=settings.api_v1_prefix)

    @app.on_event("startup")
    async def _seed_memory_backend() -> None:
        # 内存后端每次启动注入样例数据；PostgreSQL 由 `python -m app.db.seed` 一次性灌入并持久化。
        if settings.storage_backend.lower() == "memory":
            from app.db.seed import seed_repositories
            from app.repositories import get_repositories

            await seed_repositories(get_repositories())

    @app.get("/health", tags=["meta"])
    def health() -> dict[str, str]:
        return {"status": "ok", "env": settings.app_env, "storage": settings.storage_backend}

    return app


app = create_app()
