"""Bundled skills support real ASAR packaging, reject empty/corrupt resources."""
import json
import struct
import tempfile
from pathlib import Path
from unittest import TestCase
from unittest.mock import Mock
from services.agent_runtime.dsh.office_runtime import (
    SKILLS, PACKAGE, OfficeResourcesUnavailable, office_configuration)
from services.agent_runtime.dsh.launch import checked_launch
from services.agent_runtime.dsh.tool_policy import prepare_tool_policy


def fake(root):
    resources=Path(root).resolve()/'Resources'
    binary=resources/'runtime/cli/bin/dsh'
    node=resources/'runtime/primary-runtime/dependencies/node/bin/node'
    for p in (binary,node):
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_text('fixture')
    return resources,binary


def pack(resources, missing=False):
    tree={'files':{}}
    body=b''
    for skill in SKILLS[:-1] if missing else SKILLS:
        data=f'---\nname: {skill}\ndescription: fixture\n---'.encode()
        entry=tree
        parts=f'{PACKAGE}/{skill}/SKILL.md'.split('/')
        for part in parts[:-1]:
            entry=entry.setdefault('files',{}).setdefault(part,{'files':{}})
        entry['files'][parts[-1]]={'offset':str(len(body)),'size':len(data)}
        body+=data
    raw=json.dumps(tree).encode()
    (resources/'app.asar').write_bytes(struct.pack('<IIII',4,8+len(raw),4+len(raw),len(raw))+raw+body)


class OfficeResources(TestCase):
    def test_asar_virtual_path_and_current_plugin_config(self):
        with tempfile.TemporaryDirectory() as tmp:
            resources,binary=fake(tmp);pack(resources)
            runtime,assets=office_configuration(binary)
            self.assertEqual(assets,resources/'app.asar'/PACKAGE)
            home=Path(tmp)/'home'
            policy=prepare_tool_policy(home,'material_understanding',Path(tmp)/'ws',binary)
            text=Path(policy.patch_path).read_text()
            self.assertIn(str(assets),text)
            self.assertIn('pythonEnvironment: workspace-dependencies',text)
            self.assertNotIn('cli:',text)
            self.assertNotIn('node:',text)

    def test_legacy_directory_must_contain_real_skill_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            resources,binary=fake(tmp)
            assets=resources/'runtime/office-skills';assets.mkdir()
            with self.assertRaises(OfficeResourcesUnavailable):office_configuration(binary)
            for skill in SKILLS:
                p=assets/skill/'SKILL.md';p.parent.mkdir()
                p.write_text(f'---\nname: {skill}\ndescription: fixture\n---')
            self.assertEqual(office_configuration(binary)[1],assets)

    def test_incomplete_archive_is_not_accepted(self):
        with tempfile.TemporaryDirectory() as tmp:
            resources,binary=fake(tmp);pack(resources,missing=True)
            with self.assertRaises(OfficeResourcesUnavailable):office_configuration(binary)

    def test_corrupt_archive_fails_without_extracting(self):
        with tempfile.TemporaryDirectory() as tmp:
            resources,binary=fake(tmp)
            (resources/'app.asar').write_bytes(b'bad header')
            with self.assertRaises(OfficeResourcesUnavailable):office_configuration(binary)
            self.assertFalse((resources/'app.asar.unpacked').exists())

    def test_preflight_failure_has_code_and_settles_reserved_budget(self):
        adapter=Mock();adapter._launch.side_effect=OfficeResourcesUnavailable('private path')
        request=Mock();budget=Mock()
        result=checked_launch(adapter,request,'workspace',budget,True)
        self.assertEqual(result.status,'FAILED')
        self.assertEqual(result.error_code,'DSH_OFFICE_RESOURCES_UNAVAILABLE')
        self.assertEqual(result.session_id,'')
        budget.settle.assert_called_once_with(request,result)

    def test_runtime_version_comes_from_manifest(self):
        from services.agent_runtime.dsh.office_runtime import bundled_version
        with tempfile.TemporaryDirectory() as tmp:
            resources,binary=fake(tmp)
            self.assertEqual(bundled_version(binary),'unknown')
            manifest=resources/'runtime/primary-runtime/runtime.json'
            manifest.write_text('{"desktopVersion":"0.2.2-rc.3"}')
            self.assertEqual(bundled_version(binary),'0.2.2-rc.3')
