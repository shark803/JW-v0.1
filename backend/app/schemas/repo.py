from app.schemas.base import CamelModel


class RepoNode(CamelModel):
    """仓库树节点（懒加载，一层目录）。"""

    type: str  # tree | blob
    name: str
    path: str


class RepoFile(CamelModel):
    """文件内容（文本；二进制/超大返回 editable=False 且 content 为空）。"""

    path: str
    ref: str
    size: int
    content: str = ""
    editable: bool = True
    blob_id: str = ""


class RepoCommitRequest(CamelModel):
    """在线编辑提交请求（仅允许 ai/ 前缀分支）。"""

    path: str
    content: str
    message: str = ""
    branch: str | None = None       # 缺省 ai/edit-{user}
    base_branch: str = "main"       # 目标分支不存在时的起点


class RepoCommitResult(CamelModel):
    id: str
    web_url: str = ""
    branch: str


class RepoCommit(CamelModel):
    """仓库提交记录（含 VSCode/任意客户端推上来的）。"""

    id: str
    title: str
    author: str
    authored_at: str = ""
    web_url: str = ""
    branch: str = ""
