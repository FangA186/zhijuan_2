"""Controlled AI slot-mapping fallback for non-standard Word templates."""
from datetime import datetime, timedelta, timezone
import hashlib
import os

from docx.oxml.ns import qn

from ..inventory import own_text
from .markers import PreviewLayoutError


def ai_slot_fallback_enabled():
    return (os.environ.get('ZHIJUAN_AI_SLOT_FALLBACK') or '').strip().lower() in {'1', 'true', 'yes', 'on'}


def _all_paragraphs(element):
    return list(element.iter(qn('w:p')))


def summarize_body_blocks(children):
    """Build compact non-XML summaries of body-level elements for slot mapping."""
    summaries = []
    for index, element in enumerate(children):
        is_table = element.tag == qn('w:tbl')
        texts = [own_text(p).strip() for p in _all_paragraphs(element) if own_text(p).strip()]
        preview = ' '.join(texts)[:160]
        summaries.append({
            'index': index,
            'tag': 'table' if is_table else 'paragraph',
            'text_preview': preview,
            'nonempty': bool(preview),
            'bold': False if is_table else len(list(element.iter(qn('w:b')))) > 0,
            'table_rows': len(list(element.iter(qn('w:tr')))) if is_table else 0,
            'table_cols': len(list(element.iter(qn('w:gridCol')))) if is_table else 0,
        })
    return summaries


def _strict_int(value, name):
    if isinstance(value, bool) or not isinstance(value, int):
        raise PreviewLayoutError(f'AI槽位映射字段无效：{name}')
    return value


def _strict_increasing_indices(values, name, low, high):
    if not isinstance(values, list):
        raise PreviewLayoutError(f'AI槽位映射列表无效：{name}')
    cleaned, prev = [], -1
    for item in values:
        idx = _strict_int(item, name)
        if idx < low or idx >= high or idx <= prev:
            raise PreviewLayoutError(f'AI槽位映射索引越界或未严格递增：{name}')
        cleaned.append(idx)
        prev = idx
    return cleaned


def validate_slot_mapping(mapping, total_blocks):
    """Validate bounds, middle non-emptiness, disjointness, and strict monotonicity."""
    if not isinstance(mapping, dict):
        raise PreviewLayoutError('AI未返回有效的模板槽位映射')
    header_end = _strict_int(mapping.get('header_end_index'), 'header_end_index')
    frame_start = _strict_int(mapping.get('frame_start_index'), 'frame_start_index')
    if header_end < 0 or header_end >= total_blocks or frame_start <= header_end or frame_start > total_blocks:
        raise PreviewLayoutError('AI模板槽位分区边界越界')
    q_indices = _strict_increasing_indices(
        mapping.get('question_start_indices'), 'question_start_indices', header_end, frame_start,
    )
    if not q_indices:
        raise PreviewLayoutError('AI未识别出任何模板题位')
    h_indices = _strict_increasing_indices(
        mapping.get('heading_indices'), 'heading_indices', header_end, frame_start,
    )
    if set(q_indices) & set(h_indices):
        raise PreviewLayoutError('AI模板槽位标题与题位索引重叠')
    return {
        'header_end_index': header_end,
        'frame_start_index': frame_start,
        'question_start_indices': q_indices,
        'heading_indices': h_indices,
    }


SLOT_MAPPER_INSTRUCTIONS = (
    'Identify structural block indices in an exam Word document from the provided `blocks` summary array. '
    'Return ONLY a JSON object with exactly 4 keys: `header_end_index`, `frame_start_index`, '
    '`question_start_indices`, and `heading_indices`. '
    '`header_end_index` is the first block index of the question/section body (after title, exam metadata, '
    'student info, and header score table). '
    '`frame_start_index` is the first trailing non-question frame block (e.g. blank composition grid table), '
    'or len(blocks) if none. '
    '`heading_indices` lists section-heading block indices in [header_end_index, frame_start_index) in strictly '
    'increasing order. '
    '`question_start_indices` lists non-empty question-start block indices in [header_end_index, frame_start_index) '
    'in strictly increasing order, disjoint from `heading_indices`.'
)


def default_dsh_slot_mapper(payload):
    """Single-shot no-tool DSH call for non-standard template slot mapping."""
    from services.agent_runtime.contract import AgentRequest
    from services.agent_runtime.dsh.adapter import DshAgentAdapter
    from services.agent_runtime.skills import skill_for_role
    from services.api.settings import settings

    skill = skill_for_role('draft_layout_mapper')
    digest = hashlib.sha256(str(payload).encode('utf-8')).hexdigest()[:12]
    request = AgentRequest(
        task_ref=f'preview-slot-map:{digest}',
        provider='custom:totokens',
        model_id=settings.deepseek_model_id,
        role='draft_layout_mapper',
        input_payload={**payload, 'skill_instructions': SLOT_MAPPER_INSTRUCTIONS},
        schema_name='preview-slot-mapping-v1',
        skill_bundle_hash=hashlib.sha256(skill.file_path.read_bytes()).hexdigest(),
        policy_hash='',
        max_iterations=1,
        deadline_utc=(datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat(),
        capability_grant_ref='isolated-draft-first-no-tools',
    )
    result = DshAgentAdapter().run_stage(request)
    if result.status != 'SUCCEEDED' or not isinstance(result.payload, dict):
        raise PreviewLayoutError(f'AI模板结构识别未完成({result.status})')
    return dict(result.payload)


def map_nonstandard_layout(children, content, *, slot_mapper=None):
    """Map non-standard template blocks to (first, frame_position, question_starts, heading_starts)."""
    if not children:
        raise PreviewLayoutError('原模板正文为空，无法原位预览')
    questions = [n for n in content.get('nodes', []) if n.get('kind') == 'question']
    sections = [n for n in content.get('nodes', []) if n.get('kind') == 'section']
    payload = {
        'phase': 'preview_slot_mapping',
        'blocks': summarize_body_blocks(children),
        'draft_summary': {
            'question_count': len(questions),
            'section_count': len(sections),
            'title': content.get('title') or '',
        },
    }
    mapper = slot_mapper or default_dsh_slot_mapper
    try:
        raw = mapper(payload)
    except PreviewLayoutError:
        raise
    except Exception as exc:
        raise PreviewLayoutError(f'AI模板结构识别失败：{exc}') from exc
    cleaned = validate_slot_mapping(raw, len(children))
    return (
        cleaned['header_end_index'],
        cleaned['frame_start_index'],
        [children[i] for i in cleaned['question_start_indices']],
        [children[i] for i in cleaned['heading_indices']],
    )
