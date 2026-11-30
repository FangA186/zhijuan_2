"""Real-model small multi-textbook draft + post-scoring smoke (user-authorized).

Produces no private answers and writes only public/teacher evidence; secrets and
raw reasoning are never written. Run from repo root.
"""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from services.draft_first.runtime import DraftRuntime, next_request  # noqa: E402
from services.draft_first.validation import validate_paper, normalize_paper  # noqa: E402
from services.draft_first.scoring import apply_scoring_plan, calculate_scores  # noqa: E402
from services.draft_first.document import node_map  # noqa: E402

OUT = ROOT / "acceptance-runs" / "draft-first-20261030"


def chunks(source_id, text, origin):
    return [{'id': f'{source_id}:0', 'origin': origin, 'start': 0, 'text': text, 'source_hash': 'live'}]


def build_frozen():
    spec = {
        'schema_version': 1, 'exam_id': 'live-smoke', 'mode': 'draft_first_v1',
        'revision': 1, 'title': '七年级语文·多教材小卷', 'region': '北京市',
        'duration_minutes': 60, 'purpose': 'practice', 'curriculum_selection': {
            'selection_hash': 'live', 'textbooks': [
                {'material_id': 'b1', 'title': '统编版语文七年级上册', 'node_ids': ['b1:u1', 'b1:u2']},
                {'material_id': 'b2', 'title': '统编版语文七年级下册', 'node_ids': ['b2:u1']}],
            'allowed_leaf_ids': ['b1:u1', 'b1:u2', 'b2:u1']},
        'requirements_revision': 1, 'scope_confirmed': True,
        'content_outline': {'reference_template_id': None, 'section_count': 3},
        'scoring_intent': {'target_total_score_x100': None, 'deferred_issues': []},
        'layout_preferences': {'source': 'standard_draft_v1', 'paper_size': 'A4', 'columns': 1},
        'created_at': datetime.now(timezone.utc).isoformat(),
    }
    catalogue = {
        'b1:u1': {'id': 'b1:u1', 'title': '上册第一单元', 'parents': [], 'children': []},
        'b1:u2': {'id': 'b1:u2', 'title': '上册第二单元', 'parents': [], 'children': []},
        'b2:u1': {'id': 'b2:u1', 'title': '下册第一单元', 'parents': [], 'children': []},
    }
    teacher = ('范围：两本教材已勾选目录。基础积累两篇现代文阅读，一篇文言文阅读。'
               '命题要求：控制题量，约5道题，含一道独立书写评分题。'
               '原卷评分事实：三大题分值26分、30分、42分，另有独立书写评价2分，全卷共100分；请保留该评分证据，不在初稿造分。')
    sources = chunks('teacher', teacher, '教师原话')
    sources += chunks('selection', json.dumps(spec['curriculum_selection'], ensure_ascii=False), '教材勾选')
    reference_structure = {
        'schema_version': 1, 'template_id': 'live', 'version': 1,
        'header': {'title': '七年级语文小卷', 'total_score_x100': 10000, 'duration_minutes': 60},
        'layout': {'paper_size': 'A4', 'columns': 1, 'font_size_pt': 12},
        'sections': [
            {'id': 's1', 'title': '基础积累', 'score_x100': 2600, 'questions': []},
            {'id': 's2', 'title': '现代文阅读', 'score_x100': 3000, 'questions': []},
            {'id': 's3', 'title': '文言文阅读', 'score_x100': 4200, 'questions': []},
            {'id': 's4', 'title': '书写评价', 'score_x100': 200, 'questions': []},
        ], 'material_groups': [], 'unresolved': [],
    }
    frozen = {'spec': spec, 'values': {}, 'sources': sources, 'source_state': {},
              'catalogue': catalogue, 'structure': reference_structure, 'vision': [],
              'epoch': 'live', 'material': {'id': 'b1', 'title': '统编版语文七年级上册'}}
    frozen['input_hash'] = 'live'
    return frozen


def run(agent, job, role, payload):
    request = next_request(job, role, payload)
    job['active_request'] = request
    events = []
    result = agent.run(job, None, None, lambda e: events.append(e.get('event')), lambda: False)
    return result, request, events


def main():
    agent = DraftRuntime()
    frozen = build_frozen()
    gen_job = {'job_id': 'live-draft-001', 'input': frozen, 'attempts': [], 'usage': {},
               'candidate': None, 'validation_error': None, 'seen_candidates': [], 'repair_stalls': 0}
    payload = {'phase': 'draft_first_content', 'spec': frozen['spec'], 'sources': frozen['sources'],
               'catalogue': list(frozen['catalogue'].values()), 'reference_structure': frozen['structure']}
    result, request, events = run(agent, gen_job, 'draft_author', payload)
    if result.status != 'SUCCEEDED' or not isinstance(result.payload, dict):
        print('DRAFT_FAILED', result.status, result.error_code)
        sys.exit(2)
    paper = validate_paper({**normalize_paper(result.payload['paper']), 'revision': 1})
    nodes = node_map(paper)
    print('DRAFT_OK', paper['status'], 'nodes=', len(paper['nodes']),
          'questions=', sum(1 for n in paper['nodes'] if n['kind'] == 'question'), 'tokens=', result.usage)
    (OUT / 'live-paper.json').write_text(json.dumps(paper, ensure_ascii=False, indent=2))

    scoring_intent = result.payload.get('scoring_intent') or {}
    op_job = {'job_id': 'live-scoring-001', 'input': {'request': {'intent': 'SCORING'}, 'document': paper,
        'scoring': None, 'spec': frozen['spec'], 'sources': frozen['sources']},
        'attempts': [], 'usage': {}, 'candidate': None, 'validation_error': None,
        'seen_candidates': [], 'repair_stalls': 0}
    scoring_payload = {'phase': 'scoring', 'request': {'intent': 'SCORING'}, 'document': paper,
                       'scoring': None, 'spec': frozen['spec'], 'sources': frozen['sources']}
    score_result, score_request, score_events = run(agent, op_job, 'scoring_planner', scoring_payload)
    if score_result.status != 'SUCCEEDED' or not isinstance(score_result.payload, dict):
        print('SCORING_FAILED', score_result.status, score_result.error_code)
        sys.exit(3)
    plan = apply_scoring_plan(paper, score_result.payload, None)
    totals = calculate_scores(plan)
    print('SCORING_OK', 'revision=', plan['revision'], 'maximum=', totals['maximum_x100'],
          'unknown=', totals['unknown_item_ids'], 'tokens=', score_result.usage)

    # Second pass: the two modern-reading questions were left UNRESOLVED because the
    # 30-point total under-determines their split. The teacher refines it in dialogue.
    refine_request = {'intent': 'SCORING',
                      'instruction': '把30分均分给两道现代文阅读题（各15分），其余保持原方案。'}
    refine_job = {'job_id': 'live-scoring-002',
                  'input': {'request': refine_request, 'document': paper, 'scoring': plan,
                            'spec': frozen['spec'], 'sources': frozen['sources']},
                  'attempts': [], 'usage': {}, 'candidate': None, 'validation_error': None,
                  'seen_candidates': [], 'repair_stalls': 0}
    refine_payload = {'phase': 'scoring', 'request': refine_request, 'document': paper,
                      'scoring': plan, 'spec': frozen['spec'], 'sources': frozen['sources']}
    refine_result, _, refine_events = run(agent, refine_job, 'scoring_planner', refine_payload)
    if refine_result.status != 'SUCCEEDED' or not isinstance(refine_result.payload, dict):
        print('REFINE_FAILED', refine_result.status, refine_result.error_code)
        sys.exit(4)
    refined = apply_scoring_plan(paper, refine_result.payload, plan)
    refined_totals = calculate_scores(refined)
    print('REFINE_OK', 'revision=', refined['revision'], 'maximum=', refined_totals['maximum_x100'],
          'unknown=', refined_totals['unknown_item_ids'], 'tokens=', refine_result.usage)
    (OUT / 'live-plan.json').write_text(json.dumps(refined, ensure_ascii=False, indent=2))
    evidence = {
        'roles': ['draft_author', 'scoring_planner'],
        'draft': {'status': paper['status'], 'node_count': len(paper['nodes']),
                  'question_count': sum(1 for n in paper['nodes'] if n['kind'] == 'question'),
                  'usage': dict(result.usage), 'events': events},
        'scoring': {'status': plan['status'], 'revision': plan['revision'],
                    'maximum_x100': totals['maximum_x100'], 'regular_x100': totals['regular_x100'],
                    'bonus_x100': totals['bonus_x100'], 'unknown_item_ids': totals['unknown_item_ids'],
                    'target_difference_x100': totals.get('target_difference_x100'),
                    'usage': dict(score_result.usage), 'events': score_events},
        'scoring_refinement': {'status': refined['status'], 'revision': refined['revision'],
                    'maximum_x100': refined_totals['maximum_x100'],
                    'regular_x100': refined_totals['regular_x100'], 'bonus_x100': refined_totals['bonus_x100'],
                    'unknown_item_ids': refined_totals['unknown_item_ids'],
                    'target_difference_x100': refined_totals.get('target_difference_x100'),
                    'usage': dict(refine_result.usage), 'events': refine_events},
        'scoring_intent': scoring_intent,
    }
    (OUT / 'live-evidence.json').write_text(json.dumps(evidence, ensure_ascii=False, indent=2))
    print('EVIDENCE_WRITTEN', OUT / 'live-evidence.json')


if __name__ == '__main__':
    main()
