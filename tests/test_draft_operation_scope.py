from services.draft_first.operation_scope import freeze_operation_scope


def test_whole_paper_is_frozen_without_mutating_original_request():
    request = {'intent': 'MODIFY', 'target_node_ids': [], 'base_content_revision': 4}
    document = {'nodes': [{'node_id': 'q1'}, {'node_id': 'q2'}]}
    frozen = freeze_operation_scope(request, document)
    document['nodes'].append({'node_id': 'q3'})
    assert frozen['target_node_ids'] == ['q1', 'q2']
    assert request['target_node_ids'] == []
    assert frozen['base_content_revision'] == 4


def test_selected_scope_and_read_only_intents_are_not_expanded():
    document = {'nodes': [{'node_id': 'q1'}, {'node_id': 'q2'}]}
    for intent, selected in [('MODIFY', ['q2']), ('ASK', []), ('SCORING', [])]:
        request = {'intent': intent, 'target_node_ids': selected}
        assert freeze_operation_scope(request, document) == request
