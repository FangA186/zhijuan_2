import pytest
from services.material_understanding.difficulty import explicit_legacy_distribution
from services.material_understanding.runtime import validate
from services.material_understanding.sources import epoch, projection
from tests.test_material_understanding_runtime import payload


def test_structured_ratio_round_trips_and_invalid_total_fails():
    result = payload()
    parts = {'basic': 65, 'medium': 15, 'advanced': 20}
    result['values'].update(difficulty_level='custom', difficulty_distribution=parts)
    assert validate(result, {'sources': [{'source_id': 'one'}]})['values']['difficulty_distribution'] == parts
    parts['medium'] = 14
    with pytest.raises(ValueError):
        validate(result, {'sources': [{'source_id': 'one'}]})


def test_completed_legacy_ratio_is_projected_without_mutating_record():
    value = {'content_requirements': '难度比例为 6:3:1'}
    session = {'state': {}, 'messages': [{'id': 'm', 'role': 'user', 'text': '试卷难度 ６：３：１。'}]}
    session['state']['material_understanding'] = dict(status='COMPLETED', input_epoch=epoch(session), values=value)
    assert projection(session)['values']['difficulty_distribution'] == {'basic': 60, 'medium': 30, 'advanced': 10}
    assert 'difficulty_distribution' not in value
    session['messages'][0]['text'] = '试卷难度4:3:3'
    assert projection(session)['stale']
    assert 'difficulty_distribution' not in projection(session)['values']


@pytest.mark.parametrize('instruction', ['分值比例6:3:1', '难度比例不要6:3:1', '难度6:3:1，难度改为3:4:3', '难度比例0:0:0'])
def test_ambiguous_or_missing_teacher_request_stays_empty(instruction):
    assert explicit_legacy_distribution([{'role':'user','text':instruction}], '旧摘要 6:3:1') is None
