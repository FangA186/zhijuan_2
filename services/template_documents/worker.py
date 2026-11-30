"""Durable parser worker; unknown model outcomes are reconciled, never retried."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from .jobs import MAX_PARSER_CALLS, PARSER_CALL_TIMEOUT_SECONDS, ParseJobRepository, deadline_for_calls
from .contracts import document_assets
from .parse_mapping import compact_source_input, hydrate_mapping
from .repository import TemplateDocumentRepository
from .runtime import TemplateParserRuntime
from .validation import DocumentUnconfirmable, split_result


def _now():
    return datetime.now(timezone.utc).isoformat()


def _mutate(jobs, job_id, **changes):
    for _ in range(3):
        job = jobs.get(job_id)
        if not job:
            return None
        version = job["version"]
        job.update(changes, version=version + 1, updated_at=_now())
        try:
            return jobs.replace(job, version)
        except RuntimeError:
            continue
    return None


def _prepare_bundle(templates, snapshot, job):
    if templates.get_source_revision(job["template_id"]) != job["source_revision"]:
        raise ValueError("stale source revision")
    from services.template_search.storage import TemplateFileStore, validate_files
    engine = snapshot.get('file_parser', job.get('file_parser', 'legacy'))
    if job.get('file_parser', engine) != engine:
        raise ValueError('来源解析器身份已变化')
    if job.get('source_purpose_digest') or snapshot.get('source_purpose_digest'):
        from services.workbench.mixed_source_bundle import prepare_mixed_source_bundle
        source_job = {**job, 'file_parser': engine, 'source_purpose_digest': job.get('source_purpose_digest', snapshot.get('source_purpose_digest')),
                      'structure_upload_indexes': job.get('structure_upload_indexes', snapshot.get('structure_upload_indexes'))}
        bundle = prepare_mixed_source_bundle(snapshot, source_job, TemplateFileStore())
    else:
        files = [(item["filename"], TemplateFileStore().read(item["storage_key"])) for item in snapshot["file_refs"]]
        prepared = validate_files(files)
        for item, ref in zip(prepared, snapshot["file_refs"]):
            item["original_ref"] = ref
        from .parser_selection import bundle_parser
        prepare_source_bundle = bundle_parser(engine)
        bundle = prepare_source_bundle(prepared, job["template_id"], TemplateFileStore())
    if not templates.save_source_bundle(job["template_id"], job["source_revision"], bundle):
        saved = templates.get_source_bundle(job["template_id"])
        if not saved:
            raise ValueError("source revision changed")
        return saved
    return bundle


def run_parse_job(job_id, *, repository=None, runtime=None):
    templates = TemplateDocumentRepository()
    jobs = ParseJobRepository(repository)
    job = jobs.get(job_id)
    if not job or job["status"] != "QUEUED":
        return
    job.update(status="RUNNING", stage="preprocessing", started_at=_now(), version=job["version"] + 1)
    try:
        job = jobs.replace(job, job["version"] - 1)
    except RuntimeError:
        return
    agent = runtime or TemplateParserRuntime()
    try:
        agent.require_isolated_profile()
    except Exception:
        _mutate(jobs, job_id, status="FAILED", stage="failed", error="独立template_parser Hermes profile不可用")
        return
    snapshot = templates.get_source_snapshot(job["template_id"])
    bundle = templates.get_source_bundle(job["template_id"])
    if not snapshot:
        _mutate(jobs, job_id, status="FAILED", stage="failed", error="上传原件不存在")
        return
    if not bundle:
        try:
            _mutate(jobs, job_id, stage="preprocessing")
            bundle = _prepare_bundle(templates, snapshot, job)
        except Exception:
            _mutate(jobs, job_id, status="FAILED", stage="failed", error="隔离来源预处理未完成")
            return
    if not bundle.get("complete") or bundle.get("errors"):
        _mutate(jobs, job_id, status="FAILED", stage="failed",
                error_code="TEMPLATE_SOURCE_PREPROCESS_INCOMPLETE",
                error="原件预处理未能确认来源完整；未调用模型")
        return
    segments = bundle["segments"]
    try:
        compact, aliases = compact_source_input(segments, job["template_id"])
        if not compact:
            raise DocumentUnconfirmable("原件仅含待教师核对的视觉内容；未调用模型")
        chunks = [compact]
        deadline = deadline_for_calls(job["created_at"], 1)
        if datetime.fromisoformat(deadline) <= datetime.now(timezone.utc):
            _mutate(jobs, job_id, status="FAILED", stage="failed", planned_calls=len(chunks),
                    chunk_count=len(chunks), error="来源预处理超出本任务期限；未调用模型")
            return
        _mutate(jobs, job_id, stage="parsing", planned_calls=len(chunks), chunk_count=len(chunks),
                deadline_utc=deadline)
        job = jobs.get(job_id)
        results = []
        for index, chunk in enumerate(chunks):
            current = jobs.get(job_id)
            if not current or current["status"] != "RUNNING" or current.get("stop_requested"):
                _mutate(jobs, job_id, status="CANCELLED", stage="cancelled", error="解析已取消")
                return
            _mutate(jobs, job_id, stage="parsing", chunk_index=index + 1, chunk_count=len(chunks))
            payload_segments = chunk
            usage_recorded = False

            def emit(event):
                nonlocal usage_recorded
                if event.get("event") == "hermes_run_admitted":
                    run_id = event.get("run_id")
                    current_job = jobs.get(job_id)
                    if current_job:
                        run_ids = list(current_job.get("run_ids", [])) + [run_id]
                        _mutate(jobs, job_id, run_ids=run_ids, hermes_run_id=run_id,
                                hermes_chunk_index=index)
                elif event.get("event") == "hermes_run_completed":
                    reported = event.get("usage")
                    if isinstance(reported, dict) and reported:
                        usage_recorded = True
                        current_job = jobs.get(job_id)
                        usage = list(current_job.get("usage_runs", [])) if current_job else []
                        usage.append(dict(reported))
                        _mutate(jobs, job_id, usage_runs=usage, usage_status="reported")
            call_deadline = min(datetime.fromisoformat(job["deadline_utc"]),
                datetime.now(timezone.utc) + timedelta(seconds=PARSER_CALL_TIMEOUT_SECONDS))
            call_job = {**job, "deadline_utc": call_deadline.isoformat()}
            result = agent.parse_chunk(call_job, index, payload_segments,
                emit, lambda: bool((jobs.get(job_id) or {}).get("stop_requested")))
            observed = jobs.get(job_id) or {}
            if result.status in {"UNKNOWN", "TIMED_OUT"} and observed.get("hermes_chunk_index") == index:
                reconciled = agent.reconcile_chunk(job_id, index, observed.get("hermes_run_id", ""))
                if reconciled.status != "UNKNOWN":
                    result = reconciled
                    if reconciled.usage:
                        usage = list((jobs.get(job_id) or {}).get("usage_runs", [])) + [dict(reconciled.usage)]
                        _mutate(jobs, job_id, usage_runs=usage, usage_status="reported")
                        usage_recorded = True
            if result.usage and not usage_recorded:
                current_job = jobs.get(job_id)
                usage = list(current_job.get("usage_runs", [])) if current_job else []
                usage.append(dict(result.usage))
                _mutate(jobs, job_id, usage_runs=usage, usage_status="reported")
            if result.status != "SUCCEEDED" or result.payload is None:
                observed = jobs.get(job_id) or {}
                uncertain = result.status == "UNKNOWN" or (result.status == "TIMED_OUT" and observed.get("hermes_chunk_index") == index)
                final = "RECONCILING" if uncertain else "CANCELLED" if result.status == "CANCELLED" or observed.get("stop_requested") else "FAILED"
                _mutate(jobs, job_id, status=final, stage=final.lower(), error_code=result.error_code,
                        error="Hermes解析未得到可确认结果；不会自动重发")
                return
            latest = jobs.get(job_id)
            if not latest:
                return
            if latest.get("stop_requested") or latest["status"] != "RUNNING":
                if index + 1 < len(chunks):
                    _mutate(jobs, job_id, status="CANCELLED", stage="cancelled", error="已确认取消；未完成解析不写入草稿")
                    return
                results.append(dict(result.payload))
                break
            results.append(dict(result.payload))
        _mutate(jobs, job_id, stage="validating")
        merged = hydrate_mapping(results[0], segments, aliases, bundle["assets"], job["template_id"])
        from .source_tables import coalesce_tables
        merged = coalesce_tables(merged, segments)
        from .source_review import add_visual_review
        merged = add_visual_review(merged, segments)
        source_ids = {item["source_id"] for item in segments}
        asset_ids = {item["asset_id"] for item in bundle["assets"]}
        document, private = split_result(merged, source_ids, asset_ids, segments)
        document["assets"] = document_assets(bundle["assets"])
        base = job["base_draft_version"]
        latest = jobs.get(job_id)
        if not latest or latest.get("stop_requested") or latest["status"] != "RUNNING":
            templates.save_parse_proposal(job_id, job["template_id"], job["source_revision"], base,
                                          document, private)
            return
        output_version = templates.save_parsed_if_current(job_id, job["template_id"], base, document, private)
        if output_version is None:
            templates.save_parse_proposal(job_id, job["template_id"], job["source_revision"], base,
                                          document, private)
            return
    except (ValueError, DocumentUnconfirmable) as exc:
        _mutate(jobs, job_id, status="FAILED", stage="failed", error=str(exc)[:500])
    except Exception:
        current = jobs.get(job_id)
        unresolved = bool(current and (current.get("hermes_run_id") or current.get("usage_runs")))
        _mutate(jobs, job_id, status="RECONCILING" if unresolved else "FAILED", stage="reconciling" if unresolved else "failed",
                error="解析运行状态未知；不会自动重发" if unresolved else "解析运行环境不可用")
