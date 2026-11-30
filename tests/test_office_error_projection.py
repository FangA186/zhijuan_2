"""Known local component failures retain safe diagnostics without an AI explanation."""
import json
from unittest import TestCase
from unittest.mock import MagicMock,patch
from services.public_errors.jobs import persist_job_error
from services.material_understanding.repository import UnderstandingRepository
from services.material_understanding.sources import epoch

CODE='DSH_OFFICE_RESOURCES_UNAVAILABLE'


class OfficeErrors(TestCase):
    def test_public_error_has_actionable_message_without_model(self):
        repo=MagicMock()
        repo.get_by_job_id.return_value={'status':'FAILED','error_code':CODE,'version':3}
        conn=repo.psycopg.connect.return_value.__enter__.return_value
        conn.execute.return_value.fetchone.return_value=('job',)
        with patch('services.public_errors.jobs.explain',side_effect=AssertionError('no AI needed')):
            persist_job_error(repo,'job')
        payload=json.loads(conn.execute.call_args_list[0].args[1][0])
        self.assertEqual(payload['code'],CODE)
        self.assertIn('文档读取组件',payload['message'])
        self.assertNotIn('/Applications',payload['message'])

    def test_finish_retains_code_and_safe_state_message(self):
        repo=MagicMock()
        session={'state':{},'files':[],'messages':[]}
        stamp=epoch(session)
        job={'job_id':'job','workbench_session_id':'sid','input_epoch':stamp}
        state={'material_understanding':{'id':'job','input_epoch':stamp}}
        repo._lock=MagicMock()
        repo._session.return_value=('sid',1,state)
        conn=repo.psycopg.connect.return_value.__enter__.return_value
        conn.execute.return_value.fetchone.return_value=({'status':'RUNNING','version':2},)
        with patch('services.material_understanding.repository.WorkbenchRepository') as cls:
            cls.return_value.get.return_value=session
            self.assertTrue(UnderstandingRepository.finish(repo,job,'FAILED',error=CODE))
        self.assertEqual(repo._set_job.call_args.args[1]['error_code'],CODE)
        saved=repo._save_state.call_args.args[2]['material_understanding']
        self.assertIn('文档读取组件',saved['error']['message'])
