"""Dump why a native-template render was rejected: per paragraph, source vs candidate.

Usage: `.venv/bin/python acceptance-runs/dev21-six-paper-live-20261027/native_flow_diagnose.py <session_id> <job_id>`
Writes native-flow-diagnostic.json next to this file. Read-only: no model calls, no file registration.
"""
import io
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from docx import Document  # noqa: E402

from tools.local_runtime_config import load_dotenv  # noqa: E402

load_dotenv()
from services.api.repositories import PostgresJobRepository  # noqa: E402
from services.template_documents.repository import TemplateDocumentRepository  # noqa: E402
from services.template_search.storage import TemplateFileStore  # noqa: E402
from services.workbench.generated_paper import _student_docx  # noqa: E402
from services.workbench.repository import WorkbenchRepository  # noqa: E402
from services.workbench.student_workflow import render_context  # noqa: E402

OUT = Path(__file__).resolve().parent / "native-flow-diagnostic.json"


def main():
    session_id, job_id = sys.argv[1], sys.argv[2]
    repo = PostgresJobRepository()
    session = WorkbenchRepository(repo).get(session_id)
    job = repo.get_by_job_id(job_id)
    rows = repo.results(job_id)
    confirmed = (job.get("spec_snapshot") or {}).get("confirmed_template") or {}
    layout, source_docx = render_context(session, job, rows, confirmed)
    structure = session["state"]["structure"]
    bundle = TemplateDocumentRepository().get_source_bundle(structure["template_id"]) or {}
    original = next((a for a in bundle.get("assets", []) if a.get("role") == "original"), None)
    paragraphs = []
    if original:
        data = TemplateFileStore().read(original["storage_key"])
        paragraphs = [p.text for p in Document(io.BytesIO(data)).paragraphs]
    record = {"session_id": session_id, "job_id": job_id, "render": None, "failures": []}
    try:
        _student_docx(job, rows, layout, structure, source_docx)
        record["render"] = "PASS"
    except Exception as exc:  # noqa: BLE001 - diagnostic must report every failure shape
        report = getattr(exc, "report", None) or {}
        record["render"] = type(exc).__name__
        record["error"] = str(exc)
        record["regions"] = [{k: v for k, v in region.items() if k != "paragraph_ids"}
                             for region in report.get("regions") or []]
        for failure in report.get("failures") or []:
            item = dict(failure)
            ids = [p.get("paragraph_id") for p in failure.get("paragraph_ids") or []
                   if isinstance(p, dict)]
            item["paragraph_texts"] = []
            for pid in ids:
                try:
                    index = int(str(pid).split("-p")[-1]) - 1
                    text = paragraphs[index] if 0 <= index < len(paragraphs) else ""
                except (ValueError, TypeError):
                    text = ""
                item["paragraph_texts"].append({"paragraph_id": pid, "text": text[:200]})
            record["failures"].append(item)
    OUT.write_text(json.dumps(record, ensure_ascii=False, indent=2))
    print(json.dumps({"render": record["render"], "failures": len(record["failures"]),
                      "output": str(OUT)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
