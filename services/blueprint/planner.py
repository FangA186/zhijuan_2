"""Planner contract and deterministic binding to teacher-owned slot structure."""
import copy
import hashlib
import json
from collections import Counter
from pathlib import Path

from jsonschema import Draft202012Validator
from .topic_scope import GENERIC_TOPICS, AUXILIARY, CHAPTER

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = json.loads((ROOT / 'contracts/blueprint-design.schema.json').read_text())
VALIDATOR = Draft202012Validator(SCHEMA)


def allowed_knowledge_ids(spec, slot):
    if slot.get('requirements_scope') is not None:
        return set(slot['requirements_scope']) - set(spec['taught_scope']['excluded_topics'])
    section = next(item for item in spec['sections'] if item['id'] == slot['section_id'])
    excluded = set(spec['taught_scope']['excluded_topics'])
    allowed = set(section['topics']) - excluded
    language = spec.get('subject_code', '').lower()
    chinese = '语文' in spec.get('subject_label', '') or language in {'chinese', 'zh'}
    english = '英语' in spec.get('subject_label', '') or language in {'english', 'en'}
    if not allowed and (chinese or english):
        allowed = set(slot.get('knowledge_ids', [])) - excluded
    return allowed


def planning_input(spec, skeleton):
    fields = ('slot_id', 'section_id', 'section_title', 'section_order', 'template_slot_id',
              'kind', 'score_x100', 'child_slots', 'chinese_binding', 'native_content_requirements', 'teacher_requirement_bindings')
    parent_ids = [slot['slot_id'] for slot in skeleton['slots']]
    output_schema = copy.deepcopy(SCHEMA)
    output_schema['properties']['template_completion']['maxItems'] = 0
    output_slots = output_schema['properties']['slots']
    output_slots.update(minItems=len(parent_ids), maxItems=len(parent_ids))
    output_slots['items']['properties']['slot_id']['enum'] = parent_ids.copy()
    return {'phase': 'blueprint_design', 'confirmed_requirements': skeleton.get('requirements_context'), 'spec': spec, 'difficulty_quotas': skeleton['difficulty_distribution'],
            'teacher_requirements': spec.get('additional_prompt', ''),
            'expected_top_level_slot_ids': parent_ids,
            'counting_policy': {
                'score_unit': 'score_x100为百分之一分：100=1分，200=2分；summary/rationale提到分值时除以100，结构字段保持整数。',
                'difficulty_quotas_unit': 'top_level_slot_count',
                'spec_difficulty_distribution_unit': 'percentage',
                'top_level_slot_count': len(skeleton['slots']),
                'leaf_question_count': sum(len(s.get('child_slots') or []) or 1 for s in skeleton['slots']),
                'material_group_rule': '每个材料组只输出一个顶层槽位设计及难度，子题保留在组内并继承该难度，不重复计入配额。',
                'scope_rule': '多教材时allowed_knowledge_ids是带教材身份的目录ID，标题与教材归属从spec.curriculum_selection.catalogue查找。每本所选教材至少在一个槽位覆盖；允许跨教材综合，但单题分值只计一次。父级partial仅是上下文，不得扩展到未选兄弟节点。allowed_knowledge_ids是后端从教师批准范围解析的允许集合；标题前导数字是课文编号，不是单元号。单一允许作品可用不同设问覆盖多个槽位；不得扩充允许考点。',
                'section_content_rule': '参考卷栏目名称不额外授权范围。保留大题数量、编号、顺序、题型和分值，考查内容按教师要求及allowed_knowledge_ids调整，在design_brief/rationale说明；不能仅因栏目名称写名著阅读就要求范围外名著。教师明确且互斥的内容要求仍须列conflicts。',
                'byline_rule': '出卷人/审核人姓名及调换属于排版署名；未提供姓名时在summary注明待补，不编造姓名，不列入conflicts阻断学科题目规划。',
                'source_rule': '已确认模板的unknown来源属性是待人工核对信息，不能冒称匹配；它本身不阻断结构规划。实际不可能满足的约束才列入conflicts。',
            },
            'template_policy': (skeleton.get('template_snapshot') or {}).get('template_policy'),
            'slots': [{**{k: s[k] for k in fields if k in s},
                       'allowed_knowledge_ids': sorted(allowed_knowledge_ids(spec, s))}
                      for s in skeleton['slots']], 'output_schema': output_schema,
            'instruction': '当前是blueprint_design正常蓝图设计，不是模板字段补齐；题型与分值已冻结，无需fields_to_complete。'
                '按expected_top_level_slot_ids逐项输出slots，template_completion返回空数组。'
                '有teacher_requirement_bindings时，每个槽位requirement_ids完整列出这些ID，并按绑定要求设计，不得替换教师意图。'
                '设计整卷，不生成题目答案。允许多考点综合；保持所有槽位编号、题型、分值及难度配额。'
                'section 的 score_each_x100 只是默认值；item_scores_x100 存在时逐题分值以它为准，'
                '不得把两者不一致列为 conflicts，槽位分值必须逐项对应 item_scores_x100。'}


def bind_design(skeleton, design, provenance):
    errors = list(VALIDATOR.iter_errors(design))
    if errors:
        raise ValueError('规划输出格式错误：' + errors[0].message[:240])
    if design.get('template_completion'):
        raise ValueError('已冻结蓝图设计不得再次修改模板结构')
    if design['conflicts']:
        raise ValueError('规划约束冲突：' + '；'.join(design['conflicts'])[:1000])
    slots = design['slots']
    expected = {s['slot_id']: s for s in skeleton['slots']}
    if len(slots) != len(expected) or {s['slot_id'] for s in slots} != set(expected):
        raise ValueError('规划题槽缺失、重复或新增')
    spec = skeleton['canonical_spec']
    if Counter(s['difficulty'] for s in slots) != Counter(skeleton['difficulty_distribution']):
        raise ValueError('规划难度题数不符合教师配置')
    briefs = set()
    result = copy.deepcopy(skeleton)
    private_requirements = result.pop('requirements_context', None)
    if private_requirements:
        result['requirements_confirmation_id'] = private_requirements['job_id']
        result['requirements_confirmation_hash'] = private_requirements['proposal_hash']
    chosen = {s['slot_id']: s for s in slots}
    for slot in result['slots']:
        item = chosen[slot['slot_id']]
        allowed = allowed_knowledge_ids(spec, slot)
        topics = item['knowledge_ids']
        catalogue = (spec.get('curriculum_selection') or {}).get('catalogue', {})
        labels = [catalogue[t]['title'].strip() if t in catalogue else t for t in topics]
        if not set(topics) <= allowed or set(labels) & GENERIC_TOPICS:
            raise ValueError(f"{slot['slot_id']} 的考点不在该题型批准范围内")
        if any(CHAPTER.match(t) or AUXILIARY.search(t) or t.startswith(('探究与发现', '数学建模 ')) for t in labels):
            raise ValueError(f"{slot['slot_id']} 应使用具体考点，不能直接以教材栏目为考点")
        brief = ''.join(item['design_brief'].split())
        if brief in briefs:
            raise ValueError('规划中存在重复的题目设计任务')
        briefs.add(brief)
        slot.update(target_topic='、'.join(topics), knowledge_ids=topics,
                    objective=item['cognitive_target'], cognitive_target=item['cognitive_target'],
                    estimated_difficulty=item['difficulty'], design_brief=item['design_brief'],
                    planning_rationale=item['rationale'])
        for child in slot.get('child_slots', []):
            child['estimated_difficulty'] = item['difficulty']
        slot['constraints'] = [*slot.get('constraints', []), *spec['taught_scope']['permitted_methods'],
            *[f'排除：{t}' for t in spec['taught_scope']['excluded_topics']],
            '按 knowledge_ids 与 design_brief 命题，综合考查不越出已确认范围。']
        binding = slot.get('chinese_binding') or {}
        if binding.get('kind') == 'poetry':
            slot['constraints'].append('古诗文题槽只绑定 chinese_binding.allowed_works，不得使用参考卷篇目替换。')
        if binding.get('kind') == 'essay':
            slot['constraints'].append('作文题槽只按 chinese_binding 教师要求生成。')
    result.update(planning_summary=design['summary'], planning_source='hermes_planner', planner=provenance)
    fields = {'exam_id': result['exam_id'], 'spec_revision': result['spec_revision'],
              'plan_revision': result['plan_revision'], 'spec': spec, 'slots': result['slots']}
    if result.get('template_snapshot'):
        fields['template_snapshot'] = result['template_snapshot']
    result['plan_hash'] = hashlib.sha256(json.dumps(fields, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    return result
