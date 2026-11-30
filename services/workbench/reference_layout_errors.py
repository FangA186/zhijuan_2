"""Structured renderer failures safe to pass to workflow reporting."""


class LayoutRenderError(ValueError):
    def __init__(self, report):
        self.fit_report = report
        super().__init__("参考版式不可渲染或题目超出已锁定区域")


def fail(report, code, message):
    report["issues"].append({"code": code, "message": message})
    raise LayoutRenderError(report)


def preview_issue(report, code, page, message, element_id=None):
    issue = next((item for item in report["issues"] if item.get("code") == code
                  and item.get("page") == page), None)
    if issue is None:
        issue = {"code": code, "page": page, "count": 0, "elements": []}
        report["issues"].append(issue)
    issue["count"] += 1
    if element_id and len(issue["elements"]) < 3: issue["elements"].append(element_id)
    issue["message"] = message


def raise_if_overflow(report, preview):
    if not report.get("overflow"):
        return
    if preview:
        report["issues"].append({"code": "PREVIEW_CONTENT_OVERFLOW", "count": len(report["overflow"]),
            "message": "候选内容有区域溢出；该预览仅用于教师校正，不能作为打印稿"})
        report["overflow"] = []
        return
    report["status"] = "OVERFLOW"
    raise LayoutRenderError(report)
