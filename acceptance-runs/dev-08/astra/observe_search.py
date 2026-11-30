"""Read-only observation of an already admitted isolated template-search job."""
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import urllib.request

job_id, prefix = sys.argv[1:3]
assert len(job_id) == 36 and prefix.startswith("live-search-")
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
url = "http://127.0.0.1:8018/v1/exams/template-search/jobs/" + job_id
with opener.open(url, timeout=30) as response:
    job = json.load(response)
    status = response.status
now = datetime.now(timezone.utc)
record = {"executor": "GPT-6-Astra", "read_only": True, "observed_at": now.isoformat(),
          "http_status": status, "job": job}
path = Path(__file__).resolve().parent / f"{prefix}-get-{now:%Y%m%dT%H%M%S}.json"
path.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n")
print(json.dumps({"job_id": job_id, "status": job["status"], "progress": job["progress"],
    "error": job.get("error"), "tool_calls": [{"kind": x["kind"], "status": x["status"]}
                                               for x in job.get("tool_calls", [])],
    "candidates": [{"id": x["template_id"], "complete": x["complete"],
                    "source_region": x["source_region"], "blocking": [r["code"] for r in x["review_items"] if r["blocking"]]}
                   for x in job.get("candidates", [])]}, ensure_ascii=False))
