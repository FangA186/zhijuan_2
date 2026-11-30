"""Spatial PDF reading order using the rendered Word's native column geometry."""
import re
from docx.oxml.ns import qn
from services.reference_layout.pdf_bbox import extract_pdf_bbox


def column_edges(root):
    """Reject ambiguous mixed section geometry instead of inventing text order."""
    layouts = []
    for section in root.iter(qn('w:sectPr')):
        size, margin, cols = (section.find(qn('w:' + tag)) for tag in ('pgSz', 'pgMar', 'cols'))
        width = int(size.get(qn('w:w'))) / 20
        left, right = (int(margin.get(qn('w:' + side), '0')) / 20 for side in ('left', 'right'))
        count = int(cols.get(qn('w:num'), '1')) if cols is not None else 1
        gap = int(cols.get(qn('w:space'), '720')) / 20 if cols is not None else 36
        explicit = list(cols) if cols is not None else []
        edges, x = [], left
        for index in range(count - 1):
            if explicit:
                if len(explicit) != count:
                    raise ValueError('Word分栏几何不完整，不能确定PDF阅读顺序')
                x += int(explicit[index].get(qn('w:w'))) / 20
                spacing = int(explicit[index].get(qn('w:space'), '0')) / 20
            else:
                x += (width - left - right - gap * (count - 1)) / count
                spacing = gap
            edges.append(x + spacing / 2)
            x += spacing
        layouts.append((width, tuple(edges)))
    if not layouts or len(set(layouts)) != 1:
        raise ValueError('混合页面分栏尚不支持可信PDF阅读顺序检查')
    return layouts[0]


def body_text(data, count, normalize, root=None, *, filter_numbered_footer=False):
    pages, error = extract_pdf_bbox(data)
    if error or pages is None or len(pages) != count:
        raise ValueError('PDF坐标提取未完整覆盖页面，不能按通过处理')
    layout = column_edges(root) if root is not None else None
    chunks = []
    footer = bottom_margin(root) if filter_numbered_footer else None
    for position, page in enumerate(pages, 1):
        if layout and abs(page['width'] - layout[0]) > 1:
            raise ValueError('PDF宽度与Word页面几何不一致')
        edges = layout[1] if layout else ()
        for col in range(len(edges) + 1):
            lines = [line for line in page['lines']
                     if sum(line['bbox'][0] > edge for edge in edges) == col]
            lines.sort(key=lambda line: (line['bbox'][1], line['bbox'][0]))
            for line in lines:
                text = normalize(line['text'])
                if footer is not None and text == str(position) and line['bbox'][3] >= page['height'] - footer:
                    continue
                if re.fullmatch(r'(?:得分|评卷人|装|订|线|班级|姓名|学号|考号)+', text):
                    continue
                chunks.append(text)
    return re.sub(r'第\d+页(?:/|／)?共\d+页', '', ''.join(chunks))


def bottom_margin(root):
    return min(int(section.find(qn('w:pgMar')).get(qn('w:bottom'), '0')) / 20
               for section in root.iter(qn('w:sectPr')))


def stream_body_text(pdf, normalize, root):
    """PDF producers can paint a whole table cell before starting the adjacent cell."""
    bottom = bottom_margin(root)
    chunks = []
    for position, page in enumerate(pdf.pages, 1):
        def append(text, matrix, text_matrix, _font, size):
            y = text_matrix[4] * matrix[1] + text_matrix[5] * matrix[3] + matrix[5]
            if normalize(text) == str(position) and y - size / 2 <= bottom:
                return  # A bare page field otherwise splits paragraphs continuing on the next page.
            chunks.append(text)
        page.extract_text(visitor_text=append)
    return re.sub(r'第\d+页(?:/|／)?共\d+页', '', normalize(''.join(chunks)))
