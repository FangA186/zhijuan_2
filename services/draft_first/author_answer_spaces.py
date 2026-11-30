"""Scope independent response checks to the student-visible content."""
from collections import defaultdict

from services.requirements.catalogue import digest
from .answer_tree import answer_nodes
from .blank_space_contract import blank_space_rows
from .legacy_response_validation import validate_authored_answer_spaces as validate_authored_answer_spaces
from .paper_delivery import has_separate_answer_sheet, delivery_mode


class AnswerabilityError(ValueError):
    def __init__(self, detail, *, guidance='未完成作答位置核对。请调整作答要求后重试。'):
        super().__init__(detail)
        self.guidance = guidance


def answerability_scope(paper, spec, *, check_authored_spaces=False):
    on_paper = not has_separate_answer_sheet(spec)
    spaces = [node for node in paper['nodes'] if node['kind'] == 'answer_space']
    owners = {node['parent_id'] for node in spaces}
    targets = [node['node_id'] for node, required in answer_nodes(paper)
               if required and (on_paper or (check_authored_spaces and node['node_id'] in owners))]
    if not targets:
        if on_paper:
            raise AnswerabilityError('当前试卷没有可作答题目',
                                     guidance='缺少可作答题目。请补全题面后重试。')
        return None
    return {'mode': delivery_mode(spec), 'question_ids': targets,
            'rendered_empty_rows': {node['node_id']: count for node in spaces
                                    if (count := blank_space_rows(node)) is not None}}


def _response_locations(paper, *, explicit_spaces_only):
    nodes = {node['node_id']: node for node in paper['nodes']}
    children = defaultdict(list)
    for node in nodes.values():
        children[node['parent_id']].append(node)

    def nearby(node_id):
        for child in children[node_id]:
            if child['kind'] not in {'question', 'subquestion', 'section'}:
                yield child['node_id']
                yield from nearby(child['node_id'])

    def locations(question_id):
        if explicit_spaces_only:
            return {node['node_id'] for node in children[question_id] if node['kind'] == 'answer_space'}
        allowed = set()
        current = question_id
        while current is not None:
            allowed.add(current)
            allowed.update(nearby(current))
            current = nodes[current]['parent_id']
        return allowed

    return locations


def validate_response_checks(paper, scope, checks, *, require_pass):
    if not isinstance(checks, list):
        raise AnswerabilityError('作答位置未取得逐题核对结果')
    expected = set(scope['question_ids'])
    locations = _response_locations(paper, explicit_spaces_only=scope['mode'] == 'separate')
    by_id = {}
    for row in checks:
        if not isinstance(row, dict):
            raise AnswerabilityError('作答位置核对结构无效')
        node_id = row.get('node_id')
        cited = row.get('location_node_ids')
        status = row.get('status')
        evidence = row.get('evidence')
        if (not isinstance(node_id, str) or node_id not in expected or node_id in by_id
                or status not in ('PASS', 'FAIL', 'REVIEW')
                or not isinstance(evidence, str) or not 1 <= len(evidence.strip()) <= 300
                or not isinstance(cited, list) or any(not isinstance(ref, str) for ref in cited)
                or len(cited) > 20 or len(cited) != len(set(cited))):
            raise AnswerabilityError('作答位置核对含无效、重复或缺证据的题目')
        if (row['status'] == 'PASS' and not cited) or not set(cited) <= locations(node_id):
            raise AnswerabilityError(f'{node_id} 作答位置未绑定当前题面或关联材料')
        by_id[node_id] = row
    missing = [node_id for node_id in scope['question_ids'] if node_id not in by_id]
    if missing:
        raise AnswerabilityError('作答位置未核对：' + '、'.join(missing))
    if require_pass:
        labels = {node['node_id']: node.get('number_label') for node in paper['nodes']}
        for node_id in scope['question_ids']:
            row = by_id[node_id]
            if row['status'] != 'PASS':
                label = ' '.join((labels.get(node_id) or node_id).split())[:32]
                raise AnswerabilityError(f'题号 {label} 的作答位置需修正：{row["evidence"]}',
                                         guidance=f'题号 {label} 的作答位置需核对。请修改后重试。')


def answerability_hash(paper, scope):
    # Score, title and revision-only changes need no repeat check.
    return digest([scope, paper['nodes'], paper.get('format'), paper.get('listening')])


def response_evidence(paper, scope, assessment, *, require_pass):
    checks = (assessment or {}).get('response_checks')
    validate_response_checks(paper, scope, checks, require_pass=require_pass)
    return {'hash': answerability_hash(paper, scope), 'checks': checks}


def verify_evidence(paper, scope, evidence):
    if not evidence or evidence.get('hash') != answerability_hash(paper, scope):
        guidance = '当前题面的作答位置待核对，请先运行质量检查。'
        raise AnswerabilityError(guidance, guidance=guidance)
    validate_response_checks(paper, scope, evidence['checks'], require_pass=True)
