"""Small OOXML helpers for absolute, page-relative template elements."""
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH


def estimate_height(text, width, size, line_height):
    if not text or width <= 0 or size <= 0:
        return 0
    lines, current = 1, 0.0
    for char in text:
        if char == "\n":
            lines, current = lines + 1, 0
            continue
        advance = size if ord(char) > 255 else size * (0.32 if char.isspace() else 0.55)
        if current and current + advance > width:
            lines, current = lines + 1, 0
        current += advance
    return lines * (line_height or size * 1.2)


def estimate_width(text, size):
    return sum(size if ord(char) > 255 else size * (0.32 if char.isspace() else 0.55)
               for char in text if char != "\n")


def _frame(paragraph, box, style):
    frame = OxmlElement("w:framePr")
    for key, value in {"w": box["width"], "h": box["height"], "x": box["x"], "y": box["y"],
                       "wrap": "none", "hAnchor": "page", "vAnchor": "page", "hRule": "exact"}.items():
        frame.set(qn("w:" + key), str(round(value * 20)) if key in {"w", "h", "x", "y"} else value)
    paragraph._p.get_or_add_pPr().append(frame)
    if style.get('auto_script_spacing') is False:
        for key in ('autoSpaceDE','autoSpaceDN'):
            item=OxmlElement('w:'+key);item.set(qn('w:val'),'0');paragraph._p.get_or_add_pPr().append(item)
    paragraph.paragraph_format.space_before = paragraph.paragraph_format.space_after = Pt(0)
    paragraph.paragraph_format.line_spacing = Pt(style["line_height_pt"]) if style.get("line_height_pt") else 1


def paragraph(document, box, text, style=None, border=None):
    style = style or {}
    paragraph = document.add_paragraph()
    _frame(paragraph, box, style)
    paragraph.alignment={'left':WD_ALIGN_PARAGRAPH.LEFT,'center':WD_ALIGN_PARAGRAPH.CENTER,'right':WD_ALIGN_PARAGRAPH.RIGHT}.get(style.get('alignment','left'),WD_ALIGN_PARAGRAPH.LEFT)
    run = paragraph.add_run(text)
    if style.get("font_size_pt"):
        run.font.size = Pt(style["font_size_pt"])
    if style.get("font_family"):
        run.font.name = style["font_family"]
        run._element.rPr.rFonts.set(qn("w:eastAsia"), style["font_family"])
    run.bold, run.italic = bool(style.get("bold")), bool(style.get("italic"))
    if style.get('character_spacing_pt'):
        spacing=OxmlElement('w:spacing');spacing.set(qn('w:val'),str(round(style['character_spacing_pt']*20)))
        run._element.get_or_add_rPr().append(spacing)
    if border:
        borders = OxmlElement("w:pBdr")
        for edge in (("top", "bottom", "left", "right") if border in {"rect", "dashed_rect"} else ("bottom",)):
            line = OxmlElement("w:" + edge)
            line.set(qn("w:val"), "dashed" if border in {"dashed", "dashed_rect"} else "single")
            line.set(qn("w:sz"), "4")
            borders.append(line)
        paragraph._p.get_or_add_pPr().append(borders)
    return paragraph


def table(document, box, rows):
    if not rows or any(not isinstance(row, list) for row in rows):
        raise ValueError("固定表格缺少有效行列")
    cols = max(map(len, rows))
    value = document.add_table(rows=len(rows), cols=cols)
    value.style = "Table Grid"
    pos = OxmlElement("w:tblpPr")
    for name, item in {"horzAnchor": "page", "vertAnchor": "page",
                       "tblpX": round(box["x"] * 20), "tblpY": round(box["y"] * 20)}.items():
        pos.set(qn("w:" + name), str(item))
    value._tbl.tblPr.append(pos)
    for row, values in zip(value.rows, rows):
        for cell, text in zip(row.cells, values):
            cell.text = str(text)
    return value
