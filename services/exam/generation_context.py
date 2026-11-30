"""One frozen slot's bounded role calls; no implicit retries or budget expansion."""
import hashlib
import json
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4
from threading import RLock

from reference_code.adapter_contract import RunRequest
from services.api.settings import settings

ROOT = Path(__file__).resolve().parents[2]


class GenerationFailure(RuntimeError):
    def __init__(self, status, code, *, phase=None, payload=None):
        self.status, self.phase, self.payload = status, phase, payload
        super().__init__(code)


class GenerationContext:
    def __init__(self, adapter, spec, slot, local_id, exam_id, refs, emit, cancelled):
        self.adapter, self.spec, self.slot, self.local_id = adapter, spec, slot, local_id
        self.exam_id = exam_id
        self.refs = refs or {r: f'{exam_id}:{local_id}:{r}:{uuid4().hex}' for r in ('author', 'solver')}
        self.refs.setdefault('reviewer', self.refs['author'].rsplit(':author', 1)[0] + ':reviewer')
        self.refs.setdefault('listening_material', self.refs['author'].rsplit(':author', 1)[0] + ':listening_material')
        self.emit, self.cancelled = emit, cancelled
        self.event_lock = RLock()
        self.attempt, self.calls, self.usage = 0, 0, {}
        self.deadline = datetime.now(timezone.utc) + timedelta(seconds=1200)
        self.policy_hash = hashlib.sha256((ROOT / 'configs/business-policy.example.yaml').read_bytes()).hexdigest()

    def ref(self, role):
        return self.refs[role] + (f':repair:{self.attempt}' if self.attempt else '')

    def event(self, role, event, **fields):
        with self.event_lock:
            self.emit(dict(event=event, phase=role, attempt=self.attempt, task_ref=self.ref(role), **fields))

    def run(self, role, payload, schema):
        if self.cancelled():
            raise GenerationFailure('CANCELLED', 'Cancelled before generation', phase=role)
        if self.calls >= 9 or datetime.now(timezone.utc) >= self.deadline:
            raise GenerationFailure('BUDGET_EXCEEDED', 'REPAIR_LIMIT_EXCEEDED', phase=role)
        student = getattr(self, 'student_only', False)
        if student and (role, schema) not in {('author', 'student_candidate'), ('listening_material', 'teacher_listening_material')}:
            raise GenerationFailure('FAILED', 'STUDENT_ONLY_ROLE_FORBIDDEN', phase=role)
        self.event(role, 'phase_started')
        runtime_role = 'student_author' if student and role == 'author' else role
        skill = {'listening_material':'listening-material-author', 'student_author': 'student-question-author', 'author': 'question-author', 'solver': 'blind-solver', 'reviewer': 'question-reviewer'}[runtime_role]
        def emit(event):
            event = dict(event)
            kind = event.pop('event')
            event.pop('task_ref', None)
            if event.get('engine') == 'deepseek_harness' and kind in {'run_admitted','run_completed'}:
                event['run_id'] = event.get('session_id') or self.ref(role)
                if kind == 'run_admitted': kind = 'hermes_run_admitted'
                else:
                    complete = event.get('finish_reason') == 'completed'
                    event.update(native_status='completed' if complete else 'failed', native_completed=complete, partial=not complete)
                    usage = dict(event.get('usage') or {})
                    if 'prompt_tokens' in usage: usage['input_tokens'] = usage['prompt_tokens']
                    if 'completion_tokens' in usage: usage['output_tokens'] = usage['completion_tokens']
                    event['usage'] = usage
            self.event(role, 'completed' if kind in ('hermes_run_completed', 'run_completed') else kind, **event)
        self.calls += 1
        result = self.adapter.run_stage(RunRequest(
            task_ref=self.ref(role), provider='custom:totokens', model_id=settings.deepseek_model_id,
            role=runtime_role, input_payload=payload, schema_name=schema,
            skill_bundle_hash=hashlib.sha256((ROOT / 'skills' / skill / 'SKILL.md').read_bytes()).hexdigest(),
            policy_hash=self.policy_hash, max_iterations=1,
            deadline_utc=min(self.deadline, datetime.now(timezone.utc) + timedelta(seconds=600 if student else 360)).isoformat(),
            capability_grant_ref='isolated-local-generation', budget_group_id=self.slot.get('model_budget_group_id')), emit, self.cancelled)
        self.usage[self.ref(role)] = dict(result.usage)
        if result.status != 'SUCCEEDED' or result.payload is None:
            raise GenerationFailure(result.status, result.error_code or 'Generation did not complete',
                                    phase=role, payload=result.payload)
        return dict(result.payload)

    def reserve_repair(self):
        self.attempt += 1
        self.event('author', 'repair_reserved')  # Must commit atomically before another paid call.

    def checkpoint(self, candidate, validation, review=None):
        self.event('author', 'candidate_checkpoint', checkpoint={
            'candidate': candidate, 'validation': validation, 'review': review,
            'question_revision_id': self.slot['question_revision_id']})


def public_leaf_skeleton(slot, local_id, material_group_id=None):
    kind = slot['kind']
    selection = kind in {'single_choice', 'multiple_choice', 'true_false'}
    question = {'local_id': local_id, 'kind': kind, 'prompt': [{'type': 'text', 'text': '小题题干'}],
        'options': [{'id': value, 'content': [{'type': 'text', 'text': '选项'}]} for value in
                    (['opt_a', 'opt_b'] if kind == 'true_false' else ['opt_a', 'opt_b', 'opt_c', 'opt_d'])] if selection else [],
        'score_x100': slot['score_x100'], 'material_ids': [material_group_id] if material_group_id else [],
        'children': [], 'answer_space_lines': slot.get('answer_space_lines', 2)}
    for key in ('section_id', 'section_title', 'section_order', 'order', 'template_slot_id'):
        if slot.get(key) is not None:
            question[key] = slot[key]
    if material_group_id:
        question['material_group_id'] = material_group_id
    return question


def _leaf_skeleton(spec, slot, local_id, material_group_id=None):
    question = public_leaf_skeleton(slot, local_id, material_group_id)
    kind = slot['kind']
    selection = kind in {'single_choice', 'multiple_choice', 'true_false'}
    answer = {'local_question_id': local_id, 'answer_kind': 'selection' if selection else 'free_text',
        'correct_option_ids': [], 'accepted_answers': [], 'solution': [{'type': 'text', 'text': '简洁可核验解析'}],
        'scoring_mode': 'exclusive' if selection else 'additive',
        'partial_score_x100': spec.get('multiple_choice_partial_score_x100', 0) if kind == 'multiple_choice' else 0,
        'rubric': [] if selection else [{'id': 'r1', 'description': '采分点', 'score_x100': slot['score_x100'], 'acceptable_variants': []}]}
    return question, answer


def final_group_design(slot):
    if slot.get('kind') == 'material_group' and slot.get('design_brief') and slot.get('knowledge_ids'):
        slot = deepcopy(slot)
        for child in slot['child_slots']:
            child.update(knowledge_ids=list(slot['knowledge_ids']), target_topic=slot['target_topic'])
    return slot


def author_input(spec, slot, local_id):
    slot = final_group_design(slot)
    if slot['kind'] == 'material_group':
        group_id = slot['material_group_id']
        children, answers = [], []
        for index, child in enumerate(slot['child_slots'], 1):
            child_id = f'{local_id}.{index}'
            question, answer = _leaf_skeleton(spec, child, child_id, group_id)
            children.append(question)
            answers.append(answer)
        from .listening_policy import requires_listening_script
        listening_group = (requires_listening_script(slot)
            or any(requires_listening_script(child) for child in slot.get('child_slots', [])))
        material_instruction = ('教师听力朗读稿仅写入private.listening_script（结构化ListeningScriptV1，见listening_script_policy）；'
            'public共享材料只保留“听后完成下列题目”等作答指令，不得放入朗读稿、对话或故事正文。'
            if listening_group else
            '引用教师 allowed_works 中的真实古诗文原文，注明作品；重新设计设问与答案，不得仿写替代原文。'
            if (slot.get('chinese_binding') or {}).get('kind') == 'poetry'
            else '引用所选年级和教材适用的真实古诗文原文，注明作品，并重新设计设问；需教师复核篇目。'
            if not (spec.get('chinese_config') or {}).get('poetry_list') and
               any(word in slot.get('section_title', '') for word in ('古诗', '诗词', '文言', '默写'))
            else '请创作全新共享材料，不能复用参考卷原文。')
        question = {'local_id': local_id, 'kind': 'material_group',
            'prompt': [{'type': 'text', 'text': material_instruction}],
            'options': [], 'score_x100': 0, 'material_ids': [group_id], 'children': children,
            'answer_space_lines': slot.get('answer_space_lines', 2),
            'section_id': slot['section_id'], 'section_title': slot['section_title'],
            'section_order': slot['section_order'], 'order': slot['order'],
            'template_slot_id': slot['template_slot_id'], 'material_group_id': group_id}
        # listening_script is omitted from the skeleton: it is a structured object
        # required only for listening slots, and the policy text tells the model to add it.
        private = {'answers': answers}
        skeleton = {'public': question, 'private': private}
        from .listening_example import listening_example as build_listening_example
        listening_example = build_listening_example(spec) if listening_group else None
    else:
        question, answer = _leaf_skeleton(spec, slot, local_id)
        private = {'answers': [answer]}
        skeleton = {'public': question, 'private': private}
        listening_example = None
    return {'stage': spec['stage'], 'subject': spec['subject_label'], 'spec': spec, 'slot': slot,
            **({'material_group_policy': '组级最终design_brief和knowledge_ids决定全部子题考查内容，child_slots保留编号、题型与分值，不能用旧轮换考点替代组设计。'
                '若要求文言对比，必须有需结合两篇才能作答的比较设问；翻译题只翻译该组指定文言材料。'
                '若设断句题，待断句目标在所有public共享材料和题干中均须无标点，不能重复展示其带标点版本；只在private答案提供断法，设问说明断点数量。'
                '若设识记或默写填空，目标答案不得在同组共享材料或其他public题面直接给出；共享原文的对应目标须挖空，完整答案仅写private。'}
                if slot['kind'] == 'material_group' else {}),
            'teacher_requirements': spec.get('additional_prompt', ''),
            'listening_script_policy': ('听力题必须返回结构化 private.listening_script（ListeningScriptV1）：'
                '{"schema_version":1,"opening":[{"speaker":"NARRATOR","text":"…","pause_after":1}],'
                '"sections":[{"order":1,"genre":"sentence|dialogue|passage","title":"第一节","'
                '"instruction":{"speaker":"NARRATOR","text":"中文朗读指令…"},"read_count":1|2|3,'
                '"items":[{"label":"Number 1","turns":[{"speaker":"FEMALE|MALE|NARRATOR","text":"英文或中文朗读内容","pause_after":5}],"pause_after":5}]}],'
                '"closing":[{"speaker":"NARRATOR","text":"…"}]}。'
                '要求：instruction/opening/closing 用中文旁白并写明朗读遍数；对话轮流使用 FEMALE 与 MALE，单项朗读可用 FEMALE 或 MALE；'
                'read_count 按 spec.listening_config 中 sentence/dialogue/passage 的遍数填写；'
                '不得写答案、选项字母、解析、评分或“用英语回答”以外的出题说明；'
                '非听力题不返回 listening_script。朗读稿不得出现在 public 题面。'),
            'score_unit': 'score_x100为百分之一分；100=1分，200=2分。题面与文字评分说明用实际分，结构字段保留整数。',
            'local_id': local_id, 'output_skeleton': skeleton,
            **({'listening_script_example': listening_example} if listening_example else {}),
            'output_schema': json.loads((ROOT / 'contracts/candidate.schema.json').read_text()),
            'public_question_schema': json.loads((ROOT / 'contracts/public-question.schema.json').read_text())}
