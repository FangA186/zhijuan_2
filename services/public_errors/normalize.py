"""Safe deterministic error normalization. AI explanation is attached separately."""
from uuid import uuid4
from .models import FieldError, PublicError

def normalize_error(*, code: str = "INTERNAL_ERROR", status: int = 500,
                    message: str = "操作未能完成，请稍后重试。", trace_id: str = "",
                    fields: list | None = None, actions: list | None = None) -> PublicError:
    category = ("validation" if status == 422 else "permission" if status in (401, 403)
                else "not_found" if status == 404 else "conflict" if status in (409, 412, 428)
                else "rate_limit" if status == 429 else "upstream" if status >= 502 else "internal")
    return PublicError(id=str(uuid4()), code=code, category=category, title="操作未能完成",
        message=message, retryable=status >= 500 or status == 429, trace_id=trace_id,
        field_errors=[item if isinstance(item, FieldError) else FieldError(
            field=str(item.get("field", ""))[:120], code=str(item.get("code", "invalid"))[:80],
            message=str(item.get("message", "请检查此项的填写格式。"))[:300])
            for item in (fields or []) if isinstance(item, (dict, FieldError))], actions=actions or [])
