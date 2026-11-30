import sqlite3
from types import SimpleNamespace
from pathlib import Path
from unittest.mock import Mock, patch
from tests.test_live_budget_receipts import provision_ledger, parser_body
from tools.live_budget_ledger import reserve, record_result
from tools.live_budget_receipts import bind_receipt, read_receipt
from tools.live_budget_stream_receipts import write_terminal_observation
from services.hermes_adapter.budget_receipt import attach_budget_receipt
from reference_code.adapter_contract import RunResult


def test_terminal_evidence_preserves_old_unknown_cost_and_reservation(tmp_path):
    ledger=tmp_path/'ledger.sqlite';provision_ledger(ledger)
    with patch.dict('os.environ', {'ZHIJUAN_GPT_MODEL_ID':'gpt-5.6-sol'}):
        rid=reserve(ledger);bind_receipt(ledger,rid,parser_body('task-1'));record_result(ledger,rid,'UNKNOWN',200)
        with sqlite3.connect(ledger) as db:
            before=db.execute('select * from reservations').fetchone()
            write_terminal_observation(db,rid,{'terminal_event':'response.failed','finish_reason':'failed'})
            after=db.execute('select * from reservations').fetchone()
            assert before==after
        receipt=read_receipt(ledger,'task-1')
    assert receipt['status']=='UNKNOWN' and receipt['usage_status']=='unknown'
    assert receipt['execution_status']=='FAILED'
    request=SimpleNamespace(role='template_parser',task_ref='task-1',model_id='gpt-5.6-sol')
    settings=SimpleNamespace(budget_internal_url='http://relay',budget_proxy_token='fake')
    response=Mock(status_code=200);response.json.return_value=receipt
    result=attach_budget_receipt(request,RunResult('UNKNOWN',None,(),{},'OLD_UNKNOWN'),settings=settings,http_get=lambda *a,**k:response)
    assert result.status=='FAILED' and result.payload is None and result.usage=={}
    assert result.error_code=='HERMES_PROVIDER_TERMINAL_FAILED'


def test_missing_terminal_never_resolves_unknown():
    request=SimpleNamespace(role='planner',task_ref='plan-1',model_id='gpt-5.6-sol')
    settings=SimpleNamespace(budget_internal_url='http://relay',budget_proxy_token='fake')
    response=Mock(status_code=200)
    response.json.return_value={'task_ref':'plan-1','role':'planner','model':'gpt-5.6-sol','status':'UNKNOWN','usage':None}
    result=attach_budget_receipt(request,RunResult('FAILED',None,(),{},'HERMES_FAILED'),settings=settings,http_get=lambda *a,**k:response)
    assert result.status=='UNKNOWN' and result.usage=={}
