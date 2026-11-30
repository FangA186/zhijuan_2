"""Reconcile terminal native metadata without reading model outputs or reasoning."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from services.api import settings
import psycopg
from psycopg.conninfo import conninfo_to_dict, make_conninfo

JOB = sys.argv[1] if len(sys.argv) > 1 else "5e68b7e3-79d7-40b8-8fe7-cf03598e6ef2"
OUT = Path(__file__).resolve().parent / (sys.argv[2] if len(sys.argv) > 2 else "chinese-generation-01-independent-native-usage.json")
assert not OUT.exists()
params = conninfo_to_dict(os.environ["DATABASE_URL"])
assert params["host"] in {"127.0.0.1", "localhost"} and params["dbname"] == "zhijuan_local"
params["dbname"] = "zhijuan_dev08_acceptance_20260930"
with psycopg.connect(make_conninfo(**params)) as conn:
    rows = conn.execute("""SELECT slot.key,role.key,role.value->>'run_id',role.value->>'state',role.value->'usage'
        FROM generation_jobs j CROSS JOIN LATERAL jsonb_each(j.snapshot->'run_refs') slot
        CROSS JOIN LATERAL jsonb_each(slot.value) role WHERE j.snapshot->>'job_id'=%s
        ORDER BY slot.key,role.key""", (JOB,)).fetchall()
assert rows, "No run records found; zero records cannot pass reconciliation"
native_rows = []
for role_group in ("author", "solver"):
    group = [row for row in rows if row[2] and (row[1].startswith("solver") == (role_group == "solver"))]
    ids = [row[2] for row in group]
    source = '''import json,sqlite3,sys
ids=json.loads(sys.argv[1]);c=sqlite3.connect("file:/state/runs_idempotency.db?mode=ro",uri=True)
result=[]
for run in ids:
 row=c.execute("SELECT run_id,json_extract(status_json,'$.status'),json_extract(status_json,'$.completed'),json_extract(status_json,'$.partial'),json_extract(status_json,'$.usage') FROM run_idempotency WHERE run_id=?",(run,)).fetchone()
 result.append(row)
print(json.dumps(result))
'''
    container = f"zhijuan-workflow-20260922-live-{role_group}-hermes-1"
    native_rows.extend(json.loads(subprocess.check_output(["docker", "exec", container, "python", "-c", source, json.dumps(ids)])))
by_id = {row[0]: row for row in native_rows if row}
records = []
for slot, phase, run_id, state, persisted_usage in rows:
    native = by_id.get(run_id)
    usage = json.loads(native[4]) if native and isinstance(native[4], str) else native[4] if native else None
    records.append({"slot_id": slot, "phase": phase, "run_id": run_id,
        "persisted_state": state, "persisted_usage": persisted_usage,
        "native_status": native[1] if native else None, "native_completed": bool(native[2]) if native else None,
        "native_partial": bool(native[3]) if native else None, "native_usage": usage})
known = [r for r in records if isinstance(r["native_usage"], dict) and isinstance(r["native_usage"].get("total_tokens"), int)]
total = sum(r["native_usage"]["total_tokens"] for r in known)
missing_events = [r["run_id"] for r in known if not r["persisted_usage"]]
result = {"executor": "GPT-6-Astra", "observed_at": datetime.now(timezone.utc).isoformat(), "job_id": JOB,
    "status": "PASS" if len(known) == len(records) else "REVIEW", "application_verified": False,
    "native_run_count": len(records), "all_native_usage_available": len(known) == len(records),
    "all_native_runs_terminal": all(r["native_status"] in {"completed", "failed", "cancelled"} for r in records),
    "total_tokens_reconciled_from_native_metadata": total, "missing_persisted_usage_events": missing_events,
    "runs": records, "model_calls": 0, "job_or_ledger_mutations": False, "read_model_output_or_reasoning": False,
    "limitation": "Read-only independent total. The historical product job still honestly reports PARTIAL_UNKNOWN; no event or job was rewritten."}
OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
print(json.dumps({k: v for k, v in result.items() if k != "runs"}, ensure_ascii=False))
