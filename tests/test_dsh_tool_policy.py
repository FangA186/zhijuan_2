import tempfile
import unittest
from pathlib import Path

from services.agent_runtime.dsh.tool_policy import prepare_tool_policy


def fake_runtime(root):
    resources = Path(root) / "Resources"
    binary = resources / "runtime" / "cli" / "bin" / "dsh"
    node = resources / "runtime" / "primary-runtime" / "dependencies" / "node" / "bin" / "node"
    assets = resources / "runtime" / "office-skills"
    cli = resources / "app.asar.unpacked" / "dsh" / "node_modules" / "@deepseek-ai" / "libreoffice-kit" / "lib" / "cli.js"
    for file in (binary, node, cli):
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text("stub", encoding="utf-8")
    for skill in ('office', 'office-docx', 'office-pptx', 'office-xlsx'):
        folder = assets / skill
        folder.mkdir(parents=True)
        (folder / 'SKILL.md').write_text('---\nname: ' + skill + '\ndescription: fixture\n---')
    return binary


class DshToolPolicyTests(unittest.TestCase):
    def test_error_profile_patch_disables_tool_providers(self):
        with tempfile.TemporaryDirectory() as tmp:
            policy = prepare_tool_policy(tmp, "error_explainer")
            patch = Path(policy.patch_path)
            self.assertEqual(patch, (Path(tmp) / "cordis.patch.yml").resolve())
            text = patch.read_text(encoding="utf-8")
            self.assertIn("- id: tool-fs\n  disabled: true", text)
            self.assertIn("- id: tool-web\n  disabled: true", text)
            self.assertNotIn("sandbox-policy", text)
            self.assertGreaterEqual(len(policy.disabled_tool_ids), 16)

    def test_material_profile_keeps_office_tools_with_scratch_write(self):
        with tempfile.TemporaryDirectory() as tmp:
            scratch = Path(tmp) / "scratch"
            binary = fake_runtime(Path(tmp) / "bundle")
            policy = prepare_tool_policy(tmp, "material_understanding", scratch, binary)
            text = Path(policy.patch_path).read_text(encoding="utf-8")
            self.assertEqual(policy.sandbox_mode, "workspace-write")
            self.assertIn("- id: sandbox-policy\n  config:\n    mode: workspace-write", text)
            self.assertIn(f"workspaceRoot: '{scratch.resolve()}'", text)
            self.assertNotEqual(Path(policy.patch_path).parent, scratch.resolve())
            self.assertNotIn("- id: tool-fs\n  disabled: true", text)
            self.assertNotIn("- id: tool-fs-search\n  disabled: true", text)
            self.assertIn("- id: tool-web\n  disabled: true", text)
            self.assertNotIn("- id: tool-bash\n  disabled: true", text)
            self.assertNotIn("- id: tool-skill\n  disabled: true", text)
            self.assertIn("- id: skill-office\n  disabled: false", text)
            self.assertIn("- id: workspace-dependencies\n  disabled: false", text)

    def test_rejects_unsupported_or_existing_home(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                prepare_tool_policy(tmp, "author")
            prepare_tool_policy(tmp, "error_explainer")
            with self.assertRaises(FileExistsError):
                prepare_tool_policy(tmp, "error_explainer")


if __name__ == "__main__":
    unittest.main()
