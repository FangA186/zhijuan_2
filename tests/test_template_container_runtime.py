"""No Docker/model calls: immutable lease recovery and minimal container grants."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from uuid import uuid4

from services.template_search import container_runtime as runtime
from services.template_search.container_lease import ContainerLease, lease_directory, load
from services.template_search.container_profile import profile
from services.template_search.container_manifest import verify, MARKER


class TemplateContainerRuntimeTests(unittest.TestCase):
    def test_private_lease_recovery_never_starts_a_second_runtime(self):
        with tempfile.TemporaryDirectory() as directory, \
                patch.dict(os.environ, {'ZHIJUAN_TEMPLATE_LEASE_DIR': directory}):
            job = str(uuid4())
            lease = ContainerLease(job, 'http://127.0.0.1:1234/p/template_search', 'SECRET_API',
                                   'owned-container', 0, 1235, 'SECRET_MCP', 'READY')
            lease.save()
            self.assertEqual((lease_directory(job) / 'lease.json').stat().st_mode & 0o777, 0o600)
            self.assertNotIn('SECRET', repr(load(job)))
            with patch.object(runtime, '_start_container') as create:
                self.assertEqual(runtime.start(job).container_id, 'owned-container')
                create.assert_not_called()
            lease.state = 'STARTUP_FAILED'
            lease.save()
            with self.assertRaises(RuntimeError):
                runtime.start(job)

    def test_profile_has_only_scoped_tools_and_no_memory_or_retries(self):
        config = profile('deepseek-flash', 1234, 'private-token')
        self.assertEqual(config['platform_toolsets']['api_server'], ['zhijuan_search'])
        self.assertEqual(config['agent'], {'max_turns': 14, 'api_max_retries': 0,
                                         'auto_recovery_cycles': 0, 'reasoning_effort': False})
        self.assertFalse(config['memory']['memory_enabled'])
        server = config['mcp_servers']['zhijuan_search']
        self.assertEqual(server['tools']['include'], ['web_search', 'web_read'])
        self.assertNotIn('DATABASE_URL', str(config))
        self.assertNotIn('DEEPSEEK_API_KEY', str(config))

    def test_lease_cannot_escape_or_kill_an_unowned_container(self):
        with self.assertRaises(ValueError):
            lease_directory('../../outside')
        lease = ContainerLease(str(uuid4()), '', 'api-secret', 'existing-author', 0, 1, 'mcp-secret')
        with patch('services.template_search.container_lease.docker', return_value='different-job') as docker:
            with self.assertRaises(RuntimeError):
                lease.stop()
            self.assertEqual(docker.call_count, 1)

    def test_native_registry_requires_both_tools_and_no_builtin_tools(self):
        lease = ContainerLease(str(uuid4()), 'http://127.0.0.1:1', 'secret', 'owned', 0, 1, 'secret')
        with patch('services.template_search.container_manifest.httpx.Client') as client, \
                patch('services.template_search.container_manifest.docker') as docker, \
                patch.object(lease, 'save'):
            response = client.return_value.__enter__.return_value.get.return_value
            response.json.return_value = {'data': [{'name': 'terminal', 'enabled': False}]}
            docker.return_value = MARKER + '["mcp__zhijuan_search__web_read","mcp__zhijuan_search__web_search"]'
            verify(lease)
            self.assertEqual(len(lease.verified_mcp_tools), 2)
            docker.return_value = MARKER + '["mcp__zhijuan_search__web_read"]'
            with self.assertRaises(RuntimeError):
                verify(lease)
            response.json.return_value = {'data': [{'name': 'terminal', 'enabled': True}]}
            with self.assertRaises(RuntimeError):
                verify(lease)


if __name__ == '__main__':
    unittest.main()
