"""Freeze the editor's whole-paper selection against the admitted revision."""
from copy import deepcopy


def freeze_operation_scope(request, document):
    frozen = deepcopy(request)
    if frozen['intent'] == 'MODIFY' and not frozen['target_node_ids']:
        frozen['target_node_ids'] = [node['node_id'] for node in document['nodes']]
    return frozen
