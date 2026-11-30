"""Trusted metadata values for the in-place plan; source phrasing is kept, numbers replaced."""
from .errors import InplaceUnsupported
from .metadata import summary_text
import re


def scoring_total(scoring):
    if not scoring:
        return None
    known = [item for item in scoring.get('items', [])
             if item.get('status') == 'KNOWN' and item.get('points_x100') is not None
             and item.get('kind') in {'question', 'independent', 'bonus'}]
    return sum(item['points_x100'] for item in known) if known else None


def metadata_values(field, content, spec, counts, scoring, suffix='', source_sha='', source_title=''):
    kind = field['field']
    if kind == 'blank':
        return {'action': 'preserve'}
    if kind == 'title':
        value = content['title']
        if suffix and value.endswith(suffix) and len(value) > len(suffix):
            value = value[:-len(suffix)].rstrip()
        if not value:
            raise InplaceUnsupported([{'block_id': field['block_id'],
                                       'reason': '卷头标题与源标题后缀冲突'}])
        return {'action': 'replace', 'value': value}
    if kind == 'title_suffix':
        suffix = (field['source_text'] or '').strip()
        # An unchanged first-line title need not include the source's separate subject line.
        if content['title'] == source_title and re.fullmatch(
                r'(语文|数学|英语|物理|化学|生物|政治|历史|地理|科学|道德与法治)(试题卷|试卷|试题)', suffix):
            return {'action': 'replace', 'value': suffix}
        if not content['title'].endswith(suffix) or content['title'] == suffix:
            raise InplaceUnsupported([{'block_id': field['block_id'],
                                       'reason': '卷头第二行不是当前标题后缀，不能猜测'}])
        return {'action': 'replace', 'value': suffix}
    if kind == 'author':
        from services.draft_first.paper_header import resolve_author
        return resolve_author(field, spec, source_sha)
    if kind == 'summary':
        text, replaced = summary_text(field['source_text'], counts,
                                      maximum_x100=scoring_total(scoring),
                                      duration_minutes=spec.get('duration_minutes'))
        if not replaced:
            raise InplaceUnsupported([{'block_id': field['block_id'],
                                       'reason': '卷头综合说明句式无法确定，不重建'}])
        return {'action': 'replace', 'value': text, 'replaced_fields': replaced}
    if kind == 'duration':
        return {'action': 'replace',
                'value': f"考试时间：{spec.get('duration_minutes', '未定')}分钟"}
    raise InplaceUnsupported([{'block_id': field['block_id'], 'reason': '未支持的卷头字段：' + kind}])
