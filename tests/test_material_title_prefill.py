from copy import deepcopy
from io import BytesIO

from docx import Document
from docx.shared import Pt
from services.material_understanding.sources import epoch, projection
from services.draft_first.generation_validation import check_generation
from services.draft_first.canonical_student_word import render_student_word
from tests.test_draft_generation_difficulty import generation_job, authored
from tests.test_word_preview_v2 import source_docx, content


def session(title=None):
    book = {'dims': {'zxxnj': {'name': '六年级'}, 'zxxxk': {'name': '数学'}, 'zxxcc': {'name': '下册'}},
            'selected_units': [{'title': '第二单元'}, {'title': '第四单元'}]}
    data = {'state': {'curriculum_selection': {'textbooks': [book]}}, 'messages': [], 'files': []}
    data['state']['material_understanding'] = {'input_epoch': epoch(data), 'status': 'COMPLETED',
                                             'values': {'title': title}, 'field_issues': []}
    return data


def test_old_result_and_current_scope():
    s = session('五年级数学单元卷')
    before = deepcopy(s)
    assert projection(s)['values']['title'] == '六年级下册数学第二、四单元练习卷'
    assert s == before
    assert projection(session('周末综合练习'))['values']['title'] == '周末综合练习'
    stale = session()
    stale['messages'].append({'id': 'm', 'role': 'user', 'text': '改变范围'})
    assert projection(stale)['values']['title'] is None


def test_partial_scope_and_explicit_teacher_title():
    s = session()
    s['state']['curriculum_selection']['textbooks'][0]['selected_units'] = [{'title':'图形与几何','selection':'partial'}]
    s['state']['material_understanding']['input_epoch'] = epoch(s)
    assert projection(s)['values']['title'] == '六年级下册数学图形与几何（选读）练习卷'
    s['messages'].append({'role':'user','id':'m','text':'标题用五年级复习卷'})
    s['state']['material_understanding'].update(input_epoch=epoch(s), values={'title':'五年级复习卷'})
    assert projection(s)['values']['title'] == '五年级复习卷'


def test_teacher_saves_title_and_model_cannot_rename_it():
    job, output = generation_job(), authored()
    job['input']['spec']['title'] = '教师确认的标题'
    assert check_generation(job, output)['paper']['title'] == '教师确认的标题'


def test_word_preserves_the_source_title_format_for_a_new_name():
    s = session()
    title = projection(s)['values']['title']
    doc = Document(BytesIO(source_docx()))
    r = doc.paragraphs[0].runs[0]
    r.font.name, r.font.size, r.bold = '楷体', Pt(19), True
    buf = BytesIO()
    doc.save(buf)
    paper = content()
    paper['title'] = title
    result = render_student_word(buf.getvalue(), paper, {'title':title, **s['state']}, None, {}, None)
    first = Document(BytesIO(result)).paragraphs[0]
    assert first.text == title
    assert (first.runs[0].font.name, first.runs[0].font.size, first.runs[0].bold) == ('楷体', Pt(19), True)


def test_missing_title_uses_template_title_style_and_keeps_identity():
    d = Document(BytesIO(source_docx()))
    d.paragraphs[0].clear()
    d.paragraphs[0].style = d.styles['Title']
    d.styles['Title'].font.name = '宋体'
    buf = BytesIO()
    d.save(buf)
    c = content()
    raw = render_student_word(buf.getvalue(), c, {'curriculum_selection': session()['state']['curriculum_selection']},
                              None, {}, None)
    out = Document(BytesIO(raw))
    title = next(p for p in out.paragraphs if p.text == c['title'])
    assert title.style.font.name == '宋体'
    assert any('学号' in p.text and '姓名' in p.text for p in out.paragraphs)


def test_score_table_uses_all_selected_unit_numbers():
    from services.draft_first.template_header_metadata import unit_text
    assert unit_text('四年级数学第1、3、5单元练习卷') == '第1单元、第3单元、第5单元'
