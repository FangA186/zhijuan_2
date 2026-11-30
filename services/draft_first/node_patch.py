"""Controlled single-question AI patching inside draft_generation."""
from copy import deepcopy
import re

from services.requirements.catalogue import digest
from .diagrams import assert_figure_references, prepare_drawings
from .document import apply_proposal
from .generation_normalization import normalize_authored_candidate
from .listening_script import listening_required, validate_listening
from .recovery_budget import max_recovery_uncached_tokens, uncached_tokens_used
from .validation import node_hashes, normalize_paper, validate_paper

_WHITELIST_PREFIXES = (
    '题面引用图片但缺少关联配图：', '选择题缺少选项：',
    '中文提示题缺少中文提示，不能改成首字母填空：', '非选择题被改为选择题：',
    '参考题号不得静默改变：', '短语题须按每空一词提供相应数量的独立空：',
    '作答空间只有名称，没有实际书写行：', '题卡合一缺少可作答位置：',
    '无需答题卡的试卷缺少可作答位置：',
)
_DISALLOWED_OPS = {'set_document_format', 'set_title', 'insert_section', 'move_node'}


def _whitelist_target(paper, issue):
    text = str(issue or '')
    tail = next((text.split(prefix, 1)[1].strip() for prefix in _WHITELIST_PREFIXES if prefix in text), '')
    if not tail:
        return None
    candidates = [n for n in paper.get('nodes', []) if n.get('kind') in {'question', 'subquestion'}]
    for node in candidates:
        if tail == node['node_id'] or tail in (node.get('source_refs') or []):
            return node
    for node in sorted(candidates, key=lambda n: len(n['node_id']), reverse=True):
        nid = node['node_id']
        if tail.startswith(nid) or re.search(rf'(?<![A-Za-z0-9_-]){re.escape(nid)}(?![A-Za-z0-9_-])', tail):
            return node
    by_label = [n for n in candidates if n.get('number_label') and n['number_label'] in tail]
    return by_label[0] if len(by_label) == 1 else None


def _descendant_ids(nodes, root_id):
    children = {}
    for node in nodes:
        children.setdefault(node.get('parent_id'), []).append(node['node_id'])
    seen, queue = {root_id}, [root_id]
    while queue:
        cur = queue.pop()
        for cid in children.get(cur, ()):
            if cid not in seen:
                seen.add(cid)
                queue.append(cid)
    return seen


def _is_descendant(nodes, node_id, root_id):
    parent = {n['node_id']: n.get('parent_id') for n in nodes}
    cur = node_id
    while cur is not None:
        if cur == root_id:
            return True
        cur = parent.get(cur)
    return False


def _normalized_base(job, candidate):
    raw, images = prepare_drawings(deepcopy(candidate))
    spec = (job.get('input') or {}).get('spec') or {}
    if spec.get('title'):
        raw['title'] = spec['title']
    structure = (job.get('input') or {}).get('structure') or {}
    has_template = bool(structure.get('sections') or (spec.get('layout_preferences') or {}).get('source'))
    raw, stripped = normalize_authored_candidate(raw, has_template=has_template)
    listening = validate_listening(candidate.get('listening'), required=listening_required(structure))
    paper = validate_paper({**normalize_paper(raw), 'revision': 1, **({'listening': listening} if listening else {})})
    return paper, images, stripped, listening


def plan_node_patch(job, candidate, issue):
    """Build a bounded single-question patch request if guards permit; else None."""
    if not isinstance(candidate, dict) or not isinstance(candidate.get('paper'), dict):
        return None
    if job.get('job_kind') != 'draft_generation' or job.get('node_patch_used'):
        return None
    cap = max_recovery_uncached_tokens()
    if cap is not None and uncached_tokens_used(job.get('usage')) >= cap:
        return None
    try:
        base_doc, _, _, _ = _normalized_base(job, candidate)
    except (ValueError, KeyError, TypeError):
        return None
    target = _whitelist_target(base_doc, issue)
    if not target:
        return None
    root_id = target['node_id']
    err_fp = digest(str(issue or ''))[:16]
    idem_key = f"{job['job_id']}:node_patch:{root_id}:{err_fp}"
    if idem_key in (job.get('seen_patch_keys') or []):
        return None
    nodes_by_id = {n['node_id']: n for n in base_doc['nodes']}
    keep_ids = _descendant_ids(base_doc['nodes'], root_id)
    subtree_ids = sorted(keep_ids)
    cur = target.get('parent_id')
    while cur is not None and cur in nodes_by_id:
        keep_ids.add(cur)
        cur = nodes_by_id[cur].get('parent_id')
    slice_doc = {'revision': base_doc['revision'], 'status': base_doc['status'], 'title': base_doc['title'],
                 'nodes': [deepcopy(n) for n in base_doc['nodes'] if n['node_id'] in keep_ids]}
    payload = {
        'phase': 'modify',
        'request': {'intent': 'MODIFY', 'base_content_revision': base_doc['revision'], 'target_node_ids': subtree_ids,
                    'instruction': f'仅针对目标节点修复以下校验问题，禁止改动其他节点：{issue}'},
        'document': slice_doc, 'root_target_id': root_id, 'allowed_target_node_ids': subtree_ids,
        'validation_issues': [str(issue)], 'idempotency_key': idem_key,
    }
    return {'root_target_id': root_id, 'subtree_ids': subtree_ids, 'validation_error': str(issue),
            'error_fingerprint': err_fp, 'idempotency_key': idem_key, 'payload': payload}


def _check_operations_scope(operations, root_id, subtree):
    if not isinstance(operations, list) or not operations:
        raise ValueError('局部补丁缺少有效写操作')
    allowed = set(subtree)
    for op in operations:
        if not isinstance(op, dict):
            raise ValueError('局部补丁操作格式无效')
        kind = op.get('op')
        if kind in _DISALLOWED_OPS:
            raise ValueError(f'局部补丁禁止整卷或跨区操作：{kind}')
        if kind == 'insert_node':
            node = op.get('node')
            if not isinstance(node, dict) or node.get('parent_id') not in allowed:
                raise ValueError('局部补丁插入位置越界')
            nid = node.get('node_id')
            if isinstance(nid, str) and nid:
                allowed.add(nid)
        else:
            nid = op.get('node_id')
            if nid not in allowed or (kind == 'delete_node' and nid == root_id):
                raise ValueError('局部补丁试图修改非目标节点')


def apply_node_patch(job, candidate, patch_info, editor_payload):
    """Apply paper_editor operations in isolation and prove non-target node hashes are unchanged."""
    if not isinstance(candidate, dict) or not isinstance(editor_payload, dict):
        raise ValueError('局部补丁载体无效')
    base_doc, images, stripped, listening = _normalized_base(job, candidate)
    root_id, subtree = patch_info['root_target_id'], set(patch_info['subtree_ids'])
    ops = editor_payload.get('operations')
    _check_operations_scope(ops, root_id, subtree)
    before_hashes = node_hashes(base_doc)
    proposal = {'intent': 'MODIFY', 'base_content_revision': base_doc['revision'], 'target_node_ids': sorted(subtree),
                'operations': ops, 'summary': editor_payload.get('summary') or '局部题目修复',
                'questions': editor_payload.get('questions') or []}
    updated = apply_proposal(deepcopy(base_doc), proposal)['document']
    after_hashes = node_hashes(updated)
    if root_id not in after_hashes:
        raise ValueError('局部补丁不得删除目标主节点')
    for nid, before in before_hashes.items():
        if nid not in subtree and after_hashes.get(nid) != before:
            raise ValueError(f'局部补丁修改了目标外节点：{nid}')
    for nid in after_hashes:
        if nid not in before_hashes and not _is_descendant(updated['nodes'], nid, root_id):
            raise ValueError(f'局部补丁新增节点脱离目标子树：{nid}')
    paper = validate_paper({**updated, 'revision': 1, **({'listening': listening} if listening else {})})
    assert_figure_references(paper)
    spec = (job.get('input') or {}).get('spec') or {}
    from .reference_contract import validate_reference_contract
    validate_reference_contract(paper, (spec.get('content_outline') or {}).get('reference_contract'))
    from .question_styles import validate_question_styles
    validate_question_styles(paper, spec.get('question_styles'))
    intent = candidate.get('scoring_intent')
    if not isinstance(intent, dict) or not isinstance(intent.get('deferred_issues'), list):
        raise ValueError('评分待办结构无效')
    remaining_assets = {(n.get('asset') or {}).get('asset_id') for n in paper['nodes'] if n.get('kind') == 'image'}
    return {'paper': paper, 'scoring_intent': intent,
            'generated_images': [img for img in images if img.get('asset_id') in remaining_assets],
            'stripped_top_notes': stripped}
