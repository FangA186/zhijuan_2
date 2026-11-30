"""Read-only metadata judgment; no provider calls, replay, or ledger/job writes."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from services.api import settings  # Trusted loader; credentials are never emitted.
import psycopg
from psycopg.conninfo import conninfo_to_dict, make_conninfo

OUT = Path(__file__).resolve().parent
JOB = "72281677-efec-49aa-8c41-74dec85705b0"
RUN = "run_807149b9f1bf475b86ca6f93805a6aa5"
target = OUT / "planning-828-independent-decision.json"
assert not target.exists(), "Preserve earlier evidence"
schema_evidence = json.loads((OUT / "planning-828-schema-independent.json").read_text())
probe = json.loads((ROOT / "acceptance-runs/dev-08/generation/planner-schema-probe-01.json").read_text())
historical = subprocess.check_output(["git", "show", "5dca92dbc0623998aae37f8bffeb4d013e104879:tools/deepseek_json_contract.py"], cwd=ROOT)
assert hashlib.sha256(historical).hexdigest() == schema_evidence["historical_converter_sha256"]
assert probe["schema_sha256"] == schema_evidence["schema_hashes"]["default_sorted"]
assert probe["http_status"] == 400 and schema_evidence["difficulty_schema"] == {"enum": ["basic", "medium", "advanced"]}
native_script = '''import json,sqlite3,yaml
c=sqlite3.connect("file:/state/runs_idempotency.db?mode=ro",uri=True)
row=c.execute("SELECT run_id,json_extract(status_json,'$.status'),json_extract(status_json,'$.completed'),json_extract(status_json,'$.partial'),json_extract(status_json,'$.error'),json_extract(status_json,'$.usage'),length(json_extract(status_json,'$.output')) FROM run_idempotency WHERE run_id=?",("run_807149b9f1bf475b86ca6f93805a6aa5",)).fetchone()
config=yaml.safe_load(open("/etc/hermes-solver/config.yaml"))
agent=config.get("agent",{})
print(json.dumps({"native_run":dict(zip(("run_id","status","completed","partial","error","usage","output_length"),row)),"profile":{"agent":{k:agent.get(k) for k in ("max_turns","api_max_retries","auto_recovery_cycles")},"mcp_server_names":list((config.get("mcp_servers") or {}).keys()),"platform_toolsets":config.get("platform_toolsets",[])}}))
'''
native = json.loads(subprocess.check_output(["docker", "exec", "zhijuan-workflow-20260922-live-author-hermes-1", "python", "-c", native_script]))
params = conninfo_to_dict(os.environ["DATABASE_URL"])
assert params["host"] in ("127.0.0.1", "localhost") and params["dbname"] == "zhijuan_local"
params["dbname"] = "zhijuan_dev08_acceptance_20260930"
with psycopg.connect(make_conninfo(**params)) as conn:
    assert conn.execute("SELECT current_database()").fetchone()[0] == params["dbname"]
    row = conn.execute("SELECT snapshot->>'job_id',snapshot->>'run_id',snapshot->>'status',snapshot->>'error',snapshot->>'request_key',snapshot->'budget' FROM generation_jobs WHERE snapshot->>'job_id'=%s", (JOB,)).fetchone()
    job = dict(zip(("job_id", "run_id", "status", "error", "request_key", "budget"), row))
    pending_outbox = conn.execute("SELECT count(*) FROM generation_job_outbox WHERE job_id=%s AND dispatched_at IS NULL", (JOB,)).fetchone()[0]
with sqlite3.connect("file:/tmp/zhijuan-workflow-20260922/budget/acceptance.sqlite?mode=ro", uri=True) as conn:
    row = conn.execute("SELECT id,status,created_at,updated_at,http_status,prompt_tokens,completion_tokens,total_tokens,provider_request_id,reserved_cny FROM reservations WHERE id=828").fetchone()
    ledger = dict(zip(("id", "status", "created_at", "updated_at", "http_status", "prompt_tokens", "completion_tokens", "total_tokens", "provider_request_id", "reserved_cny"), row))
    recent = conn.execute("SELECT id,status FROM reservations WHERE id>=827 ORDER BY id").fetchall()
    unknown_ids = [row[0] for row in conn.execute("SELECT id FROM reservations WHERE status IN ('UNKNOWN','RESERVED') ORDER BY id")]
checks = {"exact_historical_bad_contract_reproduced": True,
    "native_terminal_failed_no_output": native["native_run"]["status"] == "failed" and not native["native_run"]["partial"] and native["native_run"]["output_length"] is None,
    "same_run_and_job": job["run_id"] == RUN and native["native_run"]["run_id"] == RUN,
    "no_pending_dispatch": pending_outbox == 0,
    "no_native_auto_retry": native["profile"]["agent"] == {"max_turns": 1, "api_max_retries": 0, "auto_recovery_cycles": 0},
    "no_native_tool_servers": not native["profile"]["mcp_server_names"],
    "billing_unknown_preserved": ledger["status"] == "UNKNOWN" and ledger["http_status"] is None and ledger["total_tokens"] is None and ledger["reserved_cny"] == 1,
    "no_new_business_reservation": recent == [(827, "NOT_DISPATCHED"), (828, "UNKNOWN")]}
passed = all(checks.values())
record = {"executor": "GPT-6-Astra", "observed_at": datetime.now(timezone.utc).isoformat(),
    "status": "PASS" if passed else "REVIEW", "classification": "BUSINESS_FAILED_CONTRACT_INVALID_BILLING_UNKNOWN" if passed else "UNRESOLVED",
    "application_verified": False, "model_calls": 0, "job_or_ledger_mutations": False,
    "checks": checks, "native": native, "job": job, "ledger": ledger, "pending_outbox": pending_outbox,
    "preserved_unknown_ids": unknown_ids, "schema_evidence": "planning-828-schema-independent.json",
    "official_source": "https://api-docs.deepseek.com/guides/tool_calls/",
    "judgment": "Business-only FAILED is justified by the terminal failed native run with no output, zero retries/pending dispatch, and independently proven invalid contract. The precise original HTTP status and provider-side billing remain unknown. The schema explanation is an evidence-based inference; the diagnostic HTTP 400 is not the original response.",
    "required_audit": ["Preserve original RECONCILING/error and reservation/run/job correlation", "Keep ledger 828 UNKNOWN and reserved amount; retain original HTTP status, request ID and usage as null", "Never replay this run automatically; a repaired-contract round must be an explicit teacher action", "Do not count diagnostic probe 200 or this failure decision as Hermes planning success"]}
target.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n")
print(json.dumps({"status": record["status"], "classification": record["classification"], "checks": checks}, ensure_ascii=False))
