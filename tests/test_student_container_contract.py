"""Exercise strict student schema from the exact proxy-mounted file set."""
import importlib.util
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch
import yaml

ROOT = Path(__file__).resolve().parents[1]


class StudentContainerContractTests(unittest.TestCase):
    def test_proxy_mounted_schema_dependencies_load_without_repository(self):
        compose = ROOT / 'infra/workflow-acceptance/compose.yaml'
        config = yaml.safe_load(compose.read_text())
        volumes = config['services']['budget-proxy']['volumes']
        with tempfile.TemporaryDirectory() as directory:
            container = Path(directory)
            for volume in volumes:
                source, target, *_ = volume.split(':')
                if not target.startswith('/app/'):
                    continue
                source = (compose.parent / source).resolve()
                self.assertTrue(source.is_file(), source.name)
                destination = container / target.lstrip('/')
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, destination)
            module_spec = importlib.util.spec_from_file_location('isolated_contract', container / 'app/deepseek_json_contract.py')
            module = importlib.util.module_from_spec(module_spec)
            module_spec.loader.exec_module(module)
            module.__file__ = '/app/deepseek_json_contract.py'
            def mapped_path(value):
                return container / str(value).lstrip('/')
            with patch.object(module, 'Path', side_effect=mapped_path):
                schema = module.output_schema('student_author')
            self.assertEqual(set(schema['properties']), {'public'})
            self.assertTrue((container / 'app/contracts/public-question.schema.json').is_file())
        author_volumes = config['services']['author-hermes']['volumes']
        self.assertIn('../../skills/student-question-author:/state/skills/student-question-author:ro', author_volumes)
