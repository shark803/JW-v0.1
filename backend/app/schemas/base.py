from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel


class CamelModel(BaseModel):
    """对前端暴露 camelCase 别名的基类（边界转换，见 CLAUDE.md §3）。

    Python 内部字段保持 snake_case；序列化/反序列化时自动用 camelCase 别名，
    同时 populate_by_name 允许按字段名填充。
    """

    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        protected_namespaces=(),
    )
