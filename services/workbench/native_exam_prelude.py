"""Finite source-proven exam notices and split title/metrics, never arbitrary prose."""
import re

NOTICES = {
    'heading': '注意事项：',
    'answer_sheet': '本卷为试题卷。考生必须在答题卡上解题作答，写在试题卷、草稿纸上的答案无效。',
    'return_papers': '考试结束后，请将试题卷和答题卡一并交回。',
}
SUBJECT = re.compile(r'(语文|数学|英语|道德与法治|物理|化学|历史|地理|生物)试题卷\Z')
METRICS = re.compile(r'[（(]全卷[一二三四五六七八九十\d]+个?大题[，,]共\d{1,3}个?小题[；;，,]满分\d{1,3}分[，,]考试用时\d{1,3}分钟[）)]\Z')


def identify(text, structure, *, recognition_version=2):
    compact = re.sub(r'\s+', '', text)
    notice = re.sub(r'^\d{1,2}[．.、]', '', compact)
    for name, value in NOTICES.items():
        if notice == value:
            prefix = text[:len(text)-len(value)] if text.endswith(value) else ''
            return 'context/notice/'+name, {'notice_number': prefix if re.fullmatch(r'\d{1,2}[．.、]', prefix) else ''}
    if SUBJECT.fullmatch(compact):
        return 'context/subject_paper_label', {}
    title = (structure.get('header') or {}).get('title') or ''
    if len(text) >= 8 and re.fullmatch(r'20\d{2}.*(?:考试|检测|测试)', text) and title.startswith(text+' '):
        return 'context/title', {}
    band = re.fullmatch(r'第([ⅠⅡⅢⅣIVX一二三四]+)卷[（(](选择题|综合题|非选择题)[，,]共(\d{1,3})分[）)]', compact)
    if band:
        category = {'选择题': {'选择题'}, '非选择题': {'综合题','非选择题'}, '综合题': {'综合题','非选择题'}}[band[2]]
        matches = [sec for sec in structure['sections'] if re.sub(r'^[一二三四五六七八九十]+[、．.]', '', sec['title']) in category
                   and sec.get('score_x100') == int(band[3])*100]
        if len(matches) == 1:
            return 'context/section_band/'+matches[0]['id'], {'paper_number': band[1], 'paper_section_label': band[2]}
    if METRICS.fullmatch(compact):
        return 'context/full_exam_metrics', {}
    if recognition_version >= 2:
        from services.reference_layout.native_public_metadata import METRICS as FULL_METRICS, NOTICE
        if FULL_METRICS.fullmatch(compact.removesuffix(NOTICE)):
            return 'context/full_exam_metrics', ({'exam_notice':'answer_card_and_steps'} if compact.endswith(NOTICE) else {})
    return None


def public_value(proof, spec, structure):
    selector = proof['selector']
    if selector.startswith('context/notice/'):
        name = selector.removeprefix('context/notice/')
        if name not in NOTICES: raise ValueError('NATIVE_NOTICE_UNKNOWN')
        return proof.get('notice_number', '') + NOTICES[name]
    if selector == 'context/subject_paper_label':
        subject = spec.get('subject_label')
        if not isinstance(subject, str) or not SUBJECT.fullmatch(subject+'试题卷'):
            raise ValueError('NATIVE_SUBJECT_REQUIRED')
        return subject+'试题卷'
    if selector.startswith('context/section_band/'):
        section = next(sec for sec in structure['sections'] if sec['id'] == selector.split('/')[-1])
        title = re.sub(r'^[一二三四五六七八九十]+[、．.]', '', section['title'])
        return f'第{proof["paper_number"]}卷（{proof["paper_section_label"]}，共{section["score_x100"]/100:g}分）'
    if selector == 'context/full_exam_metrics':
        score, duration = spec.get('total_score_x100'), spec.get('duration_minutes')
        if type(score) is not int or score <= 0 or type(duration) is not int or duration <= 0:
            raise ValueError('NATIVE_PRELUDE_CONFIRMED_METRICS_REQUIRED')
        count = 0
        for section in structure['sections']:
            for question in section['questions']:
                label = str(question.get('number_label') or '')
                group = re.fullmatch(r'(\d+)\s*[-–—～~至]\s*(\d+)', label)
                count += int(group[2])-int(group[1])+1 if group else 1
        value = f'（全卷{len(structure["sections"])}个大题，共{count}个小题；满分{score/100:g}分，考试用时{duration}分钟）'
        if proof.get('exam_notice') == 'answer_card_and_steps':
            from services.reference_layout.native_public_metadata import NOTICE
            value += NOTICE
        return value
    return None
