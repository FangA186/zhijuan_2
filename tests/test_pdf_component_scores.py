import pytest
from services.workbench.pdf_component_scores import source_scores,validate_score_closure
from services.exam.student_score_parts import score_parts_match
from tests.test_pdf_component_binding import fixture


def test_part_scores_require_exact_frozen_sum_and_generated_sequence():
    _,structure,_=fixture();structure['sections'][0]['questions'][0]['score_x100']=800
    row=source_scores('请分别说明理由（4分）和做法（4分）。','q',structure)
    assert row['printed_scores']['mode']=='inline_parts'
    assert score_parts_match('第一问（4分）；第二问（4分）',[400,400])
    assert not score_parts_match('合并回答（8分）',[400,400])
    assert not score_parts_match('第一问（3分）；第二问（5分）',[400,400])
    with pytest.raises(ValueError,match='MISMATCH'):source_scores('第一问（3分）、第二问（4分）','q',structure)


def test_separate_form_score_captions_cannot_lose_or_duplicate_points():
    _,structure,_=fixture();structure['sections'][0]['questions'][0]['score_x100']=300
    row=source_scores('（1分）：说明：','q',structure)
    furniture=[{'field':'score_label','proof':{'owner':'q','score_x100':200}}]
    validate_score_closure([row],furniture,structure)
    with pytest.raises(ValueError,match='CLOSURE'):validate_score_closure([row],[],structure)
    with pytest.raises(ValueError,match='CLOSURE'):validate_score_closure([row],furniture*2,structure)
