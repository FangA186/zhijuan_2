"""Offline production caller evidence; synthetic DOCX is never a product artifact."""
import copy
import hashlib
from io import BytesIO
import unittest
from unittest.mock import Mock, patch
from docx import Document
from services.workbench.native_template_workflow import compile_proposal, freeze_native, parser_native_input, recompile_structure, native_render_context
from services.workbench.native_requirements import content_requirements, attach_native_requirements


def fixture():
    doc = Document(); doc.add_paragraph('参考题'); doc.add_paragraph('答案：私有内容')
    out = BytesIO(); doc.save(out); source = out.getvalue()
    bundle = {'assets': [{'role': 'original', 'filename': 'fixture.docx', 'storage_key': 'private',
        'sha256': hashlib.sha256(source).hexdigest()}]}
    structure = {'template_id': 't1', 'version': 1, 'header': {'title':'测试','total_score_x100':100,'duration_minutes':20},
        'unresolved': [], 'sections': [{'id': 'sec1', 'title':'测试大题', 'score_x100':100,
        'questions': [{'id': 'q1', 'kind':'short_answer', 'score_x100':100, 'children': []}]}]}
    proposal = {'schema_version': 1, 'source_sha256': hashlib.sha256(source).hexdigest(),
        'bindings': [{'paragraph_id': 'xml-p1', 'action': 'replace', 'selectors': ['q1/prompt/0'], 'images': {}},
            {'paragraph_id': 'xml-p2', 'action': 'exclude', 'selectors': [], 'images': {}}]}
    return source, bundle, structure, proposal


class NativeTemplateWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.source, self.bundle, self.structure, self.proposal = fixture()
        self.patch = patch('services.workbench.native_template_workflow.TemplateFileStore',
            return_value=Mock(read=Mock(side_effect=lambda _: self.source)))
        self.patch.start(); self.addCleanup(self.patch.stop)

    def test_compile_system_record_never_forges_teacher_lock(self):
        record = compile_proposal(self.bundle, self.structure, self.proposal)
        snapshot = freeze_native(record, self.structure, self.bundle)
        self.assertEqual(snapshot['mode'], 'native')
        self.assertNotIn('locked_version', record)
        self.assertEqual(record['system_validation']['semantic_review'], 'REVIEW')
        self.assertEqual(record['system_validation']['render_fit'], 'NOT_RUN')
        req = content_requirements(record['manifest'], record['question_slots'])
        self.assertEqual(req['sec1:slot:1'][0]['component_path'], 'prompt/0')
        self.assertNotIn('私有内容', str(req))

    def test_private_parser_gets_real_anchor_text_but_not_a_public_record(self):
        inventory = parser_native_input(self.bundle)
        self.assertEqual(inventory['paragraphs'][1]['private_inline_text'], ['答案：私有内容'])
        self.assertEqual(inventory['paragraphs'][0]['paragraph_id'], 'xml-p1')

    def test_source_structure_and_certificate_changes_fail_closed(self):
        record = compile_proposal(self.bundle, self.structure, self.proposal)
        changed = copy.deepcopy(self.structure); changed['version'] = 2
        with self.assertRaises(ValueError): freeze_native(record, changed, self.bundle)
        changed_record = copy.deepcopy(record); changed_record['system_validation']['manifest_digest'] = 'bad'
        with self.assertRaises(ValueError): freeze_native(changed_record, self.structure, self.bundle)
        self.source += b'changed'
        with self.assertRaises(ValueError): freeze_native(record, self.structure, self.bundle)

    def test_safe_plan_context_uses_slot_identity_and_never_private_proposal(self):
        record = compile_proposal(self.bundle, self.structure, self.proposal)
        session = {'session_id': 's1', 'state': {'structure': self.structure, 'native_template': record}}
        context = {'structure': {'sections': [{'slots': [{'template_slot_id': 'sec1:slot:1'}]}]}}
        with patch('services.workbench.repository.WorkbenchRepository', return_value=Mock(get=Mock(return_value=session))), \
                patch('services.template_documents.repository.TemplateDocumentRepository',
                    return_value=Mock(get_source_bundle=Mock(return_value=self.bundle))):
            safe = attach_native_requirements({'generation_mode': 'student_only'}, context, 's1')
        self.assertEqual(safe['structure']['sections'][0]['slots'][0]['native_content_requirements'][0]['type'], 'text')
        self.assertNotIn('native_content_requirements', context['structure']['sections'][0]['slots'][0])
        self.assertNotIn('私有内容', str(safe))
        self.assertNotIn('xml-p', str(safe))

    def test_shared_material_parent_uses_group_identity_not_question_order(self):
        from services.workbench.native_template_workflow import question_slots
        structure = {'header': {'title':'阅读','total_score_x100':200,'duration_minutes':20}, 'unresolved': [],
            'sections': [{'id': 'reading', 'title':'阅读', 'score_x100':200, 'questions': [{'id': 'passage',
            'material_group_id': 'source-group', 'children': [{'id': 'child1', 'kind':'short_answer', 'score_x100':100, 'children': []},
                {'id': 'child2', 'kind':'short_answer', 'score_x100':100, 'children': []}]}]}]}
        self.assertEqual(question_slots(structure), {'passage': 'mg_reading_1',
            'child1': 'reading:slot:1', 'child2': 'reading:slot:2'})

    def test_actual_source_image_requires_answer_free_role_shape(self):
        from PIL import Image
        image = BytesIO(); Image.new('RGB', (20, 10), 'white').save(image, format='PNG'); image.seek(0)
        doc = Document(); doc.add_picture(image); out = BytesIO(); doc.save(out)
        self.source = out.getvalue(); self.bundle['assets'][0]['sha256'] = hashlib.sha256(self.source).hexdigest()
        from services.reference_layout.native_manifest import native_source_inventory
        inventory = native_source_inventory(self.source)
        paragraph = next(item for item in inventory['paragraphs'] if item['image_relationship_ids'])
        selector = 'q1/prompt/0'
        proposal = {'schema_version': 1, 'source_sha256': inventory['source_sha256'], 'bindings': [{
            'paragraph_id': paragraph['paragraph_id'], 'action': 'replace',
            'selectors': [None] * paragraph['inline_text_parts'],
            'images': {paragraph['image_relationship_ids'][0]: selector}}]}
        with self.assertRaisesRegex(ValueError, 'NATIVE_ASSET_SEMANTICS_REQUIRED'):
            compile_proposal(self.bundle, self.structure, proposal)
        proposal['asset_semantics'] = {selector: {'diagram_kind': 'pinyin',
            'diagram_shape': {'syllable_count': 2, 'blank_count': 2}}}
        record = compile_proposal(self.bundle, self.structure, proposal)
        requirement = content_requirements(record['manifest'], record['question_slots'], record['asset_semantics'])['sec1:slot:1'][0]
        self.assertEqual(requirement['diagram_kind'], 'pinyin')
        self.assertEqual(requirement['diagram_shape']['blank_count'], 2)
        changed = copy.deepcopy(record); changed['asset_semantics'][selector]['diagram_shape']['blank_count'] = 1
        with self.assertRaises(ValueError): freeze_native(changed, self.structure, self.bundle)

    def test_real_material_source_compiles_and_resolves_parent_child_aliases(self):
        doc = Document()
        for text in ['原文共享阅读材料', '原题一', '原题二']: doc.add_paragraph(text)
        out = BytesIO(); doc.save(out); self.source = out.getvalue()
        self.bundle['assets'][0]['sha256'] = hashlib.sha256(self.source).hexdigest()
        structure = {'template_id': 't1', 'version': 1,
            'header': {'title':'阅读','total_score_x100':200,'duration_minutes':20}, 'unresolved': [],
            'sections': [{'id': 'reading', 'title':'阅读', 'score_x100':200, 'questions': [{'id':'passage',
                'material_group_id':'source-group', 'children': [
                    {'id':'c1','kind':'short_answer','score_x100':100,'children':[]},
                    {'id':'c2','kind':'short_answer','score_x100':100,'children':[]}]}]}]}
        proposal = {'schema_version':1, 'source_sha256':hashlib.sha256(self.source).hexdigest(), 'bindings': [
            {'paragraph_id':f'xml-p{index}', 'action':'replace', 'selectors':[owner+'/prompt/0'], 'images':{}}
            for index, owner in enumerate(['passage','c1','c2'],1)]}
        record = compile_proposal(self.bundle, structure, proposal)
        session = {'session_id':'s1','state':{'native_template':record,'structure':structure}}
        job = {'workbench_session_id':'s1','reference_layout_snapshot':freeze_native(record,structure,self.bundle)}
        rows = [{'candidate':{'public':{'local_id':'generated-group','template_slot_id':'mg_reading_1',
            'children':[{'local_id':'generated-1','template_slot_id':'reading:slot:1'},
                        {'local_id':'generated-2','template_slot_id':'reading:slot:2'}]}}}]
        with patch('services.template_documents.repository.TemplateDocumentRepository',
                return_value=Mock(get_source_bundle=Mock(return_value=self.bundle))):
            context, source = native_render_context(session, job, rows)
        self.assertEqual(source,self.source)
        self.assertEqual(context['question_aliases'],{'passage':'generated-group','c1':'generated-1','c2':'generated-2'})
        requirements = content_requirements(record['manifest'],record['question_slots'])
        self.assertEqual(len(requirements['mg_reading_1']),1)
        self.assertEqual(len(requirements['reading:slot:1']),1)

    def test_completion_recompiles_new_structure_without_reusing_validation(self):
        record = compile_proposal(self.bundle, self.structure, self.proposal)
        changed = copy.deepcopy(self.structure); changed['version'] = 2
        fresh = recompile_structure(record, self.structure, changed, self.bundle)
        self.assertNotEqual(fresh['manifest']['structure_digest'], record['manifest']['structure_digest'])
        self.assertNotEqual(fresh['manifest']['manifest_digest'], record['manifest']['manifest_digest'])
        self.assertEqual(freeze_native(fresh, changed, self.bundle)['structure_version'], 2)
        changed['sections'][0]['questions'][0]['id'] = 'other'
        with self.assertRaises(ValueError): recompile_structure(record, self.structure, changed, self.bundle)

    def test_unmapped_unknown_and_duplicate_source_selectors_fail(self):
        for change in ('unmapped', 'unknown', 'duplicate'):
            value = copy.deepcopy(self.proposal)
            if change == 'unmapped': value['bindings'].pop()
            elif change == 'unknown': value['bindings'][0]['selectors'] = ['q2/prompt/0']
            else: value['bindings'][1] = dict(value['bindings'][0], paragraph_id='xml-p2')
            with self.subTest(change=change), self.assertRaises(ValueError):
                compile_proposal(self.bundle, self.structure, value)
