import tempfile
from pathlib import Path
from unittest import TestCase
from services.agent_runtime.dsh.tool_policy import prepare_tool_policy
from services.agent_runtime.dsh.prompt import build_instructions
from tests.test_dsh_adapter import _req


class ReviewerTools(TestCase):
    def test_reviewer_has_native_file_tools_without_conversion_or_shell(self):
        with tempfile.TemporaryDirectory() as directory:
            policy=prepare_tool_policy(directory,'layout_visual_reviewer',Path(directory)/'workspace')
            text=Path(policy.patch_path).read_text()
            for name in ('tool-bash','tool-skill','workspace-dependencies','skill-office','tool-web'):
                self.assertIn(f'- id: {name}\n  disabled: true',text)
            self.assertNotIn('- id: tool-fs\n  disabled: true',text)
            self.assertEqual(policy.sandbox_mode,'workspace-write')
        instructions=build_instructions(_req(role='layout_visual_reviewer'),{})
        self.assertIn('native write tool',instructions)
        self.assertNotIn('Do not call any tools',instructions)
