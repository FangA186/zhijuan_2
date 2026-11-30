from unittest import TestCase
from fastapi.testclient import TestClient
from services.api.main import app


class Permissions(TestCase):
    def test_remote_clients_cannot_prepare_read_adopt_or_download_private_layout(self):
        with TestClient(app,client=('203.0.113.10',50000)) as client:
            requests=[('GET','/layout-jobs/job',None),('GET','/layout-jobs/job/preview/0',None),
                ('POST','/layout-jobs',{'target_version':1,'authorize_model':True}),
                ('POST','/layout-jobs/job/adopt',{'target_version':1}),
                ('POST','/standard-layout',{'target_version':1}),
                ('POST','/layout-jobs/job/rebuild',{'target_version':1}),
                ('POST','/layout-jobs/job/continue-review',{'target_version':1,'content_revision':1,
                    'candidate_sha256':'a'*64,'authorize_model':True})]
            for method,path,body in requests:
                with self.subTest(path=path):
                    response=client.request(method,'/v1/workbench/sessions/not-a-session'+path,
                        json=body,headers={'Idempotency-Key':'test-permissions'})
                    self.assertEqual(response.status_code,403)
