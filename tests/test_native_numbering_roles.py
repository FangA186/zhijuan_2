"""Per-component numbering preserves source roles and rejects authored conflicts."""
from io import BytesIO
import unittest

from docx import Document

from services.reference_layout.native_manifest import compile_native_manifest
from services.reference_layout.native_numbering_roles import (
    check_generated_numbering, compile_numbering_role, render_numbering_role)
from services.reference_layout.native_render import render_native_public
from tests.test_native_public_renderer import question, source


class NativeNumberingRoleTests(unittest.TestCase):
    def setUp(self):
        self.owners = {'main': {'number_label': '12.'},
            'group': {'number_label': '13.', 'children': [{'id': 'child'}]},
            'child': {'number_label': '(1)'}}

    def test_source_declared_owner_validates_exact_prefix_and_kind(self):
        role = compile_numbering_role(' 12．旧题', 'main', self.owners)
        self.assertEqual(role['source_prefix'], ' 12．')
        self.assertEqual(role['role'], 'main')
        self.assertEqual(compile_numbering_role('13．旧材料', 'group', self.owners)['role'], 'composite')
        self.assertEqual(compile_numbering_role('（1）旧题', 'child', self.owners)['role'], 'subquestion')
        for text in ('没有编号', '11．旧题', '(12)旧题', '12.3＋4'):
            self.assertIsNone(compile_numbering_role(text, 'main', self.owners))
        with self.assertRaisesRegex(ValueError, 'OWNER_INVALID'):
            compile_numbering_role('12.旧题', 'missing', self.owners)

    def test_body_only_or_exact_redundant_label_preserves_all_body(self):
        role = compile_numbering_role('12．旧题', 'main', self.owners)
        for text, expected in [('新题', '新题'), ('12. 新题', '新题'),
                ('1.2＋3＝____', '1.2＋3＝____'), ('“12.”是引用', '“12.”是引用'),
                ('选出（3）对应内容', '选出（3）对应内容')]:
            self.assertEqual(check_generated_numbering(text, role), expected)
        for text in ('（3）新题', '11. 新题', '12.（3）新题', '12.'):
            with self.assertRaisesRegex(ValueError, 'NUMBERING_(CONFLICT|BODY_REQUIRED)'):
                check_generated_numbering(text, role)

    def test_subquestion_conflict_is_not_silently_deleted(self):
        role = compile_numbering_role('（1）旧题', 'child', self.owners)
        self.assertEqual(render_numbering_role('（1）旧题', '(1) 新题', role), '（1）新题')
        with self.assertRaisesRegex(ValueError, 'CONFLICT'):
            check_generated_numbering('(4)新题', role)
        with self.assertRaisesRegex(ValueError, 'SOURCE_CHANGED'):
            render_numbering_role('（2）旧题', '新题', role)

    def test_role_metadata_cannot_supply_source_prose_as_prefix(self):
        role = compile_numbering_role('12．旧题', 'main', self.owners)
        for changed in ({**role, 'source_prefix': '12．旧题'},
                {**role, 'role': 'subquestion'}, {**role, 'identity': ['main', '99']}):
            with self.assertRaisesRegex(ValueError, 'ROLE_INVALID'):
                check_generated_numbering('新题', changed)

    def test_later_prompt_component_retains_independent_main_label(self):
        raw = source('12．旧题', '13．旧题')
        structure = {'sections': [{'questions': [{'id': 'main', 'number_label': '12.'},
            {'id': 'group', 'number_label': '13.', 'children': []}]}]}
        bindings = [{'paragraph_id': 'xml-p1', 'action': 'replace', 'selectors': ['main/prompt/0']},
            {'paragraph_id': 'xml-p2', 'action': 'replace', 'selectors': ['main/prompt/1']}]
        manifest = compile_native_manifest(raw, structure, bindings)
        public = question()
        public['local_id'] = 'main'
        public['prompt'].append({'type': 'text', 'text': '第二题正文'})
        roles = {f'main/prompt/{i}': compile_numbering_role(text, owner, self.owners)
            for i, (text, owner) in enumerate([('12．旧题', 'main'), ('13．旧题', 'group')])}
        rendered = render_native_public(raw, structure, manifest, [public], numbering_roles=roles)
        self.assertEqual([p.text for p in Document(BytesIO(rendered)).paragraphs],
            ['12．新的公开题面', '13．第二题正文'])
        public['prompt'][1]['text'] = '(3)第二题正文'
        with self.assertRaisesRegex(ValueError, 'CONFLICT'):
            render_native_public(raw, structure, manifest, [public], numbering_roles=roles)
        public['prompt'][1]['text'] = '第二题正文'
        roles['missing/prompt/0'] = roles['main/prompt/0']
        with self.assertRaisesRegex(ValueError, 'ROLES_UNMAPPED'):
            render_native_public(raw, structure, manifest, [public], numbering_roles=roles)


if __name__ == '__main__':
    unittest.main()
