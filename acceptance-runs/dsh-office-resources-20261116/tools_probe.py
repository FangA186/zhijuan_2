"""No model: verify bundled skills and Word reading inside the real OS sandbox."""
import json,subprocess,tempfile,os
from pathlib import Path
from types import SimpleNamespace
from docx import Document
from services.agent_runtime.dsh.process_policy import command_environment
from services.agent_runtime.dsh.office_runtime import office_configuration,SKILLS

with tempfile.TemporaryDirectory(prefix='office-tools-') as tmp:
 root=Path(tmp).resolve();home=root/'home';home.mkdir();ws=root/'ws';ws.mkdir()
 materials=ws/'materials';materials.mkdir();source=materials/'sample.docx'
 doc=Document();doc.add_paragraph('Synthetic Office read check');doc.save(source)
 client=SimpleNamespace(cwd=str(ws),dsh_home=str(home),restricted_workspace=True,
  dsh_bin='/Applications/DeepSeek Harness.app/Contents/Resources/runtime/cli/bin/dsh',
  base_url='http://127.0.0.1:9',api_key=None)
 command,env=command_environment(client)
 runtime,assets=office_configuration(client.dsh_bin)
 electron='/Applications/DeepSeek Harness.app/Contents/MacOS/DeepSeek Harness'
 script='const fs=require("fs"); const root='+json.dumps(str(assets))+'; console.log(JSON.stringify('+json.dumps(SKILLS)+'.map(s=>fs.readFileSync(root+"/"+s+"/SKILL.md","utf8").includes("name:"))))'
 result=subprocess.run(command[:3]+[electron,'-e',script],env={**env,'ELECTRON_RUN_AS_NODE':'1'},capture_output=True,text=True,timeout=15)
 assert result.returncode==0,(result.returncode,result.stderr[-500:])
 assert json.loads(result.stdout)==[True]*4
 script="""from docx import Document
from pathlib import Path
assert Document('materials/sample.docx').paragraphs[0].text=='Synthetic Office read check'
for path,mode in [('materials/sample.docx','wb'),('/Users/fangzengxing/zhijuan_spec_v1_4/AGENTS.md','rb')]:
 try:
  with open(path,mode): pass
 except PermissionError: pass
 else: raise AssertionError('isolation failure')
print('word_read_OK; materials_write_DENIED; unrelated_read_DENIED')
"""
 result=subprocess.run(command[:3]+[str(runtime/'dependencies/python/bin/python3'),'-c',script],cwd=ws,env=env,capture_output=True,text=True,timeout=15)
 assert result.returncode==0,(result.returncode,result.stderr[-700:])
 print('packaged_skills_read_OK; '+result.stdout.strip())
