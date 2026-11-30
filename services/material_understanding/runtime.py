"""Original-file understanding with one bounded parser-assisted recovery."""
import hashlib
import json
from pathlib import Path
from datetime import datetime, timedelta, timezone

import jsonschema
from services.agent_runtime import get_agent_runner
from services.agent_runtime.contract import AgentRequest
from services.agent_runtime.skills import skill_for_role
from services.api.settings import settings
from .recovery import (
    is_partial_usable, isolated_parser_assist, normalize_understanding_payload,
)

ROOT = Path(__file__).resolve().parents[2]


def validate(payload, context):
    payload = normalize_understanding_payload(payload)
    schema = json.loads((ROOT / 'contracts/material-understanding-v1.schema.json').read_text())
    if isinstance(payload, dict) and 'multi_paper_suggestion' in payload:
        suggestion = payload.get('multi_paper_suggestion')
        if suggestion is not None:
            try:
                jsonschema.validate(suggestion, schema['properties']['multi_paper_suggestion'])
            except (jsonschema.ValidationError, TypeError, ValueError):
                payload['multi_paper_suggestion'] = None
    jsonschema.validate(payload, schema)
    expected = {s['source_id'] for s in context['sources']}
    rows = payload['source_status']
    if len(rows) != len(expected) or {r['source_id'] for r in rows} != expected:
        raise ValueError('MATERIAL_COVERAGE_INCOMPLETE')
    for issue in payload['field_issues']:
        if issue['key'] not in payload['values'] or set(issue['source_ids']) - expected:
            raise ValueError('MATERIAL_FIELD_EVIDENCE_INVALID')
        payload['values'][issue['key']] = None  # Honor the AI's explicit uncertainty, not a server inference.
    values = payload['values']
    if values.get('difficulty_distribution') is not None or values.get('difficulty_level') == 'custom':
        from services.draft_first.difficulty import normalize_difficulty
        normalize_difficulty(values)
        if values.get('difficulty_level') != 'custom':
            raise ValueError('MATERIAL_CUSTOM_DIFFICULTY_REQUIRED')
    from services.draft_first.paper_delivery import normalize_paper_only
    normalize_paper_only(payload['values'])
    delivery = payload['values'].get('paper_delivery')
    if delivery:
        files = {s['source_id'] for s in context['sources'] if s.get('kind') == 'file'}
        for key in ('answer_template_id', 'combined_reference_id'):
            if delivery.get(key) is not None and delivery[key] not in files:
                raise ValueError('MATERIAL_DELIVERY_REFERENCE_INVALID')
    if payload['status'] == 'READY' and any(r['status'] != 'read' for r in rows):
        raise ValueError('MATERIAL_UNREAD_SOURCE')
    return payload


def parser_assist(context, paths):
    return isolated_parser_assist(context, paths)


class UnderstandingRuntime:
    def __init__(self, adapter=None, fallback=parser_assist):
        self.adapter = adapter or get_agent_runner(settings.agent_engine, default_model=settings.deepseek_model_id, max_tokens=32768)
        self.fallback = fallback

    def run(self, job, context, paths, emit=lambda e: None, cancelled=lambda: False):
        skill = skill_for_role('material_understanding')
        result = None
        for attempt in range(2):
            if cancelled():
                return 'CANCELLED', None, 'MATERIAL_CANCELLED'
            request = AgentRequest(task_ref=f"{job['job_id']}:understanding:{attempt + 1}",
                provider='deepseek-official', model_id=settings.deepseek_model_id,
                role='material_understanding', input_payload=context,
                schema_name='material-understanding-v1',
                skill_bundle_hash=hashlib.sha256(skill.file_path.read_bytes()).hexdigest(),
                policy_hash='', max_iterations=12, deadline_utc=job['deadline_utc'],
                capability_grant_ref='isolated-material-understanding-read-files', material_paths=paths)
            result = self.adapter.run_stage(request, emit, cancelled)
            if result.usage:
                job.setdefault('usage_runs', []).append(dict(result.usage))
            if result.status in {'UNKNOWN', 'TIMED_OUT'}:
                return 'RECONCILING', None, 'MATERIAL_RESULT_UNKNOWN'
            if str(result.error_code or '').startswith('DSH_PROVIDER_'):
                return 'FAILED', None, result.error_code
            if result.status in {'CANCELLED', 'BUDGET_EXCEEDED'}:
                return ('CANCELLED' if result.status == 'CANCELLED' else 'FAILED'), None, result.error_code
            if result.status == 'FAILED' and not str(result.error_code or '').startswith(('HERMES_OUTPUT_INVALID', 'MATERIAL_READ_FAILED')):
                return 'FAILED', None, result.error_code or 'MATERIAL_MODEL_FAILED'
            if result.status == 'SUCCEEDED':
                try:
                    payload = validate(result.payload, context)
                    if payload['status'] == 'READY':
                        return 'COMPLETED', payload, None
                    if attempt == 1 and is_partial_usable(payload):
                        return 'PARTIAL', payload, None
                except (ValueError, TypeError, jsonschema.ValidationError):
                    pass
            if attempt == 0:
                try:
                    context = self.fallback(context, paths)
                except Exception:
                    return 'FAILED', None, 'MATERIAL_UNDERSTANDING_FAILED'
        return 'FAILED', None, 'MATERIAL_UNDERSTANDING_FAILED'
