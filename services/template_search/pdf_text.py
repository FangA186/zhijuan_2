"""Bounded text-layer extraction with local OCR for scanned PDF pages only."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout
from datetime import datetime, timezone
import io
import time
from typing import Any

import pypdf
from services.exam.template_parser_images import extract_paragraphs_from_image
from services.template_search.preview import render_pdf_page
from services.template_search.storage import MAX_FILE_BYTES
from tools.vocab_ocr import OCR_BIN, prepare_ocr

MAX_PDF_PAGES = 100
MAX_OCR_PAGES = 4
MAX_PDF_SECONDS = 160
_RENDER_SECONDS = 15
_OCR_SECONDS = 45
_BUILD_SECONDS = 90


def _error(code: str, message: str, pages: list[int] | None = None) -> dict[str, Any]:
    return {"code": code, "message": message, "pages": pages or []}


def _deadline(deadline_utc: str | None) -> float:
    seconds = MAX_PDF_SECONDS
    if deadline_utc:
        expiry = datetime.fromisoformat(deadline_utc.replace("Z", "+00:00"))
        if expiry.tzinfo is None:
            expiry = expiry.replace(tzinfo=timezone.utc)
        seconds = min(seconds, (expiry - datetime.now(timezone.utc)).total_seconds() - 5)
    return time.monotonic() + max(0, seconds)


def _result(pages=None, count=None, *, ocr_pages=None, errors=None) -> dict[str, Any]:
    pages = pages or []
    missing = [index for index, text in enumerate(pages, 1) if not text.strip()]
    errors = errors or []
    return {"page_texts": pages, "page_count": count, "ocr_pages": ocr_pages or [],
            "missing_pages": missing, "errors": errors,
            "source_complete": bool(count) and not missing and not errors}


def _collect(tasks, worker, deadline: float, *, rendering: bool = False) -> tuple[dict[int, Any], list[dict[str, Any]]]:
    done, failed = {}, []
    if not tasks:
        return done, failed
    with ThreadPoolExecutor(max_workers=min(MAX_OCR_PAGES, len(tasks))) as pool:
        futures = {pool.submit(worker, page, value): page for page, value in tasks.items()}
        for future, page in futures.items():
            remaining = deadline - time.monotonic() - 1
            if remaining <= 0:
                future.cancel()
                code = "PDF_RENDER_DEADLINE_EXCEEDED" if rendering else "PDF_OCR_DEADLINE_EXCEEDED"
                failed.append(_error(code, "PDF提取超过检索剩余时限，页面未读取", [page]))
                continue
            try:
                done[page] = future.result(timeout=remaining)
            except (FutureTimeout, TimeoutError):
                future.cancel()
                code = "PDF_RENDER_DEADLINE_EXCEEDED" if rendering else "PDF_OCR_DEADLINE_EXCEEDED"
                failed.append(_error(code, "PDF页面处理超过检索剩余时限", [page]))
            except Exception as exc:
                message = str(exc)
                if rendering:
                    code = "PDF_RENDERER_UNAVAILABLE" if "Poppler" in message else "PDF_PAGE_RENDER_FAILED"
                    message = "扫描PDF页面渲染失败，页面未读取完整"
                    failed.append(_error(code, message, [page]))
                    continue
                code = "PDF_OCR_FAILED_OR_TIMEOUT"
                if "macOS Vision" in message or "Apple command line" in message or "Apple命令行" in message:
                    code, message = "OCR_PLATFORM_UNAVAILABLE", "扫描PDF需要macOS Vision与Apple命令行开发工具"
                else:
                    message = "扫描PDF本地OCR失败或超时，页面未读取完整"
                failed.append(_error(code, message, [page]))
    return done, failed


def extract_pdf_pages(data: bytes, *, deadline_utc: str | None = None) -> dict[str, Any]:
    """Return page text and explicit missing-page failures; never imply unread pages are complete."""
    deadline = _deadline(deadline_utc)
    if deadline - time.monotonic() <= 1:
        return _result(errors=[_error("PDF_OCR_DEADLINE_EXCEEDED", "检索剩余时间不足，PDF未读取")])
    if not data or len(data) > MAX_FILE_BYTES or not data.startswith(b"%PDF-"):
        return _result(errors=[_error("PDF_INVALID_OR_TOO_LARGE", "PDF签名无效、文件为空或超过50MB限制")])
    try:
        reader = pypdf.PdfReader(io.BytesIO(data), strict=True)
        count = len(reader.pages)
        if reader.is_encrypted or not count:
            return _result(count=count, errors=[_error("PDF_INVALID_OR_ENCRYPTED", "PDF为空、损坏或已加密")])
        if count > MAX_PDF_PAGES:
            return _result(count=count, errors=[_error("PDF_PAGE_LIMIT_EXCEEDED", "PDF超过100页解析上限，不能作为完整模板")])
        pages = []
        for page in reader.pages:
            if time.monotonic() >= deadline:
                result = _result(pages, count,
                    errors=[_error("PDF_PARSE_DEADLINE_EXCEEDED", "PDF文本提取超过任务时限，剩余页面未读取")])
                result["missing_pages"] = sorted(set(result["missing_pages"]) |
                    set(range(len(pages) + 1, count + 1)))
                return result
            pages.append(page.extract_text() or "")
    except Exception:
        return _result(errors=[_error("PDF_UNREADABLE", "PDF无法解析，不能作为完整模板")])
    if time.monotonic() >= deadline:
        return _result(count=count, errors=[_error("PDF_OCR_DEADLINE_EXCEEDED", "PDF文本提取超过检索剩余时限")])
    scanned = [index for index, text in enumerate(pages, 1) if not text.strip()]
    if len(scanned) > MAX_OCR_PAGES:
        return _result(pages, count, errors=[_error("PDF_OCR_PAGE_LIMIT_EXCEEDED",
            "无文本PDF页超过本地OCR上限4页；未读取页面保留为缺页", scanned)])
    if not scanned:
        return _result(pages, count)
    remaining = deadline - time.monotonic() - 1
    build_budget = min(_BUILD_SECONDS, remaining - _RENDER_SECONDS - _OCR_SECONDS) if not OCR_BIN.is_file() else .1
    if build_budget <= 0:
        return _result(pages, count, ocr_pages=scanned,
            errors=[_error("PDF_OCR_DEADLINE_EXCEEDED", "检索剩余时限不足以安全完成扫描PDF OCR", scanned)])
    try:
        prepare_ocr(compile_timeout_seconds=build_budget)
    except RuntimeError as exc:
        unavailable = any(value in str(exc) for value in ("macOS Vision", "Apple command line", "Apple命令行"))
        code = "OCR_PLATFORM_UNAVAILABLE" if unavailable else "OCR_PLATFORM_ERROR"
        message = ("本地扫描PDF OCR平台不可用：需要macOS Vision与Apple命令行开发工具，页面未读取"
                   if code == "OCR_PLATFORM_UNAVAILABLE" else "本地扫描PDF OCR初始化失败，页面未读取")
        return _result(pages, count, ocr_pages=scanned,
            errors=[_error(code, message, scanned)])

    pngs, render_errors = _collect({page: data for page in scanned},
        lambda page, pdf: render_pdf_page(pdf, page, timeout_seconds=min(_RENDER_SECONDS,
            max(.1, deadline - time.monotonic() - 1))), deadline, rendering=True)
    ocr_tasks = {page: png for page, png in pngs.items()}
    def ocr(page: int, png: bytes):
        return extract_paragraphs_from_image(f"page-{page}.png", png,
            timeout_seconds=min(_OCR_SECONDS, max(.1, deadline - time.monotonic() - 1)), compile_timeout_seconds=.1)
    lines, ocr_errors = _collect(ocr_tasks, ocr, deadline)
    for page, values in lines.items():
        pages[page - 1] = "\n".join(values)
    errors = [*render_errors, *ocr_errors]
    for page, values in lines.items():
        if not values:
            errors.append(_error("PDF_OCR_NO_TEXT", "扫描PDF页经OCR仍未识别到文字", [page]))
    if time.monotonic() >= deadline and not errors:
        errors.append(_error("PDF_OCR_DEADLINE_EXCEEDED", "检索剩余时限不足，PDF页面读取未完整结束", scanned))
    return _result(pages, count, ocr_pages=scanned, errors=errors)
