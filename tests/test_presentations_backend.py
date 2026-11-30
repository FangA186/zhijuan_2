"""Presentation routing, consent, isolated dsh policy and PPTX download validation."""
import hashlib
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch
from uuid import uuid4
from zipfile import ZipFile

from fastapi.testclient import TestClient
from services.api.main import app
from services.presentations import artifact, engine, jobs
from services.agent_runtime.dsh.tool_policy import prepare_tool_policy


def minimal_pptx():
    out = BytesIO()
    with ZipFile(out, 'w') as z:
        z.writestr('[Content_Types].xml','<Types><Override PartName="/ppt/presentation.xml" '
                   'ContentType="application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/></Types>')
        z.writestr('_rels/.rels','<Relationships><Relationship Type="x/officeDocument" Target="ppt/presentation.xml"/></Relationships>')
        z.writestr('ppt/presentation.xml', f'<p:presentation xmlns:p="{artifact.P[1:-1]}" xmlns:r="{artifact.R[1:-1]}">'
                   '<p:sldIdLst><p:sldId id="256" r:id="r1"/></p:sldIdLst></p:presentation>')
        z.writestr('ppt/_rels/presentation.xml.rels', '<Relationships><Relationship Id="r1" '
                   f'Type="{artifact.R[1:-1]}/slide" Target="slides/slide1.xml"/></Relationships>')
        z.writestr('ppt/slides/slide1.xml', f'<p:sld xmlns:p="{artifact.P[1:-1]}" xmlns:a="{artifact.A[1:-1]}">'
                   '<a:t>Native text</a:t></p:sld>')
    return out.getvalue()


class PresentationTests(TestCase):
    def setUp(self):
        self.explainer = self.enterContext(patch('services.public_errors.fastapi.explain', side_effect=AssertionError('unexpected inference')))

    def tearDown(self):
        self.explainer.assert_not_called()

    def test_explicit_consent_and_validation_before_queue(self):
        with patch('services.presentations.jobs.enqueue') as enqueue:
            c = TestClient(app)
            url = '/v1/presentations/jobs'
            good = {'topic':'科学课件', 'authorize_model':True}
            for body in ({**good, 'authorize_model':False}, {**good, 'slide_count':0},
                         {**good, 'slide_count':True}, {**good, 'topic':' '}, {**good,'file_path':'x'}):
                self.assertEqual(c.post(url,json=body,headers={'Idempotency-Key':'qa'}).status_code,422)
            self.assertEqual(c.post(url,json=good).status_code,422)
            self.assertEqual(TestClient(app, client=('192.0.2.1',123)).get('/v1/presentations/capabilities').status_code,403)
            enqueue.assert_not_called()

    def test_unknown_never_replayed(self):
        repo = Mock()
        job = {'job_id':str(uuid4()),'job_kind':'presentation','status':'QUEUED','version':1,
               'brief':{'slide_count':1},'skill_commit':jobs.package.LOCK['commit']}
        repo.get_by_job_id.side_effect = [job, {**job,'status':'RECONCILING'}]
        repo.replace.side_effect = lambda j,v: {**j,'version':v+1}
        runner = Mock(side_effect=engine.OutcomeUnknown())
        for _ in range(2):
            jobs.run(job['job_id'],repo,runner)
        self.assertEqual(repo.replace.call_args.args[0]['status'],'RECONCILING')
        runner.assert_called_once()

    def test_valid_and_corrupt_artifact(self):
        data = minimal_pptx()
        with TemporaryDirectory() as tmp, patch.object(artifact,'ROOT',Path(tmp)):
            jid = str(uuid4())
            receipt = artifact.publish(jid,data,1)
            self.assertEqual(receipt['sha256'],hashlib.sha256(data).hexdigest())
            self.assertRaises(ValueError,artifact.validate,data,2)
            self.assertRaises(ValueError,artifact.validate,b'not a zip file',1)
            with patch('services.api.routes.presentation_routes._job',return_value={'status':'COMPLETED','artifact':receipt}):
                c=TestClient(app); url=f'/v1/presentations/jobs/{jid}/file'
                self.assertEqual(c.get(url).content,data)
                artifact.artifact_path(jid).write_bytes(b'modified')
                self.assertEqual(c.get(url).status_code,409)
            with patch('services.api.routes.presentation_routes._job',return_value={'status':'QUEUED'}):
                self.assertEqual(c.get(url).status_code,409)

    def test_role_requires_outer_confinement(self):
        with TemporaryDirectory() as home:
            self.assertRaises(ValueError,prepare_tool_policy,home,'presentation_author')
            policy=prepare_tool_policy(home,'presentation_author',externally_confined=True)
            self.assertIn('tool-web',policy.disabled_tool_ids)
            self.assertIn('tool-subagent',policy.disabled_tool_ids)
