"""Create immutable template snapshots and serve the teacher-facing projection."""
from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
import re
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from uuid import uuid4

from services.curriculum.search_context import validate_search_context, validate_search_purpose
from services.regions import list_regions, validate_region
from .matching import match_summary
from .repository import TemplateRepository
from .storage import TemplateFileStore, validate_files
from .structure import parse_structure


def _assert_search_deadline(deadline_utc: str | None) -> None:
    if deadline_utc and datetime.fromisoformat(deadline_utc.replace("Z", "+00:00")) <= datetime.now(timezone.utc):
        raise TimeoutError("PDF结构解析搜索截止时间超时")


class TemplateRecords:
    def __init__(self, repository: TemplateRepository | None = None, files: TemplateFileStore | None = None):
        self.repository = repository or TemplateRepository()
        self.files = files or TemplateFileStore()

    def create_upload(self, files: list[tuple[str, bytes]], *, target_region: dict[str, Any],
                      source_region: dict[str, Any] | None, curriculum: dict[str, Any], purpose: str) -> dict[str, Any]:
        prepared = validate_files(files)
        return self._persist(prepared, parse_structure(prepared), source_kind="upload", target_region=target_region,
            source_region=source_region, curriculum=curriculum, purpose=purpose)

    def create_search_candidate(self, files: list[tuple[str, bytes]], *, target_region: dict[str, Any],
            curriculum: dict[str, Any], purpose: str, search_job_id: str, source_url: str,
            source_title: str, match: dict[str, Any] | None = None, search_prompt: str = "",
            deadline_utc: str | None = None) -> dict[str, Any]:
        from .policy import require_search_enabled
        require_search_enabled()
        prepared = validate_files(files)
        parsed = parse_structure(prepared, deadline_utc=deadline_utc)
        _assert_search_deadline(deadline_utc)
        source_text = parsed["question_text"]
        source_region, evidence = _detect_source_region(source_text)
        target = validate_region(target_region)
        canonical_curriculum = validate_search_context(curriculum)
        purpose = validate_search_purpose(purpose)
        display_url = _display_url(source_url)
        eligible = bool(parsed["complete"] and display_url and source_region and
                        source_region["province_code"] == target["province_code"])
        _assert_search_deadline(deadline_utc)
        match = match_summary(canonical_curriculum, purpose, source_region, target, source_text, search_prompt)
        return self._persist(prepared, parsed, source_kind="search", target_region=target,
            source_region=source_region, curriculum=canonical_curriculum, purpose=purpose,
            search_job_id=search_job_id, source_url=display_url, source_title=source_title,
            match=match, source_region_evidence=evidence, candidate_eligible=eligible, deadline_utc=deadline_utc)

    def _persist(self, prepared: list[dict[str, Any]], parsed: dict[str, Any], *, source_kind: str,
            target_region: dict[str, Any], source_region: dict[str, Any] | None,
            curriculum: dict[str, Any], purpose: str, search_job_id: str | None = None,
            source_url: str | None = None, source_title: str | None = None,
            match: dict[str, Any] | None = None, source_region_evidence: dict[str, Any] | None = None,
            candidate_eligible: bool = True, deadline_utc: str | None = None) -> dict[str, Any]:
        target = validate_region(target_region)
        source = validate_region(source_region) if source_region else None
        curriculum = validate_search_context(curriculum)
        purpose = validate_search_purpose(purpose)
        match = match or match_summary(curriculum, purpose, source, target, parsed["question_text"], "")
        _assert_search_deadline(deadline_utc)
        template_id = str(uuid4())
        refs = [self.files.save(template_id, item["filename"], item["bytes"], item["media_type"])
                for item in prepared]
        total_bytes = sum(ref["size"] for ref in refs)
        snapshot = {"template_id": template_id, "template_version": 1, "structure_version": 1,
            "source_kind": source_kind, "search_job_id": search_job_id,
            "source_url": _display_url(source_url), "source_title": source_title,
            "source_region": source, "source_region_origin": "teacher_declared" if source and source_kind == "upload"
                else "document_header" if source and source_kind == "search" else "unknown",
            "source_region_evidence": source_region_evidence, "target_region": target,
            "curriculum": deepcopy(curriculum), "purpose": purpose, "structure": parsed["structure"],
            "review_items": parsed["review_items"], "parse_warnings": parsed["parse_warnings"],
            "completeness_evidence": parsed["completeness_evidence"], "complete": parsed["complete"],
            "candidate_eligible": candidate_eligible, "match": match or {"matched": [], "mismatched": []},
            "file_refs": refs, "total_bytes": total_bytes, "page_count": parsed["completeness_evidence"]["page_count"],
            "corrections_version": 0, "confirmation_id": None}
        try:
            _assert_search_deadline(deadline_utc)
            self.repository.save_version(template_id, snapshot)
        except Exception:
            self.files.remove_template(template_id)
            raise
        return self.public(snapshot)

    def get(self, template_id: str, version: int | None = None) -> dict[str, Any] | None:
        snapshot = self.repository.get_template(template_id, version)
        return self.public(snapshot) if snapshot else None

    def read_asset(self, template_id: str, asset_id: str) -> tuple[dict[str, Any], bytes] | None:
        snapshot = self.repository.get_template(template_id)
        if not snapshot:
            return None
        ref = next((asset for asset in snapshot["file_refs"] if asset["asset_id"] == asset_id), None)
        return (ref, self.files.read(ref["storage_key"])) if ref else None

    @staticmethod
    def public(snapshot: dict[str, Any]) -> dict[str, Any]:
        record = deepcopy(snapshot)
        record.pop("source_bundle", None)
        record["file_refs"] = [{**{key: value for key, value in ref.items() if key != "storage_key"},
            "preview_url": f"/v1/exams/templates/{record['template_id']}/assets/{ref['asset_id']}?download=0",
            "original_url": f"/v1/exams/templates/{record['template_id']}/assets/{ref['asset_id']}?download=1"}
            for ref in record["file_refs"]]
        return record


def _display_url(value: str | None) -> str | None:
    if not value:
        return None
    try:
        parts = urlsplit(value)
        port = parts.port
    except ValueError:
        return None
    if (parts.scheme not in {"http", "https"} or not parts.hostname or parts.username or parts.password
            or len(parts.query) > 2048 or re.search(r"(?i)(?:sk-[a-z0-9_-]{12,}|eyj[a-z0-9_-]{20,}\.)", parts.path)):
        return None
    query = parse_qsl(parts.query, keep_blank_values=True)
    exact = {"key", "api_key", "access_key", "token", "access_token", "auth", "authorization",
             "password", "secret", "signature", "sig", "session", "sessionid", "credential", "code"}
    if any(key.lower().replace("-", "_") in exact or "token" in key.lower()
           or "secret" in key.lower() or "signature" in key.lower() for key, _ in query):
        return None
    host = f"[{parts.hostname}]" if ":" in parts.hostname else parts.hostname
    netloc = f"{host}:{port}" if port else host
    return urlunsplit((parts.scheme, netloc, parts.path, urlencode(query), ""))


def _detect_source_region(text: str) -> tuple[dict[str, str] | None, dict[str, Any] | None]:
    header = "\n".join(text.splitlines()[:12])
    found = []
    for province in list_regions()["provinces"]:
        for city in province["cities"]:
            if city["name"] and city["name"] in header:
                found.append((province, city))
    unique = {(p["code"], c["code"]): (p, c) for p, c in found}
    if len(unique) != 1:
        return None, {"status": "unknown", "header_lines_scanned": min(12, len(text.splitlines()))}
    province, city = next(iter(unique.values()))
    region = {"province_code": province["code"], "city_code": city["code"],
              "data_version": list_regions()["data_version"]}
    return region, {"status": "verified_name_match", "province_name": province["name"],
        "city_name": city["name"], "source": "document_header"}
