"""Synthetic data for the dedicated, non-model workbench integration database."""
import json
import os
from pathlib import Path
from uuid import uuid4

from psycopg.conninfo import conninfo_to_dict

TARGET_DB = 'zhijuan_workbench_flow_20261012_test'


def isolated_dsn():
    dsn = os.environ['ZHIJUAN_WORKBENCH_FLOW_TEST_DSN']
    info = conninfo_to_dict(dsn)
    assert info.get('dbname') == TARGET_DB and info.get('host') in {'127.0.0.1', 'localhost'}
    assert os.environ['DATABASE_URL'] == dsn
    return dsn


def fixture(repository):
    from services.template_search.repository import TemplateRepository
    from services.workbench.template_binding import project_structure
    isolated_dsn()
    session_id = repository.create('integration-flow-' + uuid4().hex)
    template_id = str(uuid4())
    spec = json.loads(Path('tests/fixtures/dev08-chinese-spec.json').read_text())
    curriculum = json.loads(Path('tests/fixtures/dev08-template-snapshot.json').read_text())['curriculum']
    curriculum['textbook_title'] = spec['textbook']
    spec.update(title='独立会话合成验收卷', confirmed_template=None, total_score_x100=200,
                duration_minutes=20, taught_scope={'topics': ['词义辨析'], 'excluded_topics': [],
                'permitted_methods': ['阅读题目作答'], 'scope_confirmed': True})
    spec.pop('chinese_config', None)
    spec['sections'] = [{'id': 's1', 'title': '选择题', 'question_type': 'single_choice',
                         'count': 2, 'score_each_x100': 100, 'item_scores_x100': [100, 100],
                         'total_score_x100': 200, 'topics': ['词义辨析']}]
    structure = {'schema_version': 1, 'template_id': template_id, 'version': 1,
        'header': {'title': '合成参考卷', 'total_score_x100': 200, 'duration_minutes': 20,
                   'student_fields': ['姓名'], 'source_region': None},
        'layout': {'paper_size': 'A4', 'columns': 1, 'font_size_pt': 12},
        'sections': [{'id': 's1', 'title': '选择题', 'score_x100': 200, 'questions': [
            {'id': f'q{i}', 'number_label': str(i), 'kind': 'single_choice', 'score_x100': 100,
             'source_pages': [1], 'answer_space': {'lines': 1, 'height_mm': None}, 'children': []}
            for i in (1, 2)]}], 'material_groups': [], 'unresolved': []}
    projected, issues = project_structure(structure)
    snapshot = {'template_id': template_id, 'template_version': 1, 'structure_version': 1,
        'source_kind': 'upload', 'search_job_id': None,
        'target_region': spec['region'], 'source_region': None, 'curriculum': curriculum,
        'purpose': spec['purpose'], 'complete': True, 'candidate_eligible': False,
        'structure': projected, 'review_items': issues, 'parse_warnings': [], 'file_refs': [],
        'match': {'matched': [], 'mismatched': [], 'unknown': []},
        'completeness_evidence': {'source_complete': True, 'manual_check_required': False,
                                  'page_count': 1, 'missing_pages': []}}
    TemplateRepository(dsn=repository.dsn).save_version(template_id, snapshot)
    bundle = {'complete': True, 'errors': [], 'manual_check_required': False,
              'pages': [{'page_number': 1}], 'assets': []}
    with repository.psycopg.connect(repository.dsn) as conn:
        conn.execute('UPDATE workbench_sessions SET snapshot=%s::jsonb WHERE session_id=%s',
                     (json.dumps({'structure': structure}), session_id))
        asset_id = str(uuid4())
        file = {'id': asset_id, 'template_id': template_id, 'kind': 'original', 'version': 1,
                'name': 'synthetic-fixture.pdf', 'media_type': 'application/pdf', 'status': 'READY'}
        conn.execute('INSERT INTO workbench_files(file_id,session_id,kind,version,file) '
                     'VALUES (%s,%s,%s,1,%s::jsonb)', (asset_id, session_id, 'original', json.dumps(file)))
        conn.execute('INSERT INTO exam_template_document_sources(template_id,source_revision,source_bundle) '
                     'VALUES (%s,%s,%s::jsonb)', (template_id, 'synthetic-test', json.dumps(bundle)))
    return repository.get(session_id), spec, curriculum


def synthetic_candidate(local_id, exam_id, *, spec, slot, **kwargs):
    question = {'local_id': local_id, 'kind': 'single_choice',
        'prompt': [{'type': 'text', 'text': f"合成验收题 {slot['order']}，请选择适当的词语。"}],
        'options': [{'id': 'opt_a', 'content': [{'type': 'text', 'text': '甲'}]},
                    {'id': 'opt_b', 'content': [{'type': 'text', 'text': '乙'}]}],
        'score_x100': slot['score_x100'], 'material_ids': [], 'children': [],
        'answer_space_lines': 1, 'order': slot['order'], 'section_id': slot['section_id'],
        'section_title': slot.get('section_title', '选择题'), 'section_order': 1,
        'template_slot_id': slot.get('template_slot_id')}
    answer = {'local_question_id': local_id, 'answer_kind': 'selection',
        'correct_option_ids': ['opt_a'], 'accepted_answers': [],
        'solution': [{'type': 'text', 'text': 'PRIVATE_ANSWER_SENTINEL'}],
        'scoring_mode': 'exclusive', 'partial_score_x100': 0, 'rubric': []}
    return {'candidate': {'public': question, 'private': {'answers': [answer]}},
            'validation': {'overall_status': 'REVIEW', 'revision': {
                'question_revision_id': slot['question_revision_id']}}, 'usage': {}}


class SyntheticPlanner:
    def __init__(self):
        self.calls = 0

    def run_stage(self, request, emit, cancelled):
        from reference_code.adapter_contract import RunResult
        assert request.role == 'planner' and not cancelled()
        self.calls += 1
        payload = request.input_payload
        design = {'summary': '合成集成测试的完整两题规划，仅用于离线验收。', 'conflicts': [],
            'slots': [{'slot_id': slot['slot_id'], 'knowledge_ids': slot['allowed_knowledge_ids'][:1],
                       'cognitive_target': '辨析词义', 'difficulty': 'medium',
                       'design_brief': f'合成题槽{index}采用不同语境检验词义辨析能力。',
                       'rationale': '合成规格要求该项具体知识。'}
                      for index, slot in enumerate(payload['slots'], 1)]}
        emit({'event': 'hermes_run_admitted', 'run_id': 'run_synthetic_planner'})
        return RunResult('SUCCEEDED', design, (), {}, None)
