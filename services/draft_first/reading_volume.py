"""Per-passage reading volume facts passed with the authoring request.

Only structural counts are extracted (paragraphs, Chinese characters, questions, score);
the new paper's material is sized by its own grade/scope/duration instead of copying them.
"""
import re

from .word_inplace.inventory import own_text

SECTION = re.compile(r'^\s*[一二三四五六七八九十]+、')
SUBHEADING = re.compile(r'^\s*（[一二三四五六七八九十]+）')
QUESTION = re.compile(r'^\s*(\d{1,2})\s*[．.、]')
SCORE = re.compile(r'[（(]\s*(\d+)\s*分\s*[)）]')
RULE = re.compile(r'^[\s_＿─—-]{3,}$')
OPTION = re.compile(r'^\s*[A-H][．.、)）]')
INSTRUCTION = re.compile(r'^(?:请|阅读|读一读|根据|完成|认真).*?(?:材料|短文|文章|课文|题)')
TITLE_END = re.compile(r'[。！？：；]')
CJK = re.compile(r'[\u4e00-\u9fff]')


def _paragraphs(docx):
    from io import BytesIO
    from docx import Document
    from docx.oxml.ns import qn
    from .template_source_safety import open_source_docx
    try:
        document = Document(BytesIO(docx))
    except ValueError:
        document = open_source_docx(docx)
    return [own_text(paragraph).strip() for paragraph in document.element.body.iter(qn('w:p'))]


def reference_reading_volumes(docx):
    """Per reading passage: paragraph count, body Chinese characters, questions and score."""
    if not docx:
        return []
    groups, current = [], None
    section = ''
    for text in _paragraphs(docx):
        if not text:
            continue
        if SECTION.match(text) and len(text) <= 30:
            section = text
            current = None
            continue
        if SUBHEADING.match(text) and len(text) <= 40:
            current = {'section': section, 'subheading': text, 'title': '',
                       'paragraphs': 0, 'characters': 0, 'questions': 0, 'score_x100': 0,
                       'in_questions': False}
            groups.append(current)
            continue
        if current is None:
            current = {'section': section, 'subheading': '', 'title': '',
                       'paragraphs': 0, 'characters': 0, 'questions': 0, 'score_x100': 0,
                       'in_questions': False}
            groups.append(current)
        found = QUESTION.match(text)
        if found:
            current['in_questions'] = True
            current['questions'] += 1
            for score in SCORE.findall(text):
                current['score_x100'] += int(score) * 100
            continue
        if current['in_questions'] or RULE.fullmatch(text) or INSTRUCTION.match(text):
            continue
            continue
        if OPTION.match(text):
            continue
        if not current['title'] and len(CJK.findall(text)) <= 22 and not TITLE_END.search(text):
            current['title'] = text
            continue
        current['paragraphs'] += 1
        current['characters'] += len(CJK.findall(text))
    reading = [group for group in groups
               if group['questions'] and group['characters']
               and (group['subheading'] or '阅读' in group['section'] or '理解' in group['section'])]
    for group in reading:
        group.pop('in_questions', None)
    return reading


def current_reading_volumes(content):
    """Same facts for the saved draft's shared materials, used in acceptance records."""
    from .word_inplace.preview_v2.roles import material_roles
    groups = []
    for node in content['nodes']:
        if node['kind'] != 'shared_material':
            continue
        lines = [line for line in (node.get('text') or '').split('\n')]
        roles = material_roles(lines)
        paragraphs = characters = 0
        for line, role in zip(lines, roles):
            if role not in {'body'}:
                continue
            paragraphs += 1
            characters += len(CJK.findall(line))
        questions = [item for item in content['nodes']
                     if item.get('parent_id') == node['node_id'] and item['kind'] == 'question']
        groups.append({'node_id': node['node_id'], 'paragraphs': paragraphs,
                       'characters': characters, 'questions': len(questions),
                       'score_x100': sum(item.get('score_x100') or 0 for item in questions)})
    return groups
