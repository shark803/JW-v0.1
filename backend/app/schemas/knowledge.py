from datetime import datetime
from enum import Enum

from app.schemas.base import CamelModel


class BindingStatus(str, Enum):
    """绑定状态（PRD §15.8）。"""

    normal = "normal"
    unbound = "unbound"
    connection_error = "connection_error"
    permission_error = "permission_error"


class PermissionMode(str, Enum):
    """权限模式（PRD §15.3）。"""

    inherit_kb = "inherit_kb"
    inherit_project = "inherit_project"
    dual = "dual"


class CodeDocWeight(str, Enum):
    code = "code"
    balanced = "balanced"
    doc = "doc"


class Connector(CamelModel):
    """已注册的知识库连接器。"""

    id: str
    name: str
    type: str  # wiki | api_doc | rule | runbook | security
    available: bool


class Collection(CamelModel):
    """连接器下的文档集合。"""

    id: str
    name: str
    connector_id: str
    doc_count: int


class RetrievalStrategy(CamelModel):
    top_k: int = 8
    rerank: bool = True
    code_doc_weight: CodeDocWeight = CodeDocWeight.balanced
    expired_doc_handling: str = "downgrade"  # downgrade | exclude


class CitationStrategy(CamelModel):
    show_title: bool = True
    show_section: bool = True
    show_updated_at: bool = True


class KnowledgeBindingSummary(CamelModel):
    """项目已绑定的知识库集合（PRD §15.6 / §12.6）。"""

    id: str
    project_id: str
    connector_name: str
    collection_name: str
    permission_mode: PermissionMode
    status: BindingStatus
    last_verified_at: datetime | None = None


class KnowledgeBindingDetail(KnowledgeBindingSummary):
    connector_id: str
    collection_id: str
    retrieval: RetrievalStrategy
    citation: CitationStrategy


class KnowledgeBindingCreate(CamelModel):
    project_id: str
    connector_id: str
    collection_id: str
    permission_mode: PermissionMode = PermissionMode.dual
    retrieval: RetrievalStrategy = RetrievalStrategy()
    citation: CitationStrategy = CitationStrategy()


class SearchHit(CamelModel):
    title: str
    section: str
    url: str
    updated_at: str
    score: float
    permission: str  # allowed | filtered


class TestSearchResponse(CamelModel):
    hits: list[SearchHit]
    filtered_count: int
