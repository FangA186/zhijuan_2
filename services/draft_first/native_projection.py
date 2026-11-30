"""Lossless public context alongside native questions; no inferred material dependencies."""
import re


def answer_lines(node):
    text = node.get('text') or ''
    lines = text.splitlines()
    rules = [line for line in lines if re.fullmatch(r'\s*[_＿─—]{3,}\s*', line)]
    return len(rules) if rules else max(1, len(lines))


def project_context(content, consumed):
    """Keep non-question nodes individually addressable for semantic binding.

    Parent/order/source_refs remain evidence for the binder; adjacency is not a
    reliable question-to-material relationship and is never manufactured here.
    """
    context, assets, nodes, unknowns = {}, {}, [], []
    for node in content['nodes']:
        if node['node_id'] in consumed:
            continue
        identifier = node['node_id']
        nodes.append({key: node.get(key) for key in ('node_id', 'kind', 'parent_id', 'order', 'source_refs')})
        if node['kind'] in {'question', 'subquestion', 'option'}:
            unknowns.append(f'{identifier}: 题目层级未投影')
        if node.get('text'):
            context[f'context/{identifier}/text'] = node['text']
        if node.get('asset'):
            assets[f'context/{identifier}/asset'] = {'type': 'asset',
                'asset_id': node['asset']['asset_id'], 'alt': node['asset'].get('alt_text') or ''}
        if node['kind'] == 'image' and not node.get('asset'):
            unknowns.append(f'{identifier}: 图片资产缺失')
    return {'public_context': context, 'public_assets': assets, 'context_nodes': nodes,
            'unknowns': unknowns}
