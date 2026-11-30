"""Teacher-facing completed excerpts and live public text, excluding private reasoning."""
import base64
import copy
import hashlib
from functools import lru_cache
from services import diagram_assets
from services.diagram_assets import diagram_asset_matches, load_diagram
from services.exam.generation_mode import validate_job_mode
from services.agent_runtime.validation.schema_validator import validate_student_candidate
from services.api.job_attempts import run_record_key
from .progress import slot_leaf_count
from .public_text_stream import public_text_fragments


def _leaves(question, context=()):
    children = question.get('children') or []
    if children:
        parent = {**question, 'children': []}
        return [leaf for child in children for leaf in _leaves(child, (*context, parent))]
    return [(question, context)]


@lru_cache(maxsize=128)
def _verified_asset_preview(asset_id, alt, data, metadata_sha):
    # A cache entry attests only these content-addressed bytes and metadata.
    if not diagram_asset_matches(asset_id, alt): return None
    if data.startswith(b'\x89PNG\r\n\x1a\n'): media = 'image/png'
    elif data.startswith(b'<svg '): media = 'image/svg+xml'
    else: return None
    return f'data:{media};base64,' + base64.b64encode(data).decode('ascii')


def _public_assets(questions):
    previews = {}
    for question in questions:
        blocks = list(question['prompt']) + [block for option in question['options'] for block in option['content']]
        for block in blocks:
            if block['type'] != 'asset' or block['asset_id'] in previews: continue
            # Re-read and hash-check bytes on every snapshot, including cache hits.
            data = load_diagram(block['asset_id'])
            if not data: continue
            try: metadata = (diagram_assets.ASSET_DIR / (block['asset_id'] + '.json')).read_bytes()
            except FileNotFoundError: metadata = b''
            except OSError: continue
            preview = _verified_asset_preview(block['asset_id'], block['alt'], data,
                hashlib.sha256(metadata).hexdigest())
            if preview: previews[block['asset_id']] = preview
    return previews


def _excerpt(question):
    texts = [b['text'] for b in question.get('prompt', []) if b.get('type') == 'text']
    if not texts:
        texts = [b.get('alt', '') for b in question.get('prompt', []) if b.get('type') == 'asset']
    return ' '.join(texts).strip()[:600]


def generation_display_fields(job, repo, native=None, known_bad_slots=()):
    if not job or job.get('job_kind'): return {}
    try:
        if validate_job_mode(job) != 'student_only': return {}
    except ValueError: return {}
    rows = {row['slot_id']: row for row in repo.results(job['job_id'])}
    from .generation_shape_targets import shape_targets
    bad = {t['slot_id'] for t in shape_targets(job, native, list(rows.values()), repository=repo)} if native else set()
    bad.update(known_bad_slots)
    completed, failed, offset, active = [], [], 0, None
    for slot in job.get('slots', []):
        count = slot_leaf_count(slot)
        if slot['status'] in {'READY', 'REVIEW_REQUIRED'} and slot['slot_id'] in rows and slot['slot_id'] not in bad:
            candidate = rows[slot['slot_id']]['candidate']
            try: validate_student_candidate(candidate)
            except ValueError: candidate = None
            if candidate:
                for i, (question, context) in enumerate(_leaves(candidate['public'])):
                    completed.append({'number': offset+i+1, 'slot_id': slot['slot_id'],
                        'excerpt': _excerpt(question), 'review_required': slot['status'] == 'REVIEW_REQUIRED',
                        'question': copy.deepcopy(question), 'context': copy.deepcopy(list(context)),
                        'public_asset_previews': _public_assets((*context, question))})
        elif slot['status'] == 'FAIL' or slot['slot_id'] in bad: failed.extend(range(offset+1, offset+count+1))
        elif slot['status'] == 'AUTHORING': active = (slot, offset+1)
        offset += count
    stream = None
    if active:
        slot, number = active
        record = (job.get('run_refs', {}).get(slot['slot_id']) or {}).get(
            run_record_key(slot, 'author', slot.get('repair_attempt', 0)), {})
        fragments, events, updated = [], [], job.get('updated_at')
        started = next((event.get('timestamp') for event in job.get('activity', [])
            if record.get('run_id') and event.get('run_id') == record['run_id']
            and event.get('kind') == 'hermes_run_admitted'), None)
        labels = {'phase_started': '正在准备题面', 'hermes_run_admitted': '模型已开始生成',
                  'completed': '响应已结束，正在检查', 'candidate_checkpoint': '题面检查已记录'}
        for event in job.get('activity') or []:
            if (event.get('slot_id') != slot['slot_id'] or event.get('role') != 'author'
                    or event.get('attempt', 0) != slot.get('repair_attempt', 0)
                    or event.get('run_id') != record.get('run_id')): continue
            kind, data = event.get('kind'), event.get('data') or {}
            if kind == 'message.delta':
                fragments.append(data.get('delta', ''))
                updated = event.get('timestamp')
            label = labels.get(kind)
            if kind == 'stream.unavailable': label = '实时连接暂时中断，仍在读取原任务'
            if label: events.append({'at': event.get('timestamp'), 'message': label})
        texts = public_text_fragments(''.join(fragments))
        stream = {'number': number, 'slot_id': slot['slot_id'], 'repair_attempt': slot.get('repair_attempt', 0),
            'status': job['status'], 'updated_at': updated, 'started_at': started, 'public_chars': sum(map(len, texts)),
            'preview': '\n'.join(texts)[:1200], 'events': events[-6:],
            'notice': '公开题面草稿流，尚未通过检查；不包含模型私有思考链。'}
    return {'generation_display': {'completed': completed, 'failed_numbers': failed, 'stream': stream}}
