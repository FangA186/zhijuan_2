"""Teacher upload, draft editing, and confirmation service."""
from __future__ import annotations

import hashlib
import json
from uuid import uuid4

from services.api.settings import settings
from services.template_documents.parser_selection import create_upload_with_parser
from services.template_search.storage import TemplateFileStore, validate_files
from services.curriculum.search_context import validate_search_context, validate_search_purpose
from services.regions import validate_region
from .contracts import document_assets, validate_document
from .draft_private import validate_teacher_draft
from .jobs import ParseJobRepository
from .repository import DraftConflict, TemplateDocumentRepository
from .validation import DocumentUnconfirmable, split_result, validate_confirmation
from services.workbench.source_reference_groups import preview_assets, preview_pages


class TemplateDocumentService:
    def __init__(self, repository=None, jobs=None, file_store=None):
        self.repository = repository or TemplateDocumentRepository()
        self.jobs = jobs or ParseJobRepository(self.repository.jobs)
        self.files = file_store or TemplateFileStore(settings.template_store_dir)

    def upload(self, files, *, target_region, source_region, curriculum, purpose, idempotency_key):
        target_region = validate_region(target_region)
        source_region = validate_region(source_region) if source_region else None
        curriculum = validate_search_context(curriculum)
        purpose = validate_search_purpose(purpose)
        prepared = validate_files(files)
        if not idempotency_key or len(idempotency_key) > 200:
            raise ValueError("Idempotency-Key is required")
        request = {"target_region": target_region, "source_region": source_region,
                   "curriculum": curriculum, "purpose": purpose,
                   "files": [(x["filename"], hashlib.sha256(x["bytes"]).hexdigest()) for x in prepared]}
        digest = hashlib.sha256(json.dumps(request, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        prior = self.jobs.find_request_key(idempotency_key)
        if prior:
            if prior.get("request_hash") != digest:
                raise ValueError("Idempotency-Key cannot be reused for different upload content")
            return {"template_id": prior["template_id"], "parse_job_id": prior["job_id"],
                    "status": prior["status"], "source_kind": "upload",
                    "draft_version": prior["base_draft_version"]}
        template_id, source_revision = str(uuid4()), str(uuid4())
        try:
            from .input_provenance import save_input_refs
            file_refs = save_input_refs(self.files, template_id, files, prepared)
        except Exception:
            self.files.remove_template(template_id)
            raise
        document = self._empty_document(template_id, file_refs)
        snapshot = {"template_id": template_id, "template_version": 1, "structure_version": 1,
            "corrections_version": 0,
            "source_kind": "upload", "target_region": target_region, "source_region": source_region,
            "curriculum": curriculum, "purpose": purpose, "file_refs": file_refs,
            "structure": {}, "complete": False, "confirmation_id": None,
            "source_revision": source_revision}
        job = ParseJobRepository.new_job(template_id, idempotency_key, digest, 1,
                                         source_revision=source_revision)
        try:
            stored = create_upload_with_parser(self.repository, snapshot, document, job)
        except Exception:
            self.files.remove_template(template_id)
            raise
        if stored["template_id"] != template_id:
            self.files.remove_template(template_id)
        return {"template_id": stored["template_id"], "parse_job_id": stored["job_id"],
                "status": stored["status"], "source_kind": "upload",
                "draft_version": stored["base_draft_version"]}

    def get_draft(self, template_id):
        draft = self.repository.get_draft(template_id)
        if not draft:
            return None
        bundle = self.repository.get_source_bundle(template_id)
        snapshot = self.repository.get_source_snapshot(template_id) or {}
        assets = preview_assets(bundle) or snapshot.get("file_refs", [])
        asset_urls = {item["asset_id"]: f"/v1/exams/templates/{template_id}/assets/{item['asset_id']}"
                      for item in assets}
        asset_refs = {item["asset_id"]: item for item in assets}
        page_urls = {}
        for page in preview_pages(bundle):
            key = page["asset_id"]
            ref = asset_refs.get(key, {})
            url = (asset_urls.get(key) if ref.get("media_type", "").startswith("image/") else
                   f"/v1/exams/templates/{template_id}/assets/{key}/pages/{page['page']}")
            page_urls.setdefault(key, []).append({"page": page["page"],
                "url": url,
                "preview_asset_id": page.get("preview_asset_id")})
        for item in assets:
            if item.get("role") == "document_pdf" and item.get("source_asset_id"):
                page_urls[item["source_asset_id"]] = page_urls.get(item["asset_id"], [])
        details = {item["asset_id"]: {key: item[key] for key in
                    ("role", "filename", "media_type", "source_asset_id") if key in item}
                   | ({"page_urls": page_urls[item["asset_id"]]} if item["asset_id"] in page_urls else {})
                   for item in assets}
        return {**draft, "asset_urls": asset_urls, "asset_details": details}

    def save_draft(self, template_id, expected, document):
        current = self.repository.get_draft(template_id)
        if not current:
            return None
        snapshot = self.repository.get_source_snapshot(template_id)
        bundle = self.repository.get_source_bundle(template_id)
        if not bundle:
            raise DraftConflict("原件预处理尚未完成，请等待解析任务")
        source_ids = {item["source_id"] for item in bundle["segments"]}
        asset_ids = {item["asset_id"] for item in bundle["assets"]}
        validate_document(document, template_id, source_ids, asset_ids)
        private = validate_teacher_draft(document, self.repository.answers(template_id, expected),
                                         bundle["segments"], source_ids, asset_ids)
        version = self.repository.save_draft(template_id, expected, document, private)
        saved = self.get_draft(template_id)
        return {"draft_version": version, "document": document,
                "asset_urls": saved["asset_urls"], "asset_details": saved["asset_details"]}

    def answers(self, template_id, version):
        private = self.repository.answers(template_id, version)
        return {"draft_version": version, **private} if private else None

    def adopt_parse_proposal(self, job_id, expected):
        job = self.jobs.get(job_id)
        if not job or job.get("job_kind") != "template_parse":
            return None
        proposal = job.get("proposal")
        if not job.get("proposal_available") or not proposal:
            raise DraftConflict("此解析结果不可采用")
        template_id = job["template_id"]
        snapshot = self.repository.get_source_snapshot(template_id)
        bundle = self.repository.get_source_bundle(template_id)
        if not snapshot or not bundle or snapshot.get("source_revision") != job.get("source_revision"):
            raise DraftConflict("原件已变化，此解析结果不可采用")
        source_ids = {item["source_id"] for item in bundle["segments"]}
        asset_ids = {item["asset_id"] for item in bundle["assets"]}
        document, private = split_result({"document": proposal["document"], **proposal["private"]},
                                         source_ids, asset_ids, bundle["segments"])
        version = self.repository.adopt_parse_proposal(job_id, template_id, expected,
                                                        job["source_revision"])
        if version is None:
            return None
        return self.get_draft(template_id)

    def reparse(self, template_id, base_version, idempotency_key):
        if not idempotency_key:
            raise ValueError("Idempotency-Key is required")
        if self.jobs.active_for_template(template_id):
            raise DraftConflict("此模板已有解析任务进行中或待对账")
        snapshot = self.repository.get_source_snapshot(template_id)
        if not snapshot:
            return None
        current = self.repository.get_draft(template_id)
        if not current and base_version != 0:
            raise DraftConflict("这是首次全文解析，请使用base_draft_version=0")
        if current and current["draft_version"] != base_version:
            raise DraftConflict("草稿已变化，请先重新加载")
        bundle = self.repository.get_source_bundle(template_id)
        source_revision = self.repository.get_source_revision(template_id) or str(uuid4())
        version = current["draft_version"] if current else 1
        digest = hashlib.sha256(f"{template_id}:{base_version}:{source_revision}".encode()).hexdigest()
        job = ParseJobRepository.new_job(template_id, idempotency_key, digest, version,
                                         source_revision=source_revision, reparse=True)
        if current:
            stored = self.jobs.admit(template_id, idempotency_key, digest, version,
                                     source_revision=source_revision, reparse=True)
        else:
            assets = bundle["assets"] if bundle else snapshot["file_refs"]
            draft = self._empty_document(template_id, assets)
            stored = self.repository.create_reparse_draft(template_id, draft, bundle, job)
        return {"template_id": template_id, "parse_job_id": stored["job_id"], "status": stored["status"],
                "draft_version": stored["base_draft_version"]}

    @staticmethod
    def _empty_document(template_id, assets):
        return {"schema_version": 2, "template_id": template_id, "source_kind": "upload",
            "document": {"id": f"{template_id}:document", "title": "", "duration_minutes": None,
                          "total_score_x100": None, "blocks": [], "source_ids": []},
            "sections": [], "assets": document_assets(assets),
            "unresolved": [], "source_handling": []}

    def confirm(self, template_id, expected, payload):
        current = self.repository.get_draft(template_id)
        if not current or current["draft_version"] != expected or expected != payload["draft_version"]:
            raise DraftConflict("草稿版本已变化，请重新加载")
        snapshot = self.repository.get_source_snapshot(template_id)
        private = self.repository.answers(template_id, expected) or {"answers": [], "unclassified": []}
        bundle = self.repository.get_source_bundle(template_id)
        if not bundle:
            raise DocumentUnconfirmable("原件预处理尚未完成")
        source_evidence = {"complete": bool(bundle["complete"] and not bundle["errors"]),
            "errors": bundle["errors"], "manual_check_required": bundle.get("manual_check_required", True),
            "source_region": snapshot.get("source_region")}
        source_snapshot = {**snapshot, "source_bundle": bundle, "source_evidence": source_evidence,
                           "file_refs": snapshot["file_refs"]}
        projection = validate_confirmation(current["document"], source_evidence,
            payload["target_region"], snapshot["target_region"], payload.get("acknowledge_region_difference", False),
            payload.get("source_completeness_acknowledged", False), private,
            {item["source_id"] for item in bundle["segments"]})
        return self.repository.confirm_v2(template_id, expected, projection, current["document"], source_snapshot, payload)
