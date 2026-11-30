"""Bridge explicit checkbox scope to the existing requirements interpretation contract."""
import json
from .sources import chunks


def selected_context(session, values, curriculum):
    selection=session['state'].get('curriculum_selection')
    supplied=values.get('curriculum_selection_hash')
    if not selection:
        if supplied: raise ValueError('教材勾选已失效，请重新选择')
        return None
    if supplied!=selection['selection_hash']: raise ValueError('教材或章节勾选已变化，请重新读取确认')
    from services.workbench.curriculum_selection import validate_saved
    validate_saved(selection,curriculum.repo)
    if values.get('material_id')!=selection['textbooks'][0]['material_id']:
        raise ValueError('考试对象教材与勾选顺序不一致')
    return selection


def selected_sources(selection):
    return chunks('curriculum-selection',json.dumps({'textbooks':selection['textbooks'],
        'instruction':'仅children中列出的已选章节属于范围；partial父单元仅提供归属，不包含未选章节。勾选与教师文字冲突时返回questions，不擅自扩大或缩小勾选范围。'},ensure_ascii=False), '教师明确勾选的教材与目录')


def qualified_title(nodes, node_id):
    node=nodes[node_id]
    if node.get('material_id'):
        return node_id
    return node['title']
