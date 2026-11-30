"""Strict selections, lineage and untrusted file labels never act as authorization."""
import copy
import json
import unittest
from pydantic import ValidationError
from services.api.routes.workbench_routes import MessageRequest, UploadRequest, UploadFile
from services.workbench.file_references import reference_selection, without_reference_labels, bind_reference_digest
from services.workbench.file_reference_content import selected_text, reference_context
from services.workbench.file_reference_admission import resolve_existing_references
from services.workbench.workflow_policy import explicit_generation
from tests.file_reference_fixtures import bundle, reference, ReferenceConnection


class FileReferenceTests(unittest.TestCase):
    def test_optional_empty_fields_keep_original_digest_and_duplicate_or_bad_ids_reject(self):
        self.assertEqual(reference_selection(), ([], []))
        self.assertEqual(bind_reference_digest('legacy', []), 'legacy')
        self.assertNotEqual(bind_reference_digest('legacy', ['asset-a']), 'legacy')
        for ids in (['a', 'a'], [''], [True], [1], [' a'], ['x'] * 11):
            with self.assertRaises(ValueError): reference_selection(ids)
        for indexes in ([True], [-1], [1], [0, 0], ['0']):
            with self.assertRaises(ValueError): reference_selection([], indexes, upload_count=1)
        with self.assertRaises(ValueError): reference_selection(['a'] * 10, [0], upload_count=1)

    def test_dtos_reject_bool_out_of_range_and_duplicate_references(self):
        fields = {'message_id': 'k', 'target_version': 1, 'text': '分析', 'role': 'teacher'}
        self.assertEqual(MessageRequest(**fields).referenced_file_ids, [])
        with self.assertRaises(ValidationError): MessageRequest(**fields, referenced_file_ids=['a', 'a'])
        upload = {'target_version': 1, 'files': [UploadFile(filename='x.pdf', content_base64='eA==')]}
        for indexes in ([True], [-1], [1], [0, 0]):
            with self.assertRaises(ValidationError): UploadRequest(**upload, referenced_upload_indexes=indexes)
        with self.assertRaises(ValidationError): MessageRequest(**fields, referenced_upload_indexes=[0])

    def test_transaction_only_resolves_current_session_originals_with_real_sha_and_ready_text(self):
        conn = ReferenceConnection()
        self.assertEqual(resolve_existing_references(conn, 'session-a', ['asset-a']), [reference()])
        self.assertTrue(all('FOR SHARE' in sql for sql, _ in conn.calls))
        for session, asset in (('other-session', 'asset-a'), ('session-a', 'other')):
            with self.assertRaises(ValueError): resolve_existing_references(conn, session, [asset])
        for kind in ('generated', 'blank'):
            conn.kind = kind
            with self.assertRaises(ValueError): resolve_existing_references(conn, 'session-a', ['asset-a'])
        conn.kind = 'original'; conn.file['kind'] = 'generated'
        with self.assertRaises(ValueError): resolve_existing_references(conn, 'session-a', ['asset-a'])
        conn.file['kind'] = 'original'; conn.bundle['complete'] = False
        with self.assertRaises(ValueError): resolve_existing_references(conn, 'session-a', ['asset-a'])

    def test_selected_asset_and_derived_pdf_lineage_exclude_unselected_and_placeholder_content(self):
        raw = selected_text(bundle(), reference())
        serialized = json.dumps(raw)
        self.assertIn('SELECTED_CONTENT', serialized)
        self.assertNotIn('UNSELECTED_CONTENT', serialized)
        self.assertNotIn('VISUAL_PLACEHOLDER', serialized)
        self.assertNotIn('文字未转写', serialized)
        self.assertEqual(raw['content_status'], 'READY_TEXT')
        changed = reference(); changed['source_sha256'] = 'c' * 64
        with self.assertRaises(ValueError): selected_text(bundle(), changed)
        empty = bundle(); empty['segments'] = [s for s in empty['segments'] if s.get('visual_fallback')]
        with self.assertRaisesRegex(ValueError, '可读文本'): selected_text(empty, reference())

    def test_content_is_bounded_truthfully_and_only_selected_references_are_loaded(self):
        source = bundle(); source['segments'][0]['text'] = 'x' * 30_000
        raw = selected_text(source, reference(), limit=30)
        self.assertEqual(len(raw['segments'][0]['text']), 30)
        self.assertTrue(raw['truncated'])
        self.assertEqual(raw['content_status'], 'PARTIAL_TEXT')
        refs = [reference()]
        loaded = []
        result = reference_context({'session_id': 'session-a', 'file_references': refs},
                                   source_loader=lambda ref: loaded.append(ref['asset_id']) or source)
        self.assertEqual(loaded, ['asset-a'])
        self.assertTrue(result[0]['truncated'])
        with self.assertRaises(ValueError):
            reference_context({'session_id': 'other', 'file_references': refs}, source_loader=lambda _: source)

    def test_selected_exact_file_label_is_removed_but_real_instruction_remains(self):
        refs = [{'name': '生成试卷.pdf'}, {'name': '生成试卷_.pdf', 'mention_name': '生成试卷？.pdf '}]
        self.assertFalse(explicit_generation(without_reference_labels('@生成试卷.pdf 请分析要求', refs)))
        self.assertFalse(explicit_generation(without_reference_labels('@生成试卷？.pdf', refs)))
        self.assertTrue(explicit_generation(without_reference_labels('@生成试卷.pdf 请生成一份试卷', refs)))
        self.assertEqual(without_reference_labels('生@生成试卷.pdf成试卷', refs), '生 成试卷')
        self.assertEqual(without_reference_labels('普通指令', []), '普通指令')


if __name__ == '__main__': unittest.main()
