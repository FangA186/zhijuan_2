"""Retry a failed reference upload from the bytes already stored, without asking the teacher to re-upload."""
from __future__ import annotations

from services.template_documents.repository import TemplateDocumentRepository
from services.template_search.storage import TemplateFileStore
from .uploads import upload_structure


def _failed_uploads(session_id):
    from services.workbench.repository import WorkbenchRepository
    repo = WorkbenchRepository()
    with repo.psycopg.connect(repo.dsn) as conn:
        rows = conn.execute(
            "SELECT snapshot FROM generation_jobs WHERE snapshot->>'workbench_session_id'=%s "
            "AND snapshot->>'job_kind'='template_parse' AND snapshot->>'status'='FAILED' "
            "ORDER BY snapshot->>'created_at' DESC LIMIT 5", (session_id,)).fetchall()
    return [row[0] for row in rows]


def _stored_files(template_id):
    """Read originals back from the source bundle, in upload order."""
    bundle = TemplateDocumentRepository().get_source_bundle(template_id) or {}
    store = TemplateFileStore()
    refs = [asset for asset in bundle.get("assets", [])
            if asset.get("role") == "original" and asset.get("source_purpose") in {None, "template"}]
    refs += [asset for group in (bundle.get("supplementary") or {}).get("groups") or []
             for asset in group.get("assets", [])
             if asset.get("role") == "original" and asset.get("source_purpose") == "supplementary"]
    files = []
    for asset in refs:
        files.append((asset["filename"], store.read(asset["storage_key"]), asset.get("source_purpose")))
    return files


def retry_failed_upload(session_id, idempotency_key):
    from .repository import WorkbenchConflict, WorkbenchRepository
    from .snapshot import snapshot
    repo = WorkbenchRepository()
    session = repo.get(session_id)
    if not session:
        raise ValueError("工作会话不存在")
    failed = _failed_uploads(session_id)
    if not failed:
        raise ValueError("没有可重试的失败上传")
    job = failed[0]
    files = _stored_files(job["template_id"])
    if not files:
        raise ValueError("原件已不在，请重新上传")
    payload = [(name, data) for name, data, _ in files]
    template_indexes = [index for index, (_, _, purpose) in enumerate(files) if purpose in {None, "template"}]
    upload_structure(session_id, session["version"], payload, "retry:" + idempotency_key,
                     job.get("workbench_text") or "", structure_upload_indexes=template_indexes)
    _drop_failed_template(job["template_id"])
    return snapshot(session_id)


def _drop_failed_template(template_id):
    """The failed attempt is replaced by the retried upload; drop its empty scaffold."""
    from services.template_search.storage import TemplateFileStore
    from services.workbench.repository import WorkbenchRepository
    repo = WorkbenchRepository()
    with repo.psycopg.connect(repo.dsn) as conn, conn.transaction():
        for table in ("exam_template_versions", "exam_template_document_drafts", "exam_template_private_answers",
                      "exam_template_document_sources", "exam_templates"):
            try:
                conn.execute(f"DELETE FROM {table} WHERE template_id=%s", (template_id,))
            except Exception:
                continue
        conn.execute("DELETE FROM workbench_files WHERE file->>'template_id'=%s", (template_id,))
    TemplateFileStore().remove_template(template_id)
