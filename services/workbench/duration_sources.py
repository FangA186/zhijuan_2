"""Collect explicit exam durations from current source text, with provenance."""
import re
from services.requirements.catalogue import digest

NUMBER = r'(?:\d+(?:\.\d+)?|[一二两三四五六七八九十百]+)'
PATTERN = re.compile(
    rf'(?:考试(?:时间|时长|用时)?|答卷时间|答题时间|作答时间|作业时长|时长|'
    rf'exam\s*(?:duration|time)|time\s*allowed)\s*(?:为|是|设为|定为|改为|调整为)?'
    rf'\s*[:：=]?\s*(?P<number>{NUMBER})\s*(?P<unit>分钟|分(?!值)|小时|minutes?|mins?|hours?|hrs?)',
    re.I)


def minutes(number, unit):
    if re.fullmatch(r'\d+(?:\.\d+)?', number):
        value = float(number)
    else:
        digits = dict(zip('一二两三四五六七八九', [1,2,2,3,4,5,6,7,8,9]))
        value, pending = 0, 0
        for char in number:
            if char in digits:
                pending = digits[char]
            else:
                value += (pending or 1) * {'十': 10, '百': 100}[char]
                pending = 0
        value += pending
    value *= 60 if unit.lower().startswith(('小时', 'hour', 'hr')) else 1
    return int(value) if float(value).is_integer() and 1 <= value <= 1440 else None


def collect(data, *, loader=None):
    if loader is None:
        from services.template_documents.repository import TemplateDocumentRepository
        loader = TemplateDocumentRepository().get_source_bundle
    state = data.get('state') or {}
    found, bundles = {}, {}

    def add(text, origin, source_id):
        for match in PATTERN.finditer(text):
            value = minutes(match['number'], match['unit'])
            if value is None:
                continue
            source = {'label': origin, 'source_id': source_id, 'quote': match[0]}
            records = found.setdefault(value, [])
            if source not in records:
                records.append(source)

    revisions = state.get('message_text_revisions') or {}
    for index, message in enumerate(data.get('messages', [])):
        if message.get('role') == 'user':
            identity = message.get('id') or f'user-message:{index}'
            add(revisions.get(identity, message.get('text', '')), '你的文字要求', identity)
    from .source_reference_groups import reference_group
    overrides = state.get('material_text_overrides') or {}
    for file in data.get('files', []):
        if file.get('kind') != 'original' or not file.get('template_id'):
            continue
        identity = file['template_id']
        if identity not in bundles:
            bundles[identity] = loader(identity) or {}
        bundle = bundles[identity]
        if not bundle:
            continue
        group = reference_group(bundle, file['id'])
        if not group.get('complete') or group.get('errors'):
            continue
        if file['id'] in overrides:
            add(overrides[file['id']], file['name'], file['id'])
            continue
        # Includes parser/OCR text, but excludes visual placeholder descriptions.
        for segment in group.get('segments', []):
            if segment.get('kind') in {'text', 'image'} and not segment.get('visual_fallback'):
                add(str(segment.get('text') or ''), file['name'], file['id'])
    header = (state.get('structure') or {}).get('header') or {}
    duration = header.get('duration_minutes')
    if type(duration) is int and 1 <= duration <= 1440 and duration not in found:
        found[duration] = [{'label': '参考卷卷头', 'source_id': 'reference-header',
                            'quote': f'考试时间：{duration}分钟'}]
    candidates = [{'minutes': value, 'sources': found[value]} for value in sorted(found)]
    return {'candidates': candidates, 'hash': digest(candidates), 'conflict': len(candidates) > 1}


def validate_choice(data, values):
    facts = collect(data)
    if facts['conflict'] and values.get('duration_sources_hash') != facts['hash']:
        raise ValueError('材料中有多个考试时长，请核对来源并选择本次采用的时长')
    return facts

def apply_guidance(data, guidance):
    duration = collect(data)
    guidance['duration_sources'] = duration
    state = data.get('state') or {}
    manual = any(values.get('duration_minutes') for values in [
        state.get('known_values') or {}, state.get('draft') or {},
        (state.get('workflow') or {}).get('draft') or {}])
    if not manual:
        if duration['conflict']:
            guidance['known_values'].pop('duration_minutes', None)
        elif len(duration['candidates']) == 1:
            guidance['known_values']['duration_minutes'] = duration['candidates'][0]['minutes']
        else:
            guidance['known_values'].pop('duration_minutes', None)
