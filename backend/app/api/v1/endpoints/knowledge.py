from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.core.ids import new_id
from app.core.permissions import require_roles
from app.repositories import get_repositories
from app.schemas.knowledge import (
    BindingStatus,
    Collection,
    Connector,
    KnowledgeBindingCreate,
    KnowledgeBindingDetail,
    KnowledgeBindingSummary,
    SearchHit,
    TestSearchResponse,
)
from app.schemas.user import Role

router = APIRouter()
_pm = [Depends(require_roles(Role.project_admin))]

# 连接器与集合为外部知识库系统的元数据（非本平台拥有的可变数据），保持静态引用。
_CONNECTORS: list[Connector] = [
    Connector(id="conn_wiki", name="架构 Wiki", type="wiki", available=True),
    Connector(id="conn_api", name="接口文档库", type="api_doc", available=True),
    Connector(id="conn_rule", name="研发规范库", type="rule", available=True),
    Connector(id="conn_runbook", name="故障手册库", type="runbook", available=False),
]
_COLLECTIONS: list[Collection] = [
    Collection(id="col_payment_api", name="payment-api", connector_id="conn_api", doc_count=124),
    Collection(id="col_backend_rule", name="backend-rule", connector_id="conn_rule", doc_count=58),
    Collection(id="col_arch", name="arch-wiki", connector_id="conn_wiki", doc_count=240),
    Collection(id="col_runbook", name="runbook", connector_id="conn_runbook", doc_count=87),
]


@router.get("/connectors", response_model=list[Connector], summary="知识库连接器列表")
def list_connectors() -> list[Connector]:
    return _CONNECTORS


@router.get("/collections", response_model=list[Collection], summary="文档集合列表")
def list_collections(connector_id: str | None = Query(default=None, alias="connectorId")) -> list[Collection]:
    if connector_id:
        return [c for c in _COLLECTIONS if c.connector_id == connector_id]
    return _COLLECTIONS


@router.get("/bindings", response_model=list[KnowledgeBindingSummary], summary="项目知识库绑定列表")
async def list_bindings(
    project_id: str | None = Query(default=None, alias="projectId"),
) -> list[KnowledgeBindingSummary]:
    bindings = await get_repositories().knowledge.list(project_id=project_id)
    return [KnowledgeBindingSummary.model_validate(b, from_attributes=True) for b in bindings]


@router.get("/bindings/{binding_id}", response_model=KnowledgeBindingDetail, summary="绑定详情")
async def get_binding(binding_id: str) -> KnowledgeBindingDetail:
    binding = await get_repositories().knowledge.get(binding_id)
    if binding is None:
        raise HTTPException(status_code=404, detail="binding not found")
    return binding


@router.post(
    "/bindings",
    response_model=KnowledgeBindingDetail,
    status_code=status.HTTP_201_CREATED,
    summary="新增知识库绑定",
    dependencies=_pm,
)
async def create_binding(payload: KnowledgeBindingCreate) -> KnowledgeBindingDetail:
    connector = next((c for c in _CONNECTORS if c.id == payload.connector_id), None)
    collection = next((c for c in _COLLECTIONS if c.id == payload.collection_id), None)
    if connector is None or collection is None:
        raise HTTPException(status_code=400, detail="connector or collection not found")
    if not connector.available:
        raise HTTPException(status_code=409, detail="connector unavailable")

    repos = get_repositories()
    existing = await repos.knowledge.list(project_id=payload.project_id)
    if any(b.collection_id == payload.collection_id for b in existing):
        raise HTTPException(status_code=409, detail="collection already bound to project")

    binding_id = new_id("kb_bind")
    binding = KnowledgeBindingDetail(
        id=binding_id,
        project_id=payload.project_id,
        connector_id=connector.id,
        connector_name=connector.name,
        collection_id=collection.id,
        collection_name=collection.name,
        permission_mode=payload.permission_mode,
        status=BindingStatus.normal,
        last_verified_at=datetime.now(timezone.utc),
        retrieval=payload.retrieval,
        citation=payload.citation,
    )
    return await repos.knowledge.add(binding)


@router.delete("/bindings/{binding_id}", status_code=status.HTTP_204_NO_CONTENT, summary="解除绑定", dependencies=_pm)
async def delete_binding(binding_id: str) -> None:
    repos = get_repositories()
    if await repos.knowledge.get(binding_id) is None:
        raise HTTPException(status_code=404, detail="binding not found")
    await repos.knowledge.delete(binding_id)


@router.get("/test-search", response_model=TestSearchResponse, summary="测试检索（保存前校验）")
def test_search(
    query: str = Query(..., min_length=1),
    collection_id: str | None = Query(default=None, alias="collectionId"),
) -> TestSearchResponse:
    """测试检索 + 权限预览（PRD §15.6）。无权限文档过滤后不进入上下文。"""
    hits = [
        SearchHit(
            title="支付接口文档",
            section="幂等设计",
            url="https://docs.local/payment-api#idempotent",
            updated_at="2026-05-18",
            score=0.92,
            permission="allowed",
        ),
        SearchHit(
            title="后端编码规范",
            section="异常处理",
            url="https://docs.local/backend-rule#exception",
            updated_at="2026-04-02",
            score=0.81,
            permission="allowed",
        ),
        SearchHit(
            title="生产环境密钥规范",
            section="密钥管理",
            url="https://docs.local/security#secret",
            updated_at="2026-03-10",
            score=0.74,
            permission="filtered",
        ),
    ]
    filtered = sum(1 for h in hits if h.permission == "filtered")
    return TestSearchResponse(hits=hits, filtered_count=filtered)
