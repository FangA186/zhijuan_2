"""Formatting and block rendering helpers for student paper generation."""
from __future__ import annotations

import io
from docx.shared import Inches


def render_block(document, block):
    """Render a content block (text, math, asset, table) into a Word document."""
    kind = block.get("type")
    if kind == "text":
        document.add_paragraph(block.get("text", ""))
    elif kind == "math":
        document.add_paragraph("$" + block.get("latex", "") + "$")
    elif kind == "asset":
        raw = block.get("content_bytes")
        if not isinstance(raw, (bytes, bytearray)) or len(raw) == 0:
            from services.workbench.drawing import draw_scene
            scene = block.get("scene", "campus")
            raw, _, _ = draw_scene(scene)
        image_stream = io.BytesIO(raw)
        p = document.add_paragraph()
        run = p.add_run()
        run.add_picture(image_stream, width=Inches(3.2))
        alt = block.get("alt_text") or block.get("caption")
        if alt:
            caption_p = document.add_paragraph(f"（图：{alt}）")
            caption_p.paragraph_format.space_after = Inches(0.05)
    elif kind == "table":
        headers = block.get("headers", [])
        rows = block.get("rows", [])
        cols = max(len(headers), max((len(r) for r in rows), default=0))
        if cols > 0:
            table = document.add_table(rows=1 + len(rows), cols=cols)
            table.style = "Table Grid"
            for ci, h in enumerate(headers):
                table.rows[0].cells[ci].text = str(h)
            for ri, row in enumerate(rows):
                for ci, val in enumerate(row):
                    table.rows[1 + ri].cells[ci].text = str(val)
    elif kind == "matching_table":
        render_matching_table(document, block)
    else:
        raise ValueError(f"题面包含暂不支持的内容块类型：{kind}")


def render_matching_table(document, block):
    """Render a 2-column matching table without exposing correct answers."""
    left = block.get("left_items", [])
    right = block.get("right_items", [])
    count = max(len(left), len(right))
    if count == 0:
        return
    document.add_paragraph("请将左侧项目与右侧对应项进行连线配对：")
    table = document.add_table(rows=count, cols=3)
    table.style = "Table Grid"
    for idx in range(count):
        l_text = f"{idx + 1}. {left[idx]}" if idx < len(left) else ""
        r_text = f"{chr(65 + idx)}. {right[idx]}" if idx < len(right) else ""
        table.rows[idx].cells[0].text = l_text
        table.rows[idx].cells[1].text = " ─── "
        table.rows[idx].cells[2].text = r_text
