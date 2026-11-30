"""API and local tooling must load the same private env file without overrides or shell evaluation."""
import os
import tempfile
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
from services.api import settings as api_settings
from tools import local_runtime_config as local


class EnvLoading(TestCase):
    def check_loaders(self, root, initial):
        results=[]
        for owner in ('api','tool'):
            with patch.dict(os.environ,initial,clear=True):
                if owner=='api':
                    with patch.object(api_settings,'__file__',str(root/'services/api/settings.py')):
                        api_settings._load_env_file()
                else:
                    with patch.object(local,'ENV_PATH',root/'.env'), patch.object(local,'ENV_LOCAL_PATH',root/'.env.local'):
                        local.load_dotenv(root/'.env')
                results.append({k:os.environ.get(k) for k in ['DEEPSEEK_API_KEY','SHARED','DATABASE_URL','LITERAL']})
        self.assertEqual(results[0],results[1])
        return results[0]

    def test_local_key_loads_and_existing_environment_wins(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/'.env').write_text('SHARED=primary\nDATABASE_URL=user=test dbname=test\n')
            (root/'.env.local').write_text('DEEPSEEK_API_KEY=synthetic-test-only\nSHARED=local\nLITERAL=$(must-not-run)\n')
            got=self.check_loaders(root,{'SHARED':'external'})
            self.assertEqual(got['DEEPSEEK_API_KEY'],'synthetic-test-only')
            self.assertEqual(got['SHARED'],'external')
            self.assertEqual(got['DATABASE_URL'],'user=test dbname=test')
            self.assertEqual(got['LITERAL'],'$(must-not-run)')
            self.assertEqual(self.check_loaders(root,{})['SHARED'],'primary')

    def test_skip_and_missing_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/'.env.local').write_text('DEEPSEEK_API_KEY=synthetic-test-only\n')
            self.assertIsNone(self.check_loaders(root,{'ZHIJUAN_SKIP_DOTENV':'1'})['DEEPSEEK_API_KEY'])
            (root/'.env.local').unlink()
            self.assertIsNone(self.check_loaders(root,{})['DEEPSEEK_API_KEY'])

    def test_custom_tool_file_does_not_load_project_private_env(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,{},clear=True):
            root=Path(tmp)
            (root/'custom.env').write_text('SAFE=yes\n')
            (root/'.env.local').write_text('DEEPSEEK_API_KEY=synthetic-test-only\n')
            with patch.object(local,'ENV_LOCAL_PATH',root/'.env.local'):
                local.load_dotenv(root/'custom.env')
            self.assertEqual(os.environ['SAFE'],'yes')
            self.assertNotIn('DEEPSEEK_API_KEY',os.environ)

    def test_auth_failure_is_reported_without_another_model_call(self):
        import json
        from unittest.mock import MagicMock
        from services.public_errors.jobs import persist_job_error
        repo=MagicMock()
        repo.get_by_job_id.return_value={'status':'FAILED','error_code':'DSH_PROVIDER_AUTH_FAILED','version':3}
        conn=repo.psycopg.connect.return_value.__enter__.return_value
        conn.execute.return_value.fetchone.return_value=('job',)
        with patch('services.public_errors.jobs.explain',side_effect=AssertionError('no model')):
            persist_job_error(repo,'job')
        payload=json.loads(conn.execute.call_args_list[0].args[1][0])
        self.assertEqual(payload['code'],'DSH_PROVIDER_AUTH_FAILED')
        self.assertIn('认证失败',payload['message'])
