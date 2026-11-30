"""Private teacher listening material, stored outside public student candidates and APIs."""
import hashlib
import json
import os
from pathlib import Path

from .listening_policy import MAX_SCRIPT_TEXT, is_structured_script, listening_script_size
from .student_generation_input import author_spec, author_slot

ROOT = Path(__file__).resolve().parents[2] / '.runtime' / 'teacher-listening'
INSTRUCTION = (
    '只创作教师朗读材料，不写题目答案。材料必须覆盖当前所有听力题槽，并按结构化 ListeningScriptV1 返回：'
    'opening（卷头中文旁白）、sections（每个听力大题一节，含 order/genre/title/instruction 中文朗读指令、'
    'read_count 与 items）、closing（结束语）。read_count 按 spec.listening_config 的 sentence/dialogue/passage 填写；'
    '对话轮流使用 FEMALE 与 MALE，单项朗读可用 FEMALE 或 MALE；中文提示用 NARRATOR。'
    '不得写答案、选项字母、解析或评分。')


def path_for(ref):
    return ROOT / (hashlib.sha256(ref.encode()).hexdigest() + '.json')


def _validate_script(script):
    from services.agent_runtime.validation.schema_validator import load_schema
    import jsonschema
    from .generation_context import GenerationFailure
    try:
        jsonschema.validate(script, load_schema('listening-script-v1.schema.json'))
    except jsonschema.ValidationError as exc:
        raise GenerationFailure('FAILED', 'LISTENING_MATERIAL_INVALID', phase='listening_material') from exc
    if not is_structured_script(script) or not 20 <= listening_script_size(script) <= MAX_SCRIPT_TEXT:
        raise GenerationFailure('FAILED', 'LISTENING_MATERIAL_INVALID', phase='listening_material')


def generate_material(ctx):
    payload = {'spec': author_spec(ctx.spec), 'slot': author_slot(ctx.slot), 'instruction': INSTRUCTION}
    ref = ctx.ref('listening_material')
    if path_for(ref).exists():
        record = json.loads(path_for(ref).read_text())
        if record.get('task_ref') != ref or record.get('exam_id') != ctx.exam_id or record.get('spec_revision') != ctx.slot.get('spec_revision'):
            raise ValueError('LISTENING_MATERIAL_IDENTITY_CHANGED')
        return record['script']
    result = ctx.run('listening_material', payload, 'teacher_listening_material')
    script = result.get('script')
    _validate_script(script)
    ROOT.mkdir(parents=True, exist_ok=True)
    os.chmod(ROOT, 0o700)
    record = {'task_ref': ref, 'exam_id': ctx.exam_id, 'slot_id': ctx.slot['slot_id'],
              'spec_revision': ctx.slot.get('spec_revision'), 'script': script}
    path = path_for(ref)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, 'w') as stream:
        json.dump(record, stream, ensure_ascii=False)
        stream.flush()
        os.fsync(stream.fileno())
    return script


def script_for_job(job, slot):
    from services.api.job_attempts import generation_ref
    ref = generation_ref(job['job_id'], slot) + ':listening_material'
    record = json.loads(path_for(ref).read_text())
    if (record['task_ref'] != ref or record['exam_id'] != job['exam_id'] or record['slot_id'] != slot['slot_id']
            or record['spec_revision'] != job['spec_revision']):
        raise ValueError('LISTENING_MATERIAL_IDENTITY_CHANGED')
    return record['script']
