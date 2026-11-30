"""Trusted URL reading and original-file capture for the search MCP tools."""
from __future__ import annotations

import io
from html.parser import HTMLParser
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urljoin, urlsplit
from uuid import uuid4

from pypdf import PdfReader
from .job_repository import TemplateSearchJobRepository
from .records import TemplateRecords, _display_url
from .read_failures import failure_reason
from .secure_fetch import fetch_url
from .storage import MAX_FILE_BYTES

_ALLOWED_MIME = ("text/html", "application/xhtml+xml", "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document", "image/png", "image/jpeg",
    "image/webp", "application/octet-stream")
_EXTENSIONS = {"application/pdf": ".pdf", "application/vnd.openxmlformats-officedocument.wordprocessingml.document": ".docx",
    "image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp"}


class _Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.text, self.title, self.links = [], [], []
        self.skip, self.in_title = 0, False

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style", "noscript", "svg"}:
            self.skip += 1
        if tag == "title":
            self.in_title = True
        if tag == "a" and (href := dict(attrs).get("href")):
            self.links.append(href)

    def handle_endtag(self, tag):
        if tag in {"script", "style", "noscript", "svg"}:
            self.skip = max(0, self.skip - 1)
        if tag == "title":
            self.in_title = False

    def handle_data(self, data):
        if self.skip or not data.strip():
            return
        (self.title if self.in_title else self.text).append(data.strip())


def read_bound_url(jobs: TemplateSearchJobRepository, records: TemplateRecords,
                   job_id: str, url: str) -> dict[str, Any]:
    from .policy import require_search_enabled
    require_search_enabled()
    safe_url = _display_url(url)
    if not safe_url:
        raise ValueError("URL is not a safe public source")
    call_id = str(uuid4())
    jobs.reserve(job_id, call_id, "read", "deepseek_anthropic")
    job = jobs.get(job_id)
    if not job:
        jobs.finish_call(job_id, call_id, "CANCELLED", safe_result={"code": "JOB_UNAVAILABLE"})
        raise ValueError("search job is no longer active")
    if not jobs.url_was_discovered(job_id, safe_url):
        jobs.finish_call(job_id, call_id, "FAILED", safe_result={"code": "URL_NOT_FROM_SEARCH_RESULTS"})
        raise ValueError("URL was not returned or linked by a search result")
    if not jobs.tool_dispatch_allowed(job_id, call_id):
        jobs.finish_call(job_id, call_id, "CANCELLED", safe_result={"code": "STOPPED_BEFORE_DISPATCH"})
        raise ValueError("search job stopped before URL read")
    fetched = _fetch(jobs, job, call_id, safe_url)
    if fetched.content_type in {"text/html", "application/xhtml+xml"}:
        return _read_page(jobs, job, call_id, safe_url, fetched)
    return _read_file(jobs, records, job, call_id, safe_url, fetched)


def _fetch(jobs, job, call_id, url):
    from datetime import datetime, timezone
    try:
        remaining = (datetime.fromisoformat(job["deadline_utc"].replace("Z", "+00:00"))
                     - datetime.now(timezone.utc)).total_seconds()
        if remaining <= 0:
            raise TimeoutError("deadline expired")
        return fetch_url(url, max_bytes=MAX_FILE_BYTES, allowed_mime=_ALLOWED_MIME,
                         timeout_seconds=min(20, remaining), max_redirects=5)
    except Exception as exc:
        jobs.finish_call(job["job_id"], call_id, "FAILED", safe_result={"code": "SOURCE_FETCH_REJECTED",
            "source_url": _display_url(url), "reason": failure_reason(exc)})
        raise ValueError("source could not be fetched safely") from exc


def _read_page(jobs, job, call_id, source_url, fetched):
    page = _Page()
    page.feed(fetched.body.decode("utf-8", errors="replace"))
    links = []
    for href in page.links:
        link = _display_url(urljoin(fetched.final_url, href))
        if link and link not in links:
            links.append(link)
        if len(links) >= 40:
            break
    safe_page = _display_url(source_url)
    jobs.finish_call(job["job_id"], call_id, "SUCCEEDED",
        safe_result={"source_urls": [safe_page] if safe_page else [], "allowed_links": links})
    return {"kind": "page", "title": " ".join(page.title)[:300], "url": safe_page,
            "text": " ".join(page.text)[:8000], "links": links}


def _read_file(jobs, records, job, call_id, source_url, fetched):
    try:
        media, name = _validated_file(fetched.content_type, source_url, fetched.body)
    except Exception as exc:
        _record_file_failure(jobs, job, call_id, source_url, exc, pdf=True)
        raise ValueError("fetched file did not pass template checks") from exc
    try:
        record = records.create_search_candidate([(name, fetched.body)],
            target_region=job["search_context"]["target_region"], curriculum=job["search_context"]["curriculum"],
            purpose=job["search_context"]["purpose"], search_job_id=job["job_id"], source_url=source_url,
            source_title=Path(name).stem, search_prompt=job["search_context"].get("prompt", ""),
            deadline_utc=job["deadline_utc"])
    except Exception as exc:
        _record_file_failure(jobs, job, call_id, source_url, exc, pdf=media == "application/pdf")
        raise ValueError("fetched file did not pass template checks") from exc
    visible = {key: record[key] for key in ("template_id", "template_version", "structure_version",
        "source_region", "source_region_evidence", "match", "complete", "candidate_eligible", "completeness_evidence")}
    jobs.finish_call(job["job_id"], call_id, "SUCCEEDED",
        safe_result={"source_urls": [source_url], "template_id": record["template_id"]})
    return {"kind": "template_file", **visible}


def _validated_file(content_type: str, source_url: str, body: bytes) -> tuple[str, str]:
    if content_type == "application/octet-stream":
        if not body.startswith(b"%PDF-"):
            raise ValueError("PDF signature missing")
        content_type = "application/pdf"
    ext = _EXTENSIONS.get(content_type)
    if not ext:
        raise ValueError("download MIME is not a supported original file")
    if content_type == "application/pdf":
        _verify_pdf(body)
    filename = unquote(Path(urlsplit(source_url).path).name) or "reference"
    return content_type, f"{Path(filename).stem or 'reference'}{ext}"


def _verify_pdf(body: bytes) -> None:
    if not body.startswith(b"%PDF-"):
        raise ValueError("PDF signature missing")
    try:
        reader = PdfReader(io.BytesIO(body), strict=True)
        if reader.is_encrypted or not reader.pages:
            raise ValueError("PDF is encrypted or empty")
        for page in reader.pages:
            page.extract_text()
    except Exception as exc:
        raise ValueError("PDF is encrypted or unreadable") from exc


def _record_file_failure(jobs, job, call_id, source_url, error, *, pdf):
    jobs.finish_call(job["job_id"], call_id, "FAILED", safe_result={
        "code": "TEMPLATE_FILE_REJECTED", "source_url": _display_url(source_url),
        "reason": failure_reason(error, pdf=pdf)})
