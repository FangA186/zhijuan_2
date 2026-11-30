"""Actual isolated SDK handshake, then shutdown. Never sends session/prompt."""
import json
import tempfile
from datetime import datetime,timezone,timedelta
from pathlib import Path
from types import SimpleNamespace
from services.agent_runtime.dsh.adapter import DshAgentAdapter
from services.agent_runtime.dsh.launch import launch_client

out=Path(__file__).parent
adapter=DshAgentAdapter(base_url='http://127.0.0.1:9',api_key='nonsecret-offline-probe')
request=SimpleNamespace(role='material_understanding',material_paths=(),max_iterations=0,
 deadline_utc=(datetime.now(timezone.utc)+timedelta(seconds=45)).isoformat())
with tempfile.TemporaryDirectory(prefix='office-probe-') as ws:
 client=launch_client(adapter,request,ws)
 try:
  client.start()
  result=client.initialize(timeout=30)
  facts={'initialized':True,'server':result,'upstream_requests':client.provider_proxy.requests,
         'sent_prompt':False}
  assert client.provider_proxy.requests==0
  (out/'initialize.json').write_text(json.dumps(facts,ensure_ascii=False,indent=2))
  print('isolated_initialize_OK; provider_requests=0; prompt_sent=false')
 finally:
  client.shutdown()
