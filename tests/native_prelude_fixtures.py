"""Synthetic source metadata; no actual question text or private source output."""
import hashlib
from io import BytesIO
from docx import Document
from services.workbench.native_prelude_facts import source_prelude_parts


def fixture():
    texts = ['2025-2026学年度第一学期', '座号：', '源标题', '分值：100分 时间：60分钟',
        '可能用到的相对原子质量：C-12 H-1 O-16Na-23', '选择题', '1．原题干', '原子量已在题目中给定']
    document = Document()
    for text in texts: document.add_paragraph(text)
    output = BytesIO(); document.save(output); source = output.getvalue()
    structure = {'template_id': 'template', 'version': 1,
        'header': {'title': '源标题', 'total_score_x100': 10000, 'duration_minutes': 60},
        'unresolved': [], 'material_groups': [], 'sections': [{'id': 'section', 'title': '选择题',
            'score_x100': 10000, 'questions': [{'id': 'q1', 'number_label': '1', 'kind': 'short_answer',
                'score_x100': 10000, 'children': []}]}]}
    proof = source_prelude_parts(source, structure)
    mapped = {p['paragraph_id']: p['selector'] for p in proof}
    bindings = [{'paragraph_id': 'xml-p' + str(i+1), 'action': 'replace',
        'selectors': [mapped.get('xml-p' + str(i+1), 'q1/prompt/' + str(i-6))], 'images': {}}
        for i in range(len(texts))]
    return source, structure, bindings
