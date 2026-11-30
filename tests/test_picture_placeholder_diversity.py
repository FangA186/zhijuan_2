"""Blank answer markers are not identical picture questions; real duplicates still fail."""
from unittest.mock import patch
from services.validators.diversity import same_paper_check


def question(id,asset,text='____ ____'):
    return {'local_id':id,'prompt':[{'type':'asset','asset_id':asset,'alt':'图'},{'type':'text','text':text}]}


def test_different_trusted_pictures_require_review_not_false_text_duplicate():
    with patch('services.diagram_assets.diagram_asset_matches',return_value=True):
        assert same_paper_check(question('q2','b'),[question('q1','a')])[0]=='REVIEW'
        assert same_paper_check(question('q2','a'),[question('q1','a')])[0]=='FAIL'


def test_untrusted_assets_and_identical_substantive_stems_still_fail():
    with patch('services.diagram_assets.diagram_asset_matches',return_value=False):
        assert same_paper_check(question('q2','b'),[question('q1','a')])[0]=='FAIL'
    with patch('services.diagram_assets.diagram_asset_matches',return_value=True):
        assert same_paper_check(question('q2','b','求三角形面积'),[question('q1','a','求三角形面积')])[0]=='FAIL'


def test_partial_failure_recovery_requires_settled_original_run():
    from tests.test_student_result_recovery import fixture
    from services.api.student_recovery_guard import assert_completed_student_run
    import pytest
    job=fixture();job['status']='PARTIAL_FAILED';job['slots'][0].update(status='FAIL',failure={'phase':'author','code':'GENERATION_ERROR'})
    assert assert_completed_student_run(job,'s1','run_original')['slot_id']=='s1'
    with pytest.raises(RuntimeError):assert_completed_student_run(job,'s1','run_unknown')
    job['slots'].append({'slot_id':'s2','status':'AUTHORING'})
    with pytest.raises(RuntimeError):assert_completed_student_run(job,'s1','run_original')
