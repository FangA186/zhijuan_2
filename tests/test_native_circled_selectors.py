"""Source-proven cross-owner circled prompt composites, never guessed delimiters."""
from copy import deepcopy
from io import BytesIO
import unittest
from docx import Document
from services.reference_layout.native_manifest import compile_native_manifest
from services.reference_layout.native_circled_selectors import source_circled_layout
from services.reference_layout.native_selectors import selector_atoms, flatten_selectors
from services.reference_layout.native_render import render_native_public
from services.reference_layout.native_semantics import compile_profile
from services.reference_layout.native_semantics_public import public_semantics, semantic_text_matches
from tests.test_native_public_renderer import source, question

TEXT = '①旧甲题__  ②旧乙题明显更长     ③旧丙题  。'
SELECTORS = ['q1/prompt/0','q2/prompt/0','q3/prompt/0']


def fixture():
    structure = {'header': {'title':'测试','total_score_x100':300,'duration_minutes':10},
        'unresolved': [], 'material_groups': [], 'sections': [{'id':'s','title':'填空','score_x100':300,
        'questions':[{'id':f'q{i}','kind':'short_answer','number_label':circle,'score_x100':100}
                     for i,circle in enumerate('①②③',1)]}]}
    bindings = [{'paragraph_id':'xml-p1','action':'replace','selectors':[SELECTORS],'images':{}}]
    roles = [{'selector':s,'role':'question_stem','label_owner_id':s.split('/')[0]} for s in SELECTORS]
    raw=source(TEXT); manifest=compile_native_manifest(raw,structure,bindings)
    return raw, structure, manifest, roles


class CircledSelectorTests(unittest.TestCase):
    def test_cross_owner_render_consumes_each_new_atom_and_preserves_only_source_rules(self):
        raw,structure,manifest,roles=fixture()
        profile=compile_profile(raw,structure,manifest,roles)
        questions=[]
        for i in range(1,4):
            node=question(); node['local_id']=f'q{i}'; node['prompt'][0]['text']=f'新{i}'
            questions.append(node)
        data=render_native_public(raw,structure,manifest,questions,numbering_roles=profile['numbering_roles'])
        self.assertEqual(Document(BytesIO(data)).paragraphs[0].text,'①新1__  ②新2     ③新3  。')
        self.assertNotIn('旧',Document(BytesIO(data)).paragraphs[0].text)
        self.assertEqual(flatten_selectors([SELECTORS]),SELECTORS)
        self.assertEqual([node['local_id'] for node in questions],['q1','q2','q3'])

    def test_each_source_segment_has_own_capacity_label_owner_and_numbering(self):
        raw,structure,manifest,roles=fixture(); profile=compile_profile(raw,structure,manifest,roles)
        segments=source_circled_layout(TEXT,SELECTORS)
        limits=[]
        for s,segment in zip(SELECTORS,segments):
            component=profile['components'][s]; limits.append(component['max_characters'])
            self.assertEqual(component['max_characters'],max(4,len(segment['source'].strip())))
            self.assertLess(component['max_characters'],len(TEXT.strip()))
            self.assertEqual(component['label_owner_id'],s.split('/')[0])
            self.assertEqual(component['numbering_role']['role'],'circled')
            public_semantics(component)
            self.assertFalse(semantic_text_matches('新'*len(TEXT),component))
        self.assertNotEqual(limits[0],limits[1])

    def test_plain_missing_duplicate_nonconsecutive_or_empty_source_segments_fail_closed(self):
        for text in ('无分段旧文','①甲②乙','①甲③乙④丙','①甲①乙③丙','原文①甲②乙③丙','①甲②   ③丙'):
            with self.subTest(text=text),self.assertRaises(ValueError):
                compile_native_manifest(source(text),{},[{'paragraph_id':'xml-p1','action':'replace','selectors':[SELECTORS]}])
        for selectors in ([SELECTORS[0]]*2, ['q1/prompt/0','q2/option/B/0'], ['q/prompt/-1','r/prompt/0'],
                          [f'q{i}/prompt/0' for i in range(11)]):
            with self.assertRaises(ValueError): selector_atoms(selectors)

    def test_wrong_owner_role_or_label_and_generated_ordinal_conflicts_rejected(self):
        raw,structure,manifest,roles=fixture()
        for changes in ({'label_owner_id':None},{'label_owner_id':'q2'},{'role':'question_heading'}):
            wrong=deepcopy(roles); wrong[0].update(changes)
            with self.assertRaises(ValueError): compile_profile(raw,structure,manifest,wrong)
        profile=compile_profile(raw,structure,manifest,roles)
        nodes=[]
        for i in range(1,4):
            node=question(); node['local_id']=f'q{i}'; node['prompt'][0]['text']='新题';nodes.append(node)
        nodes[1]['prompt'][0]['text']='③错序正文'
        with self.assertRaisesRegex(ValueError,'NUMBERING_CONFLICT'):
            render_native_public(raw,structure,manifest,nodes,numbering_roles=profile['numbering_roles'])
        nodes[1]['prompt'][0]['text']='②新题'
        render_native_public(raw,structure,manifest,nodes,numbering_roles=profile['numbering_roles'])
        nodes.append(deepcopy(nodes[0]))
        with self.assertRaises(ValueError):render_native_public(raw,structure,manifest,nodes)

    def test_source_proof_required_for_every_part_and_option_rules_remain_unchanged(self):
        from services.reference_layout.native_selectors import source_option_layout
        self.assertEqual(source_option_layout('A．旧甲  B．旧乙',['q/option/A/0','q/option/B/0']),
                         [('A．','  '),('B．','')])
        with self.assertRaises(ValueError): selector_atoms(['q/option/A/0','other/option/B/0'])
        raw,structure,manifest,roles=fixture()
        nodes=[]
        for i in range(1,3):
            node=question();node['local_id']=f'q{i}';nodes.append(node)
        with self.assertRaises(ValueError):render_native_public(raw,structure,manifest,nodes)

    def test_system_student_fields_image_does_not_require_question_role(self):
        raw,structure,manifest,roles=fixture()
        # This trusted system selector is validated against source proof before profiling.
        manifest=deepcopy(manifest);manifest['entries'][0]['images']={'systemRid':'context/student_fields'}
        compile_profile(raw,structure,manifest,roles)
        manifest['entries'][0]['images']={'badRid':'context/anything'}
        with self.assertRaisesRegex(ValueError,'CONTEXT_ASSET_UNSUPPORTED'):
            compile_profile(raw,structure,manifest,roles)

    def test_legacy_render_also_refuses_structure_label_owner_mismatch(self):
        raw,structure,manifest,roles=fixture()
        structure['sections'][0]['questions'][0]['number_label']='③'
        manifest=compile_native_manifest(raw,structure,[{'paragraph_id':'xml-p1','action':'replace',
                                                        'selectors':[SELECTORS]}])
        nodes=[]
        for i in range(1,4):
            node=question();node['local_id']=f'q{i}';nodes.append(node)
        with self.assertRaisesRegex(ValueError,'LABEL_OWNER_MISMATCH'):
            render_native_public(raw,structure,manifest,nodes)
