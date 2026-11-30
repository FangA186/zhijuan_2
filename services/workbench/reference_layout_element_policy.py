"""Gate source-derived layout elements on current teacher review."""
from .reference_layout_errors import fail
from .reference_layout_preview import render_source_restore_element


def render_reviewed_element(document, element, box, page, report, lock_record, preview, mode):
    role, review = element.get("role"), element.get("reviewed") or {}
    matches = (review.get("source_sha256") == lock_record.get("source_sha256")
               and review.get("layout_version") == lock_record.get("version"))
    if role == "excluded":
        if (not matches or review.get("disposition") != "exclude" or not review.get("exclude_reason")):
            fail(report, "ELEMENT_EXCLUSION_UNREVIEWED", f"排除项未复核：{element.get('id')}")
        return True, ""
    if not preview and element.get("source_ids") and (
            not matches or review.get("disposition") != "include"):
        fail(report, "ELEMENT_REVIEW_REQUIRED", f"元素未按当前锁定版复核：{element.get('id')}")
    if preview and mode == "source_restore":
        return True, render_source_restore_element(document, element, box, page, report)
    return False, ""
