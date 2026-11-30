"""Synthetic original Word and current content for in-place replacement tests."""
from io import BytesIO
from docx import Document
from docx.shared import Cm

TITLE = '2026年春学期九年级质检 数学试题卷'


def source_docx():
    document = Document()
    section = document.sections[0]
    section.page_width, section.page_height = Cm(21), Cm(29.7)
    for name in ('top_margin', 'bottom_margin', 'left_margin', 'right_margin'):
        setattr(section, name, Cm(2))
    document.add_paragraph('旧卷标题')
    document.add_paragraph('数学试题卷')
    document.add_paragraph('命题人：张三')
    document.add_paragraph('(全卷三个大题，共6个小题，共2页；满分100分，考试用时90分钟)')
    document.add_paragraph('一、选择题（本大题共2小题，每小题2分，共4分）')
    document.add_paragraph('1．旧题一：只存在于旧卷的长句描述文字甲乙丙丁')
    document.add_paragraph('A．x\tB．y')
    document.add_paragraph('2．旧题二：另一段只存在于旧卷的长描述文字戊己庚辛')
    document.add_paragraph('二、解答题（本大题共1小题，共6分）')
    document.add_paragraph('3．旧题三：最后一道只存在于旧卷的独有描述文字子丑寅卯')
    buffer = BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def content():
    nodes = [
        {'node_id': 'sec_s1', 'kind': 'section', 'parent_id': None, 'order': 0,
         'number_label': '一', 'text': '选择题（共2小题，每小题2分，共4分）'},
        {'node_id': 'q1', 'kind': 'question', 'parent_id': 'sec_s1', 'order': 1,
         'number_label': '1', 'text': '新题一：下列方程是一元二次方程的是（　　）'},
        {'node_id': 'q1_oA', 'kind': 'option', 'parent_id': 'q1', 'order': 1,
         'number_label': 'A', 'text': 'x²+1=0'},
        {'node_id': 'q1_oB', 'kind': 'option', 'parent_id': 'q1', 'order': 2,
         'number_label': 'B', 'text': 'x+y=1'},
        {'node_id': 'q2', 'kind': 'question', 'parent_id': 'sec_s1', 'order': 2,
         'number_label': '2', 'text': '新题二：函数 y=2x 的图象经过第（　　）象限'},
        {'node_id': 'sec_s2', 'kind': 'section', 'parent_id': None, 'order': 1,
         'number_label': '二', 'text': '解答题（共1小题，共6分）'},
        {'node_id': 'q3', 'kind': 'question', 'parent_id': 'sec_s2', 'order': 1,
         'number_label': '3', 'text': '新题三：计算 1+1 的值，并写出过程。'},
        {'node_id': 'q3_space', 'kind': 'answer_space', 'parent_id': 'q3', 'order': 1,
         'text': '作答区：\n____\n____\n____\n____'},
    ]
    return {'mode': 'draft_first_v1', 'nodes': nodes, 'title': TITLE,
            'status': 'EDITABLE_DRAFT', 'revision': 1, 'schema_version': 1,
            'completeness_issues': []}


def spec():
    return {'mode': 'draft_first_v1', 'title': TITLE, 'duration_minutes': 90,
            'layout_preferences': {}, 'schema_version': 1}
