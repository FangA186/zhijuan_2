"""Use persisted MinerU supplementary sources after checking their file lineage."""

from services.template_documents.mineru.runner import VERSION


def is_mineru_group(bundle, group):
    return group.get("file_parser", bundle.get("file_parser")) == VERSION


def extracted_text(group, original):
    if (
        group.get("source_purpose") != "supplementary"
        or group.get("asset_id") != original["asset_id"]
        or group.get("source_sha256") != original["sha256"]
    ):
        raise ValueError("MinerU 补充资料来源身份已变化")
    owners = {original["asset_id"]}
    owners.update(a["asset_id"] for a in group["assets"] if a.get("source_asset_id") == original["asset_id"])
    parts = []
    for segment in group.get("segments", []):
        if (
            not segment.get("context_only")
            or not segment.get("supplementary")
            or segment.get("asset_id") not in owners
        ):
            raise ValueError("MinerU 补充资料段落来源不匹配")
        if segment.get("kind") == "text" and segment.get("mineru_type") and segment["text"].strip():
            parts.append(segment["text"])
    if not parts:
        raise ValueError("补充资料缺少已识别文字，请核对并提供文字要求")
    return "\n".join(parts)


def figure_previews(group):
    figures = [
        s for s in group.get("segments", []) if s.get("kind") == "image" and not s.get("visual_fallback")
    ]
    if not figures:
        return []
    numbers = {s.get("page") for s in figures}
    pages = [p for p in group.get("preview_pages", []) if None in numbers or p.get("page") in numbers]
    ids = {p["preview_asset_id"] for p in pages}
    previews = [a for a in group["assets"] if a.get("role") == "page_preview" and a["asset_id"] in ids]
    if not pages or len(previews) != len(ids):
        raise ValueError("补充资料含图页缺少预览，请核对图文")
    return previews
