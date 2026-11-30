"""First-slice capability boundary: explicit unsupported reasons instead of silent rebuild."""
from .errors import InplaceUnsupported
from .inventory import block_lookup

ALLOWED_NODE_KINDS = {'section', 'question', 'subquestion', 'option', 'answer_space', 'image'}


def assert_supported_source(index, content, spans):
    reasons = []
    package = index['package']
    if package.get('sections', 1) > 1:
        reasons.append({'block_id': 'sections', 'reason': '源卷含多个分节，首版不支持跨分节原位替换'})
    if package.get('textboxes'):
        reasons.append({'block_id': 'document', 'reason': '源卷含文本框，所有权无法确定'})
    if package.get('comments'):
        reasons.append({'block_id': 'document', 'reason': '源卷含批注，学生文件不能保留未审查内容'})
    if package.get('tracked_changes'):
        reasons.append({'block_id': 'document', 'reason': '源卷含修订标记，无法确认可见内容归属'})
    blocks = block_lookup(index)
    for section in spans['sections']:
        for question in section['questions']:
            broken = [block_id for block_id in question['block_ids']
                      if blocks[block_id]['has_section_break']]
            if broken:
                reasons.append({'block_id': broken[0],
                                'reason': '旧题范围含分节符，首版不能安全迁移分节属性'})
    unexpected = sorted({node['kind'] for node in content['nodes']} - ALLOWED_NODE_KINDS)
    if unexpected:
        reasons.append({'block_id': '-', 'reason': '当前内容含未支持节点类型：' + ','.join(unexpected)})
    for node in content['nodes']:
        if node['kind'] == 'shared_material':
            reasons.append({'block_id': node['node_id'], 'reason': '共享材料题组需要整组替换，首版未支持'})
        allowed_children = {'option', 'answer_space', 'subquestion', 'image'} if node['kind'] == 'question' else {'option', 'answer_space', 'image'}
        if node['kind'] in {'question', 'subquestion'} and any(child['kind'] not in allowed_children
                                              for child in content['nodes']
                                              if child['parent_id'] == node['node_id']):
            reasons.append({'block_id': node['node_id'], 'reason': '题干下含未支持子节点'})
    ranges = {block_id for section in spans['sections'] for question in section['questions']
              for block_id in question['block_ids']}
    frame_objects = [block_id for block_id, element in index['elements']['blocks'].items()
                     if any(node.tag.rsplit('}', 1)[-1] in {'object', 'OLEObject', 'drawing', 'blip'}
                            for node in element.iter()) and block_id not in ranges]
    if frame_objects:
        reasons.append({'block_id': frame_objects[0], 'reason': '保留区含未分类图形或嵌入对象'})
    if reasons:
        raise InplaceUnsupported(reasons)
