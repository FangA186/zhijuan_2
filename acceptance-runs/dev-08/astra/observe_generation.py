"""Read only safe current generation progress; do not persist question/answer text."""
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import urllib.request

api = "http://127.0.0.1:8018/v1/exams/current/generation-jobs/current"
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
with opener.open(api, timeout=20) as response:
    value = json.load(response)
keys = ("job_id", "status", "version", "revision", "spec_revision", "started_at", "updated_at",
        "tokens_used", "tokens_used_known", "usage_status", "estimated_cost_cny", "total_slots", "completed_slots")
result = {key: value.get(key) for key in keys}
result.update(executor="GPT-6-Astra", observed_at=datetime.now(timezone.utc).isoformat(),
    slots=[{key: slot.get(key) for key in ("slot_id", "kind", "status", "order", "section_id", "score_x100", "material_group_id")}
           for slot in value.get("slots", [])])
output = Path(__file__).resolve().parent / sys.argv[1]
assert not output.exists()
output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
print(json.dumps(result, ensure_ascii=False))
