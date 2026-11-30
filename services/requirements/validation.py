"""Strict proposal checks and deterministic projection; no AI decision is approval."""
import copy
import json
from pathlib import Path
from jsonschema import Draft202012Validator
from .catalogue import resolve_scope

SCHEMA = json.loads((Path(__file__).resolve().parents[2] / 'contracts/requirements-proposal-v1.schema.json').read_text())
VALIDATOR = Draft202012Validator(SCHEMA)


class SourceStructureReview(ValueError):
    """An unknown source kind needs review, not repeated model repairs."""


def question_map(structure):
    result = {}
    def walk(items, section):
        for row in items:
            if row.get('children'): walk(row['children'], section)
            else:
                if row['id'] in result: raise ValueError('参考卷题号重复')
                result[row['id']] = row
    for section in structure.get('sections', []): walk(section['questions'], section)
    return result


def apply_adjustments(structure, adjustments, total):
    from services.workbench.structures import validate_structure
    from services.workbench.template_binding import _SUPPORTED_LEAF_KINDS
    updated = copy.deepcopy(structure)
    questions = question_map(updated)
    seen = set()
    for row in adjustments:
        identity = row['question_id']
        if identity not in questions or identity in seen: raise ValueError('调整包含无效或重复题号')
        seen.add(identity)
        if not row['reason'].strip(): raise ValueError('调整缺少原因')
        item = questions[identity]
        if row['kind'] is not None:
            if row['kind'] not in _SUPPORTED_LEAF_KINDS: raise ValueError('调整题型不受支持')
            item['kind'] = row['kind']
        if row['score_x100'] is not None: item['score_x100'] = row['score_x100']
    def score(row):
        if row.get('children'): row['score_x100'] = sum(score(child) for child in row['children'])
        value = row.get('score_x100')
        if type(value) is not int or value < 1: raise ValueError('题目分值仍待确认')
        return value
    for section in updated.get('sections', []):
        if section['questions']:
            section['score_x100'] = sum(score(row) for row in section['questions'])
        elif type(section.get('score_x100')) is not int:
            raise ValueError('空大题缺少题目或独立评分分值')
    if sum(row['score_x100'] for row in updated.get('sections', [])) != total:
        raise ValueError('调整后整卷分值与教师总分不一致')
    updated['header']['total_score_x100'] = total
    validate_structure(updated)
    from services.workbench.template_binding import project_structure
    from services.exam.template_structure import safe_template_structure
    projected, issues = project_structure(updated)
    unmapped = [issue['message'] for issue in issues if issue['code'] == 'STRUCTURE_KIND_UNMAPPED']
    if unmapped:
        raise SourceStructureReview('；'.join(unmapped) + '。请核对参考题型，或使用先初稿流程将评分后置。')
    safe_template_structure(projected)
    return updated


def validate_proposal(proposal, sources, nodes, structure, total, *, partial=False):
    errors = list(VALIDATOR.iter_errors(proposal))
    if errors:
        first = errors[0]
        path = '.'.join(map(str, first.path)) or '根对象'
        missing = [key for key in first.validator_value if key not in first.instance] if first.validator == 'required' and isinstance(first.instance, dict) else []
        detail = '缺少字段 ' + ', '.join(missing) if missing else str(first.validator)
        raise ValueError(f'需求理解结构无效：{path} {detail}')
    source_map = {row['id']: row['text'] for row in sources}
    coverage = proposal['source_coverage']
    if len(coverage) != len(source_map) or {row['source_id'] for row in coverage} != set(source_map):
        raise ValueError('要求材料覆盖不完整或重复')
    requirements = proposal['requirements']
    by_id = {row['id']: row for row in requirements}
    if len(by_id) != len(requirements) or '' in by_id: raise ValueError('要求编号重复或为空')
    qids = question_map(structure)
    for row in requirements:
        if not row['text'].strip() or not row['evidence']: raise ValueError('每条要求必须对应原文证据')
        for ref in row['evidence']:
            if ref['source_id'] not in source_map or ref['quote'] not in source_map[ref['source_id']]:
                raise ValueError('要求原文引用无效')
        if not set(row['node_ids']) <= nodes.keys(): raise ValueError('指定篇目未匹配当前教材目录')
        if not set(row['question_ids']) <= qids.keys(): raise ValueError('要求绑定无效题号')
    for row in coverage:
        if not set(row['requirement_ids']) <= by_id.keys(): raise ValueError('材料覆盖引用无效要求')
        if row['status'] == 'interpreted' and not row['requirement_ids']: raise ValueError('不能将材料标记已理解却没有要求')
        if any(not any(e['source_id'] == row['source_id'] for e in by_id[rid]['evidence']) for rid in row['requirement_ids']):
            raise ValueError('覆盖声明与要求原文不一致')
    for row in proposal['adjustments']:
        if not row['requirement_ids'] or not set(row['requirement_ids']) <= by_id.keys():
            raise ValueError('结构变更没有教师要求依据')
    questions = list(proposal['questions'])
    if any(row['status'] == 'needs_review' for row in coverage) and not questions:
        questions.append('部分材料尚需核对，请补充说明后重新理解。')
    if partial: return {'questions': questions}
    scope = resolve_scope(nodes, proposal['scope'])
    if any(node.get('material_id') for node in nodes.values()):
        selected = {key for key,node in nodes.items() if not node['children']}
        if set(scope['included_ids']) != selected:
            questions.append('AI整理范围与明确勾选的章节不一致，请先核对文字要求与勾选范围；不能只使用部分教材或擅自删选。')
    updated = apply_adjustments(structure, proposal['adjustments'], total)
    for row in requirements:
        if row['score_x100'] is not None and row['question_ids']:
            bound = question_map(updated)
            if sum(bound[q]['score_x100'] for q in set(row['question_ids'])) != row['score_x100']:
                raise ValueError('要求的score_x100必须是所绑定全部question_ids的合计分值；逐题分值要求须拆分记录或返回合计，不能将每题分值当作合计：' + row['id'])
    return {'scope': scope, 'structure': updated, 'questions': list(dict.fromkeys(questions))}
