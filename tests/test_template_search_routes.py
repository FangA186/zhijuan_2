"""HTTP boundary tests use mocked domains, never model calls or the current draft DB."""
import base64
import unittest
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from services.api.routes import template_search_routes as routes
from services.regions import DATA_VERSION
from services.template_documents.repository import DraftConflict


def upload_payload():
    return {'files': [{'filename': '语文.pdf', 'content_base64': base64.b64encode(b'%PDF-test').decode()}],
            'target_region': {'province_code': '110000', 'city_code': '110100', 'data_version': DATA_VERSION},
            'curriculum': {'textbook_id': 'test-book', 'subject': '语文', 'grade': '七年级', 'volume': '上册'},
            'purpose': 'review'}


class TemplateSearchRouteTests(unittest.TestCase):
    def setUp(self):
        app = FastAPI()
        app.include_router(routes.router)
        self.client = TestClient(app)
        self.remote = TestClient(app, client=('203.0.113.4', 40000))

    def test_region_catalog_and_teacher_boundary(self):
        result = self.client.get('/v1/exams/regions')
        self.assertEqual(result.status_code, 200)
        self.assertEqual(len(result.json()['provinces']), 31)
        paths = ['/regions', '/templates/current-selection', '/templates/t',
                 '/templates/t/assets/a', '/template-search/jobs/j']
        for path in paths:
            self.assertEqual(self.remote.get('/v1/exams' + path).status_code, 403)

    def test_upload_preserves_order_region_and_unknown_source(self):
        payload = upload_payload()
        with patch('services.template_documents.service.TemplateDocumentService') as factory:
            upload = factory.return_value.upload
            upload.return_value = {'template_id': 't', 'parse_job_id': 'j', 'status': 'QUEUED'}
            result = self.client.post('/v1/exams/templates/upload', json=payload,
                                      headers={'Idempotency-Key': 'upload-click'})
        self.assertEqual(result.status_code, 202)
        self.assertEqual(result.json()['parse_job_id'], 'j')
        self.assertEqual(upload.call_args.args[0], [('语文.pdf', b'%PDF-test')])
        self.assertIsNone(upload.call_args.kwargs['source_region'])
        self.assertEqual(upload.call_args.kwargs['target_region'], payload['target_region'])
        self.assertEqual(upload.call_args.kwargs['idempotency_key'], 'upload-click')
        self.assertEqual(self.client.post('/v1/exams/templates/upload', json=payload).status_code, 412)
        self.assertEqual(self.remote.post('/v1/exams/templates/upload', json=payload).status_code, 403)

    def test_bad_upload_and_size_are_rejected_before_domain_write(self):
        with patch('services.template_documents.service.TemplateDocumentService') as factory:
            upload = factory.return_value.upload
            headers = {'Idempotency-Key': 'bad-file-click'}
            invalid = upload_payload()
            invalid['files'][0]['content_base64'] = '%%not base64%%'
            self.assertEqual(self.client.post('/v1/exams/templates/upload', json=invalid, headers=headers).status_code, 422)
            with patch.object(routes, 'MAX_FILE_BYTES', 2):
                self.assertEqual(self.client.post('/v1/exams/templates/upload', json=upload_payload(), headers=headers).status_code, 413)
            upload.assert_not_called()

    def test_originals_inline_or_download_never_expose_storage_key(self):
        ref = {'filename': '语文.pdf', 'media_type': 'application/pdf', 'storage_key': 'private/t/a'}
        with patch.object(routes.TemplateService, 'read_asset', return_value=(ref, b'%PDF-test')):
            inline = self.client.get('/v1/exams/templates/t/assets/a')
            download = self.client.get('/v1/exams/templates/t/assets/a?download=1')
        self.assertTrue(inline.headers['content-disposition'].startswith('inline;'))
        self.assertTrue(download.headers['content-disposition'].startswith('attachment;'))
        self.assertEqual(inline.headers['x-content-type-options'], 'nosniff')
        self.assertNotIn('private/t/a', str(inline.headers))
        self.assertEqual(inline.content, b'%PDF-test')

    def test_current_selection_does_not_hit_dynamic_template_route(self):
        with patch.object(routes.TemplateService, 'get_current_selection', return_value={'confirmation_id': 'c'}), \
                patch.object(routes.TemplateService, 'get_template', return_value=None) as template:
            self.assertEqual(self.client.get('/v1/exams/templates/current-selection').json()['confirmation_id'], 'c')
            template.assert_not_called()
            self.assertEqual(self.client.get('/v1/exams/templates/missing').status_code, 404)

    def test_search_idempotency_read_cancel_and_error_statuses(self):
        request = {k: v for k, v in upload_payload().items() if k != 'files'}
        with patch.object(routes, 'TemplateSearchJobService') as factory:
            service = factory.return_value
            service.start.return_value = {'job_id': 'j', 'status': 'QUEUED'}
            self.assertEqual(self.client.post('/v1/exams/template-search/jobs', json=request).status_code, 410)
            headers = {'Idempotency-Key': 'a-stable-click'}
            self.assertEqual(self.client.post('/v1/exams/template-search/jobs', json=request, headers=headers).status_code, 410)
            service.get.return_value = {'job_id': 'j', 'status': 'RUNNING'}
            self.assertEqual(self.client.get('/v1/exams/template-search/jobs/j').json()['status'], 'RUNNING')
            service.start.assert_not_called()
            service.cancel.return_value = {'job_id': 'j', 'status': 'RECONCILING'}
            self.assertEqual(self.client.post('/v1/exams/template-search/jobs/j/cancel').json()['status'], 'RECONCILING')
            for error, status in [(routes.SearchNotReady('尚未配置'), 503),
                                  (routes.SearchLeaseBusy('待对账'), 409), (ValueError('地区错误'), 422)]:
                service.cancel.side_effect = error
                result = self.client.post('/v1/exams/template-search/jobs/j/cancel')
                self.assertEqual(result.status_code, status)
                if isinstance(error, routes.SearchNotReady):
                    self.assertEqual(result.json()['detail']['code'], 'SEARCH_NOT_READY')

    def test_known_confirm_conflict_and_unknown_internal_errors(self):
        payload = {'template_version': 1, 'structure_version': 1, 'target_region': upload_payload()['target_region']}
        with patch.object(routes.TemplateService, 'get_template', return_value={}), \
                patch('services.template_documents.repository.TemplateDocumentRepository') as factory, \
                patch.object(routes.TemplateService, 'confirm', side_effect=routes.TemplateConflict('模板版本已变化')):
            factory.return_value.get_draft.return_value = None
            self.assertEqual(self.client.post('/v1/exams/templates/t/confirm', json=payload).status_code, 409)
        with patch.object(routes.TemplateService, 'get_current_selection', side_effect=RuntimeError('PRIVATE_SECRET_CANARY')):
            result = self.client.get('/v1/exams/templates/current-selection')
        self.assertEqual(result.status_code, 503)
        self.assertNotIn('PRIVATE_SECRET_CANARY', result.text)

    def test_v2_confirm_conflict_and_domain_initialization_are_safely_translated(self):
        payload = {'draft_version': 2, 'target_region': upload_payload()['target_region']}
        headers = {'If-Match': '"2"'}
        with patch('services.template_documents.service.TemplateDocumentService') as factory:
            factory.return_value.confirm.side_effect = DraftConflict('草稿版本已变化')
            self.assertEqual(self.client.post('/v1/exams/templates/t/confirm', json=payload, headers=headers).status_code, 409)
        with patch('services.template_documents.service.TemplateDocumentService', side_effect=RuntimeError('PRIVATE_SECRET_CANARY')):
            response = self.client.post('/v1/exams/templates/upload', json=upload_payload(), headers={'Idempotency-Key': 'safe-error'})
            self.assertEqual(response.status_code, 503)
            self.assertNotIn('PRIVATE_SECRET_CANARY', response.text)

    def test_legacy_confirm_cannot_bypass_an_existing_document_draft(self):
        payload = {'template_version': 1, 'structure_version': 1, 'target_region': upload_payload()['target_region']}
        with patch.object(routes.TemplateService, 'get_template', return_value={}), \
                patch('services.template_documents.repository.TemplateDocumentRepository') as factory, \
                patch.object(routes.TemplateService, 'confirm') as legacy:
            factory.return_value.get_draft.return_value = {'draft_version': 2}
            self.assertEqual(self.client.post('/v1/exams/templates/t/confirm', json=payload).status_code, 409)
            legacy.assert_not_called()


if __name__ == '__main__':
    unittest.main()
