import io
from unittest import TestCase

from PIL import Image
from pypdf import PdfReader, PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from services.draft_first.material_readings import accept_reading, next_page
from services.draft_first.worker import _role_payload
from services.requirements.pdf_material import pages, visual_pages
from tests.test_draft_worker import job


def mixed_pdf():
    scan = io.BytesIO()
    Image.new('RGB', (30, 40), 'red').save(scan, format='PDF')
    writer = PdfWriter()
    page = writer.add_page(PdfReader(scan).pages[0])
    font = DictionaryObject({NameObject('/Type'): NameObject('/Font'), NameObject('/Subtype'): NameObject('/Type1'),
                             NameObject('/BaseFont'): NameObject('/Helvetica')})
    page['/Resources'][NameObject('/Font')] = DictionaryObject({NameObject('/F1'): font})
    stream = DecodedStreamObject()
    stream.set_data(page.get_contents().get_data() + b'\nBT /F1 6 Tf 0 20 Td (Exam) Tj ET')
    page.replace_contents(stream)
    writer.add_page(PdfReader(scan).pages[0])
    buffer = io.BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


class SupplementaryPdfTests(TestCase):
    def test_native_and_scanned_pages(self):
        self.assertEqual(list(pages(mixed_pdf())), [(1, 'Exam', True), (2, '', True)])

    def test_foreign_preview_is_not_available(self):
        group = {'assets': [{'role': 'page_preview', 'asset_id': 'p'}],
                 'preview_pages': [{'asset_id': 'foreign', 'page': 1, 'preview_asset_id': 'p'}]}
        with self.assertRaisesRegex(ValueError, '第 1 页缺少'):
            list(visual_pages(group, {'asset_id': 'original'}, mixed_pdf(), '通知'))

    def test_distinct_returns_required_before_authoring(self):
        data = job('draft_generation')
        rows = [{'asset_id': str(i), 'pdf_origin': {'page': i, 'filename': '通知', 'file_id': 'pdf'}}
                for i in (1, 2)]
        data['input'].update(vision=rows, sources=[{'id': 'file:pdf:p1:0', 'text': 'Exam'}])
        for index, row in enumerate(rows):
            role, request = _role_payload(data)
            self.assertEqual(role, 'material_image_reader')
            self.assertEqual(request['native_text'], 'Exam' if index == 0 else '')
            self.assertEqual(next_page(data), row)
            for invalid in ({'asset_id': 'wrong', 'status': 'read', 'content': 'x'},
                            {'asset_id': row['asset_id'], 'status': 'unreadable', 'content': '污损'}):
                with self.assertRaisesRegex(ValueError, f'第 {index+1} 页'):
                    accept_reading(data, row, invalid)
            data['material_readings'] = accept_reading(data, row, {
                'asset_id': row['asset_id'], 'status': 'read', 'content': f'图中文字{index+1}'})
        role, request = _role_payload(data)
        self.assertEqual(role, 'draft_author')
        self.assertEqual([s['text'] for s in request['sources']], ['Exam', '图中文字1', '图中文字2'])


class WorkerLoopTests(TestCase):
    def execute(self, status):
        from copy import deepcopy
        from unittest.mock import Mock, patch
        from reference_code.adapter_contract import RunResult
        from services.draft_first.worker import run_draft_job
        from tests.draft_fixture import paper_document

        data = job('draft_generation')
        data['status'] = 'QUEUED'
        data['input']['vision'] = [{'asset_id': f'p{n}', 'pdf_origin': {
            'file_id': 'pdf', 'filename': '通知', 'page': n}} for n in (1, 2, 3)]
        jobs, drafts, runtime = Mock(), Mock(), Mock()
        jobs.get_by_job_id.side_effect = lambda _: deepcopy(data)

        def replace(updated, version):
            self.assertEqual(version, data['version'])
            data.update(deepcopy(updated), version=version + 1)
            return deepcopy(data)

        def run(current, *_):
            req = current['active_request']
            if req['role'] == 'draft_author':
                self.assertEqual(len(req['payload']['sources']), 3)
                paper = paper_document()
                next(n for n in paper['nodes'] if n['kind'] == 'answer_space')['text'] = '________'
                value = {'paper': paper, 'scoring_intent': {'deferred_issues': []}}
            else:
                value = {'asset_id': req['payload']['asset_id'], 'status': 'read', 'content': '转写样例'}
                if req['payload']['page'] == 2 and status != 'read':
                    if status == 'unknown':
                        return RunResult('UNKNOWN', None, (), {}, 'UNKNOWN')
                    value['status'] = 'unreadable'
            return RunResult('SUCCEEDED', value, (), {}, None)

        jobs.replace.side_effect = replace
        runtime.run.side_effect = run
        with patch('services.draft_first.worker.DraftRepository', return_value=drafts):
            run_draft_job('j1', repository=jobs, runtime=runtime)
        return data, drafts

    def test_author_receives_all_three_readings(self):
        data, drafts = self.execute('read')
        drafts.complete_generation.assert_called_once()
        self.assertEqual([a['role'] for a in data['attempts']], ['material_image_reader'] * 3 + ['draft_author'])

    def test_unreadable_page_stops_and_preserves_completed_page(self):
        data, drafts = self.execute('unreadable')
        self.assertEqual(set(data['material_readings']), {'p1'})
        _, status, error = drafts.finish_job.call_args.args
        self.assertEqual(status, 'PAUSED')
        self.assertIn('第 2 页', error)
        drafts.complete_generation.assert_not_called()

    def test_uncertain_run_is_not_replayed(self):
        data, drafts = self.execute('unknown')
        self.assertEqual(len(data['attempts']), 2)
        self.assertEqual(drafts.finish_job.call_args.args[1], 'RECONCILING')
