"""Verify actual PDF page geometry and text placement after LibreOffice output."""
from io import BytesIO
from collections import Counter

from pypdf import PdfReader

from .reference_layout_docx import estimate_width

PAGE_SIZE_TOLERANCE_PT = 1.0


def verify_pdf_layout(pdf, layouts, expected_text=None, *, fidelity_policy=None):
    from services.reference_layout.fidelity_policy import resolve, MAJOR, page_count_allowed
    major = resolve(fidelity_policy) == MAJOR
    rendered = PdfReader(BytesIO(pdf), strict=True).pages
    overflow, actual_pages = [], []
    if not page_count_allowed(len(layouts), len(rendered), fidelity_policy):
        return len(rendered), [{"question_id": None, "delta_pt": None,
            "reason": f"实际渲染{len(rendered)}页，锁定版式为{len(layouts)}页"}]
    for index, page in enumerate(rendered):
        layout = layouts[min(index, len(layouts)-1)]
        expected = layout["page_size_pt"]
        actual_width, actual_height = float(page.mediabox.width), float(page.mediabox.height)
        if abs(actual_width - expected["width"]) > PAGE_SIZE_TOLERANCE_PT or abs(actual_height - expected["height"]) > PAGE_SIZE_TOLERANCE_PT:
            overflow.append({"page": index + 1, "question_id": None,
                "required_pt": {"width": actual_width, "height": actual_height},
                "available_pt": expected, "delta_pt": None, "reason": "实际纸张尺寸与锁定版式不一致"})
        boxes = [(item["bbox"], (item.get("style") or {}).get("font_size_pt"),
                  item.get("question_ref") or item.get("content_ref"))
                 for item in layout.get("elements", [])
                 if item.get("role") in {"fixed", "question", "unknown"}
                 and (item.get("role") == "unknown" or item.get("type") in {"text", "table", "region"})]
        def capture(text, cm, tm, font, size):
            if not text.strip(): return
            x = tm[4] * cm[0] + tm[5] * cm[2] + cm[4]
            y = actual_height - (tm[5] * cm[3] + tm[4] * cm[1] + cm[5]) - float(size)
            width = estimate_width(text, float(size))
            match = next((True for box, font_size, _ in boxes
                if box["x"] - (6 if major else 2) <= x <= box["x"] + box["width"]
                and box["y"] - (6 if major else 3) <= y <= box["y"] + box["height"] + (6 if major else 0)
                and x + width <= box["x"] + box["width"] + (6 if major else 4)
                and (font_size is None or abs(float(size) - font_size) <= (max(1, font_size*.1) if major else .6))), None)
            if match is None:
                overflow.append({"page": index + 1, "question_id": None, "delta_pt": None,
                    "reason": "PDF文本的实际位置、字号或宽度超出版式元素框"})
        page.extract_text(visitor_text=capture)
        actual = "".join((page.extract_text() or "").split())
        actual_pages.append(actual)
        expected = "" if major or isinstance(expected_text, str) else "".join(
            "".join((expected_text or [[] for _ in layouts])[index]).split())
        if expected and Counter(expected) - Counter(actual):
            overflow.append({"page": index + 1, "question_id": None, "delta_pt": None,
                "reason": "实际PDF缺少模板固定文字或新题内容"})
    if major and not isinstance(expected_text, str): expected_text = ''.join(''.join(p) for p in (expected_text or []))
    if isinstance(expected_text, str) and Counter("".join(expected_text.split())) - Counter("".join(actual_pages)):
        overflow.append({"page": None, "question_id": None, "delta_pt": None,
            "reason": "实际PDF缺少原Word固定文字或替换后的题目内容"})
    return len(rendered), overflow


def finalize_render(docx, pdf, pages, expected_text, report, preview, lock_record):
    from services.reference_layout.fidelity_policy import description, resolve, MAJOR
    policy = resolve(lock_record.get('fidelity_policy'))
    if lock_record.get('status') == 'LOCKED' and policy != resolve(lock_record.get('locked_fidelity_policy')):
        raise ValueError('LAYOUT_FIDELITY_POLICY_CHANGED')
    report['fidelity'] = description(policy)
    report["page_count"], errors = verify_pdf_layout(pdf, pages, expected_text, fidelity_policy=policy)
    if policy == MAJOR and not preview:
        from .reference_layout_integrity import image_and_page_errors
        errors.extend(image_and_page_errors(docx, pdf))
    if errors and preview:
        report["issues"].append({"code": "PREVIEW_RENDER_DRIFT", "count": len(errors),
            "message": "LibreOffice预览与候选框有差异；该预览不能作为打印稿"})
    elif errors:
        report["status"] = "OVERFLOW"
        report["overflow"].extend(errors)
        from .reference_layout_errors import LayoutRenderError
        raise LayoutRenderError(report)
    report["status"] = "PREVIEW" if preview else "FIT"
    report["accepted"] = report["status"] == "FIT"
    return docx, pdf, report
