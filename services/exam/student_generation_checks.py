"""Trusted public-only checks; answer correctness remains explicitly unexecuted."""
import hashlib
import json

from services.diagram_assets import diagram_asset_matches
from services.agent_runtime.validation.schema_validator import validate_student_candidate
from services.validators.material_groups import matches_frozen_group
from services.validators.originality import check_originality
from services.validators.diversity import same_paper_check
from .english_constraints import english_scope_check

CHECKER = 'student-draft-deterministic'
CHECKER_VERSION = '4'


def validate_student(candidate, slot, spec, local_id, previous=(), references=(), error=None):
    revision = {key: slot.get(key, spec.get(key)) for key in
                ('spec_revision', 'plan_revision', 'question_revision_id')}
    bound = {'candidate': candidate, 'slot': slot, 'spec': spec, 'previous': previous,
             'references': references, 'checker_id': CHECKER, 'checker_version': CHECKER_VERSION}
    content_hash = hashlib.sha256(json.dumps(bound, ensure_ascii=False, sort_keys=True,
                                           default=str).encode()).hexdigest()
    checks = []
    def check(code, status, detail):
        checks.append({'rule_id': code, 'check_code': code, 'name': code, 'status': status,
                       'category': 'deterministic', 'severity': 'major' if status == 'FAIL' else 'info',
                       'manual_allowed': status == 'REVIEW', 'evidence_summary': detail,
                       'checker_id': CHECKER, 'checker_version': CHECKER_VERSION,
                       'evidence_type': 'deterministic', 'content_hash': content_hash})
    try:
        validate_student_candidate(candidate)
    except ValueError:
        error = error or 'Public-only schema invalid'
    check('STRUCTURE', 'FAIL' if error else 'PASS', error or 'Exact public-only schema checked')
    if not error:
        public = candidate['public']
        nodes = []
        def walk(q):
            nodes.append(q)
            for child in q['children']:
                walk(child)
        walk(public)
        leaves = [q for q in nodes if q['kind'] != 'material_group']
        ids = [q['local_id'] for q in nodes]
        valid = public['local_id'] == local_id and len(ids) == len(set(ids))
        valid &= all(len(q['options']) == len({o['id'] for o in q['options']}) for q in nodes)
        check('IDENTITY', 'PASS' if valid else 'FAIL', 'Question and option IDs must be unique and match the frozen slot')
        valid = (public['kind'] == slot['kind'] and
                 sum(q['score_x100'] for q in leaves) == slot['score_x100'])
        for key in ('section_id', 'section_title', 'section_order', 'order', 'template_slot_id'):
            if key in slot:
                valid &= public.get(key) == slot[key]
        if slot.get('material_id'):
            valid &= slot['material_id'] in public['material_ids']
        if slot['kind'] == 'material_group':
            valid &= matches_frozen_group(public, slot)
        else:
            valid &= len(leaves) == 1
        check('SLOT', 'PASS' if valid else 'FAIL', 'Frozen kind, child count, scores, ordering and material bindings checked')
        from .student_meta_text import meta_text_hits
        hits = meta_text_hits(public)
        check('STUDENT_META_TEXT', 'FAIL' if hits else 'PASS',
              ('学生可见文本含命题者/答案用语，不得印在试卷上：' + json.dumps(hits, ensure_ascii=False))
              if hits else '学生可见文本未发现命题者提示或答案解析用语')
        from .student_generation_input import component_shape_matches
        from services.reference_layout.native_semantics_diagnostics import semantic_diagnostics
        semantic_errors = semantic_diagnostics(public, slot)
        check('NATIVE_COMPONENT_SHAPE', 'PASS' if component_shape_matches(public, slot) else 'FAIL',
              ('Native semantic component failures: ' + json.dumps(semantic_errors, ensure_ascii=False)
               if semantic_errors else 'Frozen native block types, option IDs and table cell selectors checked'))
        blocks = [b for q in nodes for b in q['prompt']]
        blocks += [b for q in nodes for option in q['options'] for b in option['content']]
        invalid = any(b['type'] == 'diagram' or (b['type'] == 'asset' and
                      not diagram_asset_matches(b['asset_id'], b['alt'])) for b in blocks)
        check('ASSET_INTEGRITY', 'FAIL' if invalid else 'PASS', 'Only materialized trusted public assets permitted')
        status, detail, code = check_originality(public, references, slot)
        check(code, status, detail)
        if previous:
            check('IN_PAPER_DIVERSITY', *same_paper_check(public, previous))
        english = english_scope_check(spec, candidate)
        if english:
            check('ENGLISH_VOCAB_SCOPE', *english)
        scope = spec.get('taught_scope', {})
        excluded = set(scope.get('excluded_topics', []))
        target = slot.get('target_topic')
        known = bool(target) and target not in excluded
        check('FROZEN_SCOPE', 'REVIEW' if known else 'FAIL',
              'Frozen target is not excluded; actual content coverage requires teacher review' if known
              else 'Frozen target is missing or explicitly excluded')
        binding = slot.get('chinese_binding') or {}
        if binding.get('kind') == 'poetry':
            valid = bool(binding.get('allowed_works')) and binding['allowed_works'] == (spec.get('chinese_config') or {}).get('poetry_list')
            check('CHINESE_POETRY_BINDING', 'REVIEW' if valid else 'FAIL', 'Allowed works bound; quotation accuracy requires review')
        if binding.get('kind') == 'essay':
            expected = (spec.get('chinese_config') or {}).get('writing_prompt')
            valid = bool(expected) and expected == binding.get('writing_prompt')
            check('CHINESE_ESSAY_BINDING', 'REVIEW' if valid else 'FAIL', 'Frozen writing requirement binding checked; content needs review')
        match = slot.get('template_curriculum_match') or {}
        check('SOURCE_AND_CURRICULUM', 'REVIEW',
              'Template source and curriculum are frozen upstream; applicability and factual claims require review' +
              ('; curriculum metadata present' if match else '; curriculum metadata missing'))
    for code in ('ANSWER_AND_RUBRIC', 'ANSWER_TEXT_CONSISTENCY', 'MATH_TRUTH', 'BLIND_COMPARISON', 'REVIEWER'):
        check(code, 'REVIEW', 'Student-only mode does not generate or verify answers or call solver/reviewer')
        checks[-1]['execution_status'] = 'NOT_RUN'
    record = {'item_id': local_id, 'generation_mode': 'student_only',
              'overall_status': 'FAIL' if any(c['status'] == 'FAIL' for c in checks) else 'REVIEW',
              'rule_checks': checks, 'content_hash': content_hash, 'revision': revision,
              'checker_id': CHECKER, 'checker_version': '3', 'evidence_type': 'deterministic',
              'blind_evidence': None, 'answer_verification': 'NOT_RUN'}
    record['evidence_hash'] = hashlib.sha256(json.dumps(record, sort_keys=True,
                                                     ensure_ascii=False).encode()).hexdigest()
    return record
