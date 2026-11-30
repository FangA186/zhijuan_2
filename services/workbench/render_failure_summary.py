"""Teacher-facing summary for a rejected render report; never implies a retry works."""
CAPACITY_CODES = {"QUESTION_REGION_CAPACITY", "TABLE_ROW_CAPACITY",
                  "SOURCE_REGION_ANCHOR_MISSING", "CONTENT_BINDING_INVALID"}


def layout_failure_summary(fit_report):
    issues = [issue for issue in (fit_report or {}).get("issues") or [] if isinstance(issue, dict)]
    owners = list(dict.fromkeys(str(issue.get("owner")) for issue in issues
                                if issue.get("owner")))[:6]
    capacity = (any(issue.get("code") in CAPACITY_CODES for issue in issues)
                or (fit_report or {}).get("status") == "UNSUPPORTED")
    summary = ("题目内容超出版式容量，未登记学生卷文件；需要缩短或重新生成超出部分（重渲染同样不会通过）。"
               if capacity else "参考版式或题目空间检查未通过；未登记学生卷文件。")
    if owners:
        summary += "涉及：" + "、".join(owners)
    return summary


def render_success_summary(fit_report, needs_review, has_listening=False, student_only=False):
    """Completed render summary; authorizes no claim when pagination was relaxed."""
    reflowed = (fit_report or {}).get("pagination_matches_source") is False
    summary = ("学生试卷已按授权沿用原模板重新分页（与原卷版式不一致），需复核。"
               if reflowed else "学生试卷文件已生成。")
    if has_listening:
        summary += "另有教师听力稿。"
    if student_only:
        summary += "本次仅生成学生题面，答案与盲解核验未执行。"
    if needs_review:
        summary += f"其中 {needs_review} 道题仍需教师复核；未将其标记为通过。"
    elif not reflowed:
        summary += "请继续查看受信检查结果。"
    return summary
