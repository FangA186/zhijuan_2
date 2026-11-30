from services.workbench.native_form_prelude import identify_form_prelude,form_public_value


def test_fields_are_exact_blank_metadata_not_names():
    structure={'header':{'student_fields':['学校','姓名']}}
    proof=identify_form_prelude('学校：____　姓名：____',structure)
    assert proof[0]=='context/student_field_line'
    assert form_public_value({'selector':proof[0],**proof[1]}, {})=='学校：____　姓名：____'
    assert identify_form_prelude('学校：____　姓名：张三',structure) is None
    assert identify_form_prelude('学校：____　姓名：____ 答案',structure) is None


def test_spaced_title_and_metrics_must_match_frozen_header():
    s={'header':{'title':'初二数学试卷','duration_minutes':120,'total_score_x100':12000}}
    assert identify_form_prelude('初 二 数 学 试 卷',s)[0]=='context/title'
    assert identify_form_prelude('2024版人教版 · 八年级上册第13—15章　考试120分钟　满分120分',s)[0]=='context/course_metrics'
    assert identify_form_prelude('2024版人教版 · 八年级上册第13—15章　考试60分钟　满分120分',s) is None
