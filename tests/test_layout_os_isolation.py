"""Actual OS sandbox permits scratch work but denies sibling files and writes."""
import json
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
from unittest import TestCase
from services.agent_runtime.dsh.process_policy import command_environment


class OSIsolation(TestCase):
    def test_image_directory_resolution_does_not_grant_sibling_access(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);workspace=root/'workspace';workspace.mkdir()
            home=root/'home';home.mkdir();materials=workspace/'materials';materials.mkdir()
            original=materials/'source';original.write_text('read-only-source')
            other=root/'another-session';other.write_text('forbidden-fixture')
            client=SimpleNamespace(restricted_workspace=True,cwd=str(workspace),dsh_home=str(home),
                dsh_bin='/usr/bin/true',base_url='http://127.0.0.1:1',api_key='synthetic')
            command,env=command_environment(client)
            code='''import pathlib,sys,json
scratch,original,other=map(pathlib.Path,sys.argv[1:])
scratch.write_text('allowed')
result={'scratch':scratch.read_text()=='allowed','source':original.read_text()=='read-only-source'}
for key,path,mode in [('read_other',other,'r'),('write_source',original,'w')]:
 try:
  with path.open(mode): pass
  result[key]=False
 except PermissionError: result[key]=True
print(json.dumps(result))
'''
            probe=subprocess.run(command[:3]+['/usr/bin/python3','-c',code,str(workspace/'edit'),str(original),str(other)],
                cwd=workspace,env=env,text=True,capture_output=True,timeout=15)
            self.assertEqual(probe.returncode,0,probe.stderr)
            self.assertEqual(json.loads(probe.stdout),{'scratch':True,'source':True,'read_other':True,'write_source':True})
