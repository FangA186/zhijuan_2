"""Source-proven exam captions restored from frozen public metadata, not model prose."""
import re

METRICS = re.compile(r'[（(]全卷共?([一二两三四五六七八九十\d]+)个?大题[，,](?:共)?(\d+)个?小题[；;，,]满分(\d+)分[，,；;]考试用时(\d+)分钟[）)]\Z')
NOTICE = '注意：所有答案均须填写在答题卡的相应位置。解答题应写出必要步骤。'
ANSWER_NOTE = '（以下留作解答区域）'


def public_figure_caption(source, structure):
    match = re.fullmatch(r'\s*[（(]第\s*(\d{1,2})\s*题图[）)]\s*', source)
    if not match: return None
    from .native_printed_labels import question_label_map, identity
    if ('main', match[1]) in {identity(v) for v in question_label_map(structure).values()}:
        return source.strip()
    return None


def main_question_count(structure):
    count = 0
    for section in structure['sections']:
        for question in section['questions']:
            label = str(question.get('number_label') or '')
            group = re.fullmatch(r'(\d+)\s*[-–—～~至]\s*(\d+)', label)
            count += int(group[2]) - int(group[1]) + 1 if group else 1
    return count


def restore_metadata(source, rendered, structure, context, *, selector):
    compact = re.sub(r'\s+', '', source)
    metrics = METRICS.fullmatch(compact.removesuffix(NOTICE))
    if metrics:
        score, duration = context.get('context/total_score'), context.get('context/duration_minutes')
        count = main_question_count(structure)
        names = dict(zip('一二三四五六七八九十',range(1,11)));names['两']=2
        sections = int(metrics[1]) if metrics[1].isdigit() else names.get(metrics[1])
        if (score != metrics[3] or duration != metrics[4] or count != int(metrics[2])
                or sections != len(structure['sections'])):
            raise ValueError('NATIVE_SOURCE_METRICS_FROZEN_MISMATCH')
        # Historical misbinding is repairable only for a content-free reading instruction.
        if not str(selector).startswith('context/') and not re.fullmatch(
                r'阅读材料[，,]完成第?\s*\d+\s*[-—–～~至]\s*\d+\s*题[。.]?', rendered):
            raise ValueError('NATIVE_METADATA_BINDING_REPAIR_REQUIRED')
        return source.strip()
    if not isinstance(selector, str) or not selector.startswith('context/section/'):
        return rendered
    sid = selector.split('/')[2]
    section = next((s for s in structure['sections'] if s['id'] == sid), None)
    if section is None:
        raise ValueError('NATIVE_PRINTED_SECTION_MISSING')
    from services.workbench.native_section_context import source_section_part
    if not source_section_part(source, section['title']):
        raise ValueError('NATIVE_PRINTED_SECTION_SOURCE_UNPROVEN')
    total = re.search(r'(?:共|合计|总计)\s*(\d+)\s*分', source)
    if total and int(total[1]) * 100 != section['score_x100']:
        raise ValueError('NATIVE_PRINTED_SECTION_SCORE_MISMATCH')
    return source.strip()


def restore_blank_metadata(source, structure, context):
    compact = re.sub(r'\s+', '', source)
    if compact == ANSWER_NOTE: return ANSWER_NOTE
    caption = public_figure_caption(source, structure)
    if caption: return caption
    subject = context.get('context/subject_label')
    if isinstance(subject, str) and subject and re.fullmatch(
            rf'(?:{re.escape(subject)}试题卷第\d{{1,3}}页共\d{{1,3}}页){{1,2}}', compact):
        return source.strip()
    if METRICS.fullmatch(compact.removesuffix(NOTICE)):
        return restore_metadata(source, '', structure, context, selector='context/restored_metrics')
    from services.workbench.native_section_context import source_section_part
    instruction = '应写出必要的推理和运算步骤'
    caption = source.replace('。' + instruction, '')
    for section in structure.get('sections', []):
        if not source_section_part(caption, section['title']):
            continue
        total = re.search(r'(?:共|合计|总计)\s*(\d+)\s*分', source)
        if total and int(total[1]) * 100 != section['score_x100']:
            raise ValueError('NATIVE_PRINTED_SECTION_SCORE_MISMATCH')
        return source.strip()
    return ''
