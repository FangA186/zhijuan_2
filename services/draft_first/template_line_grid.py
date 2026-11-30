"""Make implicit template line pitch stable across Word and PDF renderers."""
from math import ceil
from docx.enum.text import WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt


def explicit_grid_spacing(document, paragraph):
    # Only generated text with no chosen line spacing uses the template grid.
    # Images, math and explicit teacher formatting must retain their own height.
    if paragraph.paragraph_format.line_spacing is not None:
        return
    if paragraph._p.xpath('.//w:drawing|.//w:pict|.//m:oMath|.//m:oMathPara'):
        return
    grid = document.sections[-1]._sectPr.find(qn('w:docGrid'))
    if grid is None or grid.get(qn('w:type')) not in {'lines', 'linesAndChars'}:
        return
    value = grid.get(qn('w:linePitch'), '')
    if not value.isdigit() or not 120 <= int(value) <= 1440:
        return
    pitch = int(value) / 20
    sizes = [r.font.size.pt for r in paragraph.runs if r.font.size]
    # Large text needs multiple grid lines; never squeeze it into one small line.
    height = pitch * max(1, ceil(max(sizes, default=12) * 1.2 / pitch))
    paragraph.paragraph_format.line_spacing = Pt(height)
    _disable_snap(paragraph)


def uses_native_line_grid(document):
    grids = [section._sectPr.find(qn('w:docGrid')) for section in document.sections]
    return all(grid is not None and grid.get(qn('w:type')) in {'lines', 'linesAndChars'}
               for grid in grids)


def set_proportional_grid_spacing(paragraph, multiplier):
    """Express a selected text line height once instead of stacking it with grid snapping."""
    if paragraph._p.xpath('.//w:drawing|.//w:pict|.//w:object|.//m:oMath|.//m:oMathPara'):
        return
    sizes = [run.font.size.pt for run in paragraph.runs if run.font.size is not None]
    if not sizes:
        return
    paragraph.paragraph_format.line_spacing = Pt(max(sizes) * multiplier)
    paragraph.paragraph_format.line_spacing_rule = WD_LINE_SPACING.AT_LEAST
    _disable_snap(paragraph)


def _disable_snap(paragraph):
    props = paragraph._p.get_or_add_pPr()
    snap = props.find(qn('w:snapToGrid'))
    if snap is None:
        snap = OxmlElement('w:snapToGrid')
        props.append(snap)
    snap.set(qn('w:val'), '0')
