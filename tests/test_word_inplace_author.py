"""R3: user-selectable 命题人 selection flows into the frozen plan with source provenance."""
from hashlib import sha256
from io import BytesIO
from unittest import TestCase
from tests.word_inplace_fixtures import content, source_docx, spec
from services.draft_first.word_inplace import compile_inplace_plan


class AuthorSelection(TestCase):
    def setUp(self):
        self.source = source_docx()
        self.sha = sha256(self.source).hexdigest()
        self.content = content()

    def plan(self, header):
        current = spec()
        current['paper_header'] = header
        return compile_inplace_plan(self.source, self.content, current)

    def author(self, plan):
        return next(field for field in plan['metadata']['fields'] if field['field'] == 'author')

    def test_unset_author_shows_placeholder_and_pending(self):
        plan = compile_inplace_plan(self.source, self.content, spec())
        field = self.author(plan)
        self.assertEqual(field['value'], '命题人：________')
        self.assertFalse(field['adopted'])
        self.assertTrue(any(item['field'] == 'author' for item in plan['metadata']['pending']))

    def test_custom_author_is_applied(self):
        plan = self.plan({'author': {'mode': 'custom', 'name': '李四'}})
        field = self.author(plan)
        self.assertEqual(field['value'], '命题人：李四')
        self.assertTrue(field['adopted'])
        self.assertEqual(field['mode'], 'custom')
        self.assertFalse(any(item['field'] == 'author' for item in plan['metadata']['pending']))

    def test_keep_source_author_uses_source_signature(self):
        plan = self.plan({'author': {'mode': 'source', 'source_sha256': self.sha,
                                     'source_text': '命题人：张三'}})
        field = self.author(plan)
        self.assertEqual(field['value'], '命题人：张三')
        self.assertTrue(field['adopted'])
        self.assertEqual(field['mode'], 'source')

    def test_source_author_is_invalidated_when_source_changes(self):
        plan = self.plan({'author': {'mode': 'source', 'source_sha256': '0' * 64,
                                     'source_text': '命题人：张三'}})
        field = self.author(plan)
        self.assertEqual(field['value'], '命题人：________')
        self.assertFalse(field['adopted'])
        pending = next(item for item in plan['metadata']['pending'] if item['field'] == 'author')
        self.assertIn('变化', pending['reason'])

    def test_blank_choice_is_distinct_from_unset(self):
        plan = self.plan({'author': {'mode': 'blank'}})
        field = self.author(plan)
        self.assertEqual(field['value'], '命题人：________')
        self.assertEqual(field['mode'], 'blank')
        self.assertFalse(any(item['field'] == 'author' for item in plan['metadata']['pending']))

    def test_invalid_name_or_mode_is_rejected_before_planning(self):
        from services.draft_first.paper_header import normalize_author_selection
        with self.assertRaisesRegex(ValueError, '署名'):
            normalize_author_selection('custom', '')
        with self.assertRaisesRegex(ValueError, '署名'):
            normalize_author_selection('custom', '张三\n主任')
        with self.assertRaisesRegex(ValueError, '署名'):
            normalize_author_selection('custom', 'x' * 41)
        with self.assertRaisesRegex(ValueError, '方式'):
            normalize_author_selection('legacy', '张三')
        self.assertEqual(normalize_author_selection('custom', ' 王五 '), '王五')


class AuthorApi(TestCase):
    def test_request_contract(self):
        from services.api.routes.workbench_paper_header_routes import PaperHeaderRequest
        request = PaperHeaderRequest(target_version=1, mode='custom', name='李四')
        self.assertEqual(request.mode, 'custom')
        self.assertIsNone(PaperHeaderRequest(target_version=1, mode='blank').name)
