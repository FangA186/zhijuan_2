"""Measured PDF geometry, independent of the reviewer's visual interpretation."""
import re
from services.reference_layout.pdf_bbox import extract_pdf_bbox


def page_metrics(pdf):
    pages, error = extract_pdf_bbox(pdf)
    if error or pages is None:
        return {'status': 'UNAVAILABLE', 'pages': []}
    result = []
    for index, page in enumerate(pages, 1):
        footers = [line for line in page['lines'] if re.fullmatch(
            r'第\d+页共\d+页', re.sub(r'\s+', '', line['text']))]
        body = [line for line in page['lines'] if line not in footers]
        bottom = max((line['bbox'][3] for line in body), default=None)
        footer_top = min((line['bbox'][1] for line in footers), default=None)
        result.append({'page': index, 'width_pt': page['width'], 'height_pt': page['height'],
            'body_bottom_pt': bottom, 'footer_boxes_pt': [line['bbox'] for line in footers],
            'footer_clearance_pt': round(footer_top-bottom, 3)
                if footer_top is not None and bottom is not None else None})
    return {'status': 'MEASURED', 'coordinate_system': 'points, origin=top-left', 'pages': result}


def review_context(content, compiled, output):
    from .canonical_student_word import is_canonical
    original_word = is_canonical(compiled)
    typography = {role: {key: values.get(key) for key in ('family', 'size_pt', 'bold')}
                  for role, values in (compiled.get('typography') or {}).items()}
    node_overrides = ({node['node_id']: node['format'] for node in content.get('nodes', []) if node.get('format')}
                      if original_word else compiled.get('node_format') or {})
    return {'source_typography': typography, 'current_node_overrides': node_overrides,
            'current_document_format': {} if original_word else content.get('format') or {},
            'measured_output_geometry': output.get('review_geometry') or {'status': 'UNAVAILABLE'},
            'interpretation': '字体与坐标来自当前文件；单位为pt，比较截图坐标前须按页面宽度换算。测量不替代逐页视觉检查。'}
