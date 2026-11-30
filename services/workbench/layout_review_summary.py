"""Explain why a reference layout is not lockable, element by element."""
from collections import Counter


def review_counts(layout):
    pages = (layout or {}).get("pages") or []
    roles = Counter()
    unsupported = Counter()
    for page in pages:
        for element in page.get("elements") or []:
            role = element.get("role") or "unknown"
            roles[role] += 1
            if role == "unknown":
                unsupported["未分类元素"] += 1
            elif role == "excluded":
                reviewed = element.get("reviewed") or {}
                if reviewed.get("disposition") != "exclude" or not reviewed.get("exclude_reason"):
                    unsupported["排除理由缺失"] += 1
            elif element.get("type") and role in {"question", "answer_space", "fixed", "column"}:
                supported = {"question": {"text", "region"}, "answer_space": {"line", "rect"},
                             "fixed": {"text", "line", "rect", "table"}, "column": {"region"}}
                if element["type"] not in supported[role]:
                    unsupported["不支持的元素类型"] += 1
    return {"page_count": len(pages), "roles": dict(roles), "blockers": dict(unsupported)}


def review_reason(layout):
    counts = review_counts(layout)
    if not counts["blockers"]:
        return None
    detail = "、".join(f"{name} {count}" for name, count in counts["blockers"].items())
    return (f"参考版式仍有 {detail}（共 {counts['page_count']} 页），需要在版式核对页逐项确认后才能锁定与生成。")
