"""Register the Word sample offline (local bundle build, no parse job / no model call),
then drive the real reference-layout prepare endpoint.

Usage: .venv/bin/python /tmp/word-sample-register.py <docx_path>
Prints the created session_id and template_id as JSON on success.
"""
import base64
import io
import json
import sys
import urllib.request
import uuid

sys.path.insert(0, "/Users/fangzengxing/zhijuan_spec_v1_4")

import os

for line in open("/Users/fangzengxing/zhijuan_spec_v1_4/.env"):
    line = line.strip()
    if line and not line.startswith("#") and "=" in line:
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip())

from services.template_documents.repository import TemplateDocumentRepository
from services.template_documents.source_bundle import prepare_source_bundle
from services.template_search.storage import TemplateFileStore, validate_files

API = "http://127.0.0.1:8000/v1/workbench"
STAMP = uuid.uuid4().hex[:12]


def api(path, payload=None, key=None):
    request = urllib.request.Request(API + path, method="POST" if payload is not None else "GET")
    request.add_header("Content-Type", "application/json")
    if key:
        request.add_header("Idempotency-Key", key)
    body = json.dumps(payload).encode() if payload is not None else None
    with urllib.request.urlopen(request, body, timeout=60) as response:
        return json.loads(response.read())


docx_path = sys.argv[1]
data = open(docx_path, "rb").read()

session = api("/sessions", {}, key=f"dev11-word-session-{STAMP}")
session_id = session["session_id"]
target_version = session["version"]
print(json.dumps({"step": "session", "session_id": session_id, "version": target_version}), flush=True)

template_id, source_revision = str(uuid.uuid4()), str(uuid.uuid4())
store = TemplateFileStore()
prepared = validate_files([("语文试卷word版.docx", data)])
bundle = prepare_source_bundle(prepared, template_id, store)
refs = bundle["assets"] if "assets" in bundle else []
originals = [a for a in bundle.get("assets", []) if a.get("role") == "original"]
assert originals, "bundle has no original assets"
file_refs = [{"asset_id": a["asset_id"], "filename": a["filename"], "media_type": a["media_type"],
              "storage_key": a["storage_key"], "sha256": a["sha256"], "role": "original"} for a in originals]
snapshot = {"template_id": template_id, "template_version": 1, "structure_version": 1,
            "source_kind": "upload", "target_region": None, "source_region": None,
            "curriculum": None, "purpose": None, "file_refs": file_refs, "structure": {},
            "complete": False, "confirmation_id": None, "source_revision": source_revision}
draft = {"template_id": template_id, "draft_version": 1, "document": {"blocks": []}, "complete": False}

repository = TemplateDocumentRepository()
with repository.psycopg.connect(repository.dsn) as conn, conn.transaction():
    conn.execute("INSERT INTO exam_templates(template_id,current_version,source_kind,search_job_id) VALUES (%s,1,'upload',NULL)",
                 (template_id,))
    conn.execute("INSERT INTO exam_template_versions(template_id,template_version,structure_version,snapshot) VALUES (%s,1,1,%s::jsonb)",
                 (template_id, json.dumps(snapshot, ensure_ascii=False)))
    conn.execute("INSERT INTO exam_template_document_sources(template_id,source_revision,source_bundle) VALUES (%s,%s,NULL)",
                 (template_id, source_revision))
    conn.execute("INSERT INTO exam_template_document_drafts(template_id,draft_version,document) VALUES (%s,1,%s::jsonb)",
                 (template_id, json.dumps(draft, ensure_ascii=False)))
    conn.execute("INSERT INTO exam_template_private_answers(template_id,draft_version,answers) VALUES (%s,1,%s::jsonb)",
                 (template_id, json.dumps({"answers": [], "unclassified": []}, ensure_ascii=False)))
    for ref in file_refs:
        file = {"id": ref["asset_id"], "kind": "original", "name": ref["filename"], "version": None,
                "status": "READY", "media_type": ref["media_type"], "template_id": template_id}
        conn.execute("INSERT INTO workbench_files(file_id,session_id,kind,file) VALUES (%s,%s,'original',%s::jsonb)",
                     (ref["asset_id"], session_id, json.dumps(file, ensure_ascii=False)))
    state = (conn.execute("SELECT version,snapshot FROM workbench_sessions WHERE session_id=%s FOR UPDATE",
                          (session_id,)).fetchone())
    conn.execute("UPDATE workbench_sessions SET version=version+1,snapshot=%s::jsonb,updated_at=now() WHERE session_id=%s",
                 (json.dumps(state[1], ensure_ascii=False), session_id))
assert repository.save_source_bundle(template_id, source_revision, bundle), "bundle save failed"
print(json.dumps({"step": "registered", "template_id": template_id,
                  "bundle_assets": len(bundle.get("assets", [])),
                  "bundle_pages": len(bundle.get("pages", [])),
                  "bundle_complete": bundle.get("complete")}), flush=True)

current = api(f"/sessions/{session_id}")
prepared_snapshot = api(f"/sessions/{session_id}/reference-layout/prepare",
                        {"template_id": template_id, "target_version": current["version"]},
                        key=f"dev11-word-prepare-{STAMP}")
layout = prepared_snapshot.get("state", {}).get("reference_layout") or {}
print(json.dumps({"step": "prepare", "job": (layout.get("job_id") or "")[:8],
                  "status": layout.get("job_status")}), flush=True)
print(json.dumps({"session_id": session_id, "template_id": template_id}))
