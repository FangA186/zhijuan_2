"""Semantic contracts reject source-role mistakes without contacting any model."""
from copy import deepcopy
from io import BytesIO
import unittest
from docx import Document
from services.reference_layout.native_manifest import compile_native_manifest
from services.reference_layout.native_semantics import compile_profile, question_slots_v2
from services.reference_layout.native_semantics_projection import semantic_projection
from services.reference_layout.native_semantics_public import semantic_text_matches
from services.workbench.native_requirements import content_requirements
from services.exam.student_generation_input import native_requirements


def fixture():
    doc = Document()
    doc.add_paragraph('阅读下面的原创材料。')
    doc.add_paragraph('这是仅供私有解析角色阅读的旧材料正文。')
    table = doc.add_table(rows=1, cols=2)
    table.cell(0, 0).text = '劳动项目'
    table.cell(0, 1).text = '★★★'
    doc.add_paragraph('11．运用方法理解词语。')
    doc.add_paragraph('（1）请概括材料内容。')
    raw = BytesIO(); doc.save(raw)
    child = {'id': 'q11_1', 'number_label': '（1）', 'kind': 'short_answer', 'score_x100': 100,
             'material_group_id': 'mg1'}
    structure = {'header': {'title': '测试', 'total_score_x100': 100, 'duration_minutes': 10},
        'unresolved': [], 'material_groups': [{'id': 'mg1', 'question_ids': ['q11']}],
        'sections': [{'id': 's1', 'title': '阅读', 'score_x100': 100, 'questions': [
            {'id': 'q11', 'number_label': '11', 'material_group_id': 'mg1', 'children': [child]}]}]}
    selectors = ['mg1/prompt/0', 'mg1/prompt/1', 'mg1/prompt/2', 'mg1/prompt/3',
                 'q11/prompt/0', 'q11_1/prompt/0']
    roles = ['reading_instruction', 'passage', 'table_header', 'rating', 'question_heading', 'question_stem']
    bindings = [{'paragraph_id': f'xml-p{i}', 'action': 'replace', 'selectors': [s], 'images': {}}
                for i, s in enumerate(selectors, 1)]
    entries = [{'selector': s, 'role': role, 'label_owner_id':
                'q11' if i == 4 else 'q11_1' if i == 5 else None}
               for i, (s, role) in enumerate(zip(selectors, roles))]
    manifest = compile_native_manifest(raw.getvalue(), structure, bindings)
    return raw.getvalue(), structure, manifest, entries


class SemanticV2Tests(unittest.TestCase):
    def test_material_owner_parent_heading_and_safe_capacity(self):
        raw, structure, manifest, roles = fixture()
        slots = question_slots_v2(structure)
        self.assertEqual(slots['mg1'], 'mg_s1_1')
        self.assertEqual(slots['q11'], slots['q11_1'])
        profile = compile_profile(raw, structure, manifest, roles)
        projected = semantic_projection(manifest, slots)
        self.assertEqual(projected['q11/prompt/0'], ('s1:slot:1', 'prompt/0'))
        self.assertEqual(projected['q11_1/prompt/0'], ('s1:slot:1', 'prompt/1'))
        reqs = content_requirements(manifest, slots, semantic_profile=profile)
        public = native_requirements(reqs['mg_s1_1'])
        self.assertNotIn('旧材料正文', str(public))
        self.assertNotIn('source_order', str(public))
        rating = public[-1]
        self.assertEqual(rating['table_coordinates']['column'], 1)
        self.assertTrue(semantic_text_matches('★★', rating))
        self.assertFalse(semantic_text_matches('把半句话放这里', rating))
        self.assertFalse(semantic_text_matches('★★★★★★★★', rating))

    def test_table_roles_and_material_order_are_fail_closed(self):
        raw, structure, manifest, roles = fixture()
        wrong = deepcopy(roles); wrong[2]['role'] = 'passage'
        with self.assertRaisesRegex(ValueError, 'TABLE_ROLE_REQUIRED'):
            compile_profile(raw, structure, manifest, wrong)
        wrong = deepcopy(roles); wrong[1]['role'] = 'rating'
        with self.assertRaisesRegex(ValueError, 'TABLE_CONTAINER_REQUIRED'):
            compile_profile(raw, structure, manifest, wrong)
        wrong = deepcopy(manifest)
        wrong['entries'][1]['selectors'] = ['q11/prompt/0']
        wrong['entries'][4]['selectors'] = ['mg1/prompt/1']
        roles2 = deepcopy(roles)
        roles2[4]['label_owner_id'] = None
        with self.assertRaisesRegex(ValueError, 'MATERIAL_ORDER_INVALID'):
            compile_profile(raw, structure, wrong, roles2)

    def test_duplicate_roles_and_invalid_label_rejected(self):
        raw, structure, manifest, roles = fixture()
        with self.assertRaisesRegex(ValueError, 'ROLE_DUPLICATE'):
            compile_profile(raw, structure, manifest, roles + [roles[0]])
        wrong = deepcopy(roles); wrong[4]['label_owner_id'] = 'q11_1'
        with self.assertRaisesRegex(ValueError, 'LABEL_SOURCE_MISMATCH'):
            compile_profile(raw, structure, manifest, wrong)

    def test_compile_freeze_and_scope_guard_preserve_previous_record(self):
        import hashlib
        from unittest.mock import Mock, patch
        from services.workbench.native_template_workflow import compile_proposal, freeze_native
        from services.workbench.native_semantic_compiler import compile_semantic_rebind
        from services.workbench.native_proposal import strict_proposal
        raw, structure, manifest, roles = fixture()
        structure.update(template_id='template', version=1)
        bundle = {'assets': [{'role': 'original', 'filename': 'source.docx', 'storage_key': 'source',
                             'sha256': hashlib.sha256(raw).hexdigest()}]}
        bindings = [{k: v for k, v in e.items() if k != 'node_hash'} for e in manifest['entries']]
        original = deepcopy(bindings)
        for i in range(5): original[i]['selectors'] = [f'q11/prompt/{i}']
        proposal = {'schema_version': 1, 'source_sha256': bundle['assets'][0]['sha256'],
                    'bindings': original, 'asset_semantics': {}, 'student_section_id': None}
        with patch('services.workbench.native_template_workflow.TemplateFileStore',
                   return_value=Mock(read=Mock(return_value=raw))):
            previous = compile_proposal(bundle, structure, proposal)
            snapshot = freeze_native(previous, structure, bundle)
            response = strict_proposal({**proposal, 'bindings': bindings, 'component_roles': roles})
            compiled = compile_semantic_rebind(bundle, structure, response, previous)
            new_snapshot = freeze_native(compiled, structure, bundle)
            self.assertNotIn('semantic_profile_digest', snapshot)
            self.assertIn('semantic_profile_digest', new_snapshot)
            self.assertEqual(freeze_native(previous, structure, bundle), snapshot)
            stale = deepcopy(compiled); stale['semantic_profile']['components']['mg1/prompt/1']['role'] = 'rating'
            with self.assertRaisesRegex(ValueError, 'PROFILE_CHANGED'):
                freeze_native(stale, structure, bundle)
            invalid = deepcopy(response); invalid['bindings'][1]['selectors'] = [None]
            with self.assertRaisesRegex(ValueError, 'SOURCE_ATOMS_CHANGED'):
                compile_semantic_rebind(bundle, structure, invalid, previous)
            invalid = deepcopy(response); invalid['bindings'][1]['action'] = 'exclude'
            with self.assertRaisesRegex(ValueError, 'SOURCE_ACTION_CHANGED'):
                compile_semantic_rebind(bundle, structure, invalid, previous)

    def test_projected_parent_and_material_shapes_close_bijectively(self):
        from services.exam.student_generation_skeleton import apply_shape
        from services.reference_layout.native_public import public_atoms
        from tests.test_native_public_renderer import question
        raw, structure, manifest, roles = fixture()
        slots = question_slots_v2(structure)
        profile = compile_profile(raw, structure, manifest, roles)
        reqs = content_requirements(manifest, slots, semantic_profile=profile)
        aliases = {'mg_s1_1': 'material', 's1:slot:1': 'leaf'}
        actual = set()
        for target, requirements in reqs.items():
            node = question(); node['local_id'] = aliases[target]
            apply_shape(node, {'native_content_requirements': requirements})
            actual.update(public_atoms([node]))
        expected = {aliases[target] + '/' + path for target, path in
                    semantic_projection(manifest, slots).values()}
        self.assertEqual(actual, expected)

    def test_diagnostics_explain_capacity_rating_and_number_path_without_prose(self):
        from services.reference_layout.native_semantics_diagnostics import semantic_diagnostics
        raw, structure, manifest, roles = fixture()
        slots = question_slots_v2(structure)
        profile = compile_profile(raw, structure, manifest, roles)
        reqs = content_requirements(manifest, slots, semantic_profile=profile)
        node = {'local_id': 'material', 'prompt': [{'type': 'text', 'text': '正常'}] * 3 +
                [{'type': 'text', 'text': '不允许的评级叙事句子'}], 'children': []}
        errors = semantic_diagnostics(node, {'native_content_requirements': reqs['mg_s1_1']})
        self.assertEqual({e['reason'] for e in errors},
                         {'MAX_CHARACTERS_EXCEEDED', 'RATING_SYMBOLS_REQUIRED'})
        self.assertTrue(all(e['component_path'] == 'prompt/3' and e['local_id'] == 'material'
                            and e['actual_length'] == 10 and e['limit'] == 4 for e in errors))
        self.assertNotIn('不允许', str(errors))
        leaf = {'local_id': 'leaf', 'prompt': [{'type': 'text', 'text': '12．新题'},
                {'type': 'text', 'text': '（1）新题'}], 'children': []}
        errors = semantic_diagnostics(leaf, {'native_content_requirements': reqs['s1:slot:1']})
        self.assertEqual(errors[0]['reason'], 'NUMBERING_CONFLICT')
        self.assertEqual(errors[0]['component_path'], 'prompt/0')
        self.assertEqual(semantic_diagnostics(leaf, {}), [])
        unmapped = semantic_diagnostics(leaf, {'native_content_requirements': []})
        self.assertTrue(unmapped)
        self.assertTrue(all(item['reason'] == 'UNMAPPED_COMPONENT' for item in unmapped))
        self.assertEqual(len(semantic_diagnostics(node,
            {'native_content_requirements': reqs['mg_s1_1']}, limit=1)), 1)

    def test_semantic_failure_reaches_real_student_repair_feedback(self):
        from tests.test_student_generation import PUBLIC, SPEC, SLOT, Adapter
        from services.exam.generation_context import GenerationContext
        from services.exam.student_generation import generate_student
        import json
        slot = deepcopy(SLOT)
        slot['native_content_requirements'] = [{'component_path': 'prompt/0', 'type': 'text',
            'source_container': 'inline', 'capacity_policy': 'preserve_container_no_truncation',
            'role': 'rating', 'max_characters': 4, 'table_coordinates': None, 'printed_label': None}]
        bad = {'public': deepcopy(PUBLIC)}; bad['public']['prompt'][0]['text'] = '错误评级叙事内容'
        good = deepcopy(bad); good['public']['prompt'][0]['text'] = '★★★'
        adapter = Adapter([bad, good])
        ctx = GenerationContext(adapter, deepcopy(SPEC), slot, 'q01', 'exam', None,
                                lambda _: None, lambda: False)
        ctx.same_paper = []
        result = generate_student(ctx, (), (), None)
        self.assertEqual(len(adapter.calls), 2)
        repair_input = json.dumps(adapter.calls[1].input_payload, ensure_ascii=False)
        self.assertIn('MAX_CHARACTERS_EXCEEDED', repair_input)
        self.assertIn('RATING_SYMBOLS_REQUIRED', repair_input)
        self.assertIn('prompt/0', repair_input)
        self.assertEqual(result['candidate'], good)
