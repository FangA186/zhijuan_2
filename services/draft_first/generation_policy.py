"""Bounded generation retry policy and safe PARTIAL draft fallback."""
from hashlib import sha256
import re

from services.requirements.catalogue import digest
from .candidate_store import load_candidate


def max_attempts_for(role):
    """Stop full-paper author rewrites after 1 repair attempt; lighter roles keep 3."""
    return 2 if role == 'draft_author' else 3


def error_fingerprint(issue):
    normalized = re.sub(r'\s+', ' ', str(issue or '')).strip()[:240]
    return sha256(normalized.encode('utf-8')).hexdigest()[:16]


def should_stop_repair(job, role, candidate_fp, error_fp):
    """Return ``(stop, repeated_candidate, same_error)`` for bounded validation loops."""
    attempts_for_role = sum(a.get('role') == role for a in (job.get('attempts') or []))
    repeated = candidate_fp in (job.get('seen_candidates') or [])
    prior_errors = list(job.get('seen_errors') or [])
    if job.get('validation_error') is not None:
        prior_errors.append(error_fingerprint(job['validation_error']))
    same_error = error_fp in prior_errors
    stop = attempts_for_role >= max_attempts_for(role) or repeated or same_error
    return stop, repeated, same_error


def _safe_scoring_intent(payload):
    raw = payload.get('scoring_intent') if isinstance(payload, dict) else None
    if isinstance(raw, dict) and isinstance(raw.get('deferred_issues'), list):
        total = raw.get('target_total_score_x100')
        valid_total = total if isinstance(total, int) and not isinstance(total, bool) and total >= 1 else None
        return {
            'target_total_score_x100': valid_total,
            'deferred_issues': [str(item)[:1000] for item in raw['deferred_issues'][:50]],
        }
    return {'target_total_score_x100': None, 'deferred_issues': []}


def _partial_issues(raw, validation_error):
    issues = [
        ' '.join(str(item).split())[:500]
        for item in (raw.get('completeness_issues') or [])
        if isinstance(item, str) and item.strip()
    ][:10]
    note = ' '.join(str(validation_error or '').split())[:300]
    if note and note not in issues:
        issues.append(note)
    return issues or ['初稿存在待补齐项，可进入编辑页继续完善']


def try_partial_draft(job, payload, validation_error):
    """Downgrade a structurally safe candidate to PARTIAL instead of stranding Step 2.

    Never bypasses ``validate_paper``: private/answer leaks, corrupt trees, invalid schemas,
    or empty shells are still rejected and return ``None``.
    """
    if not isinstance(payload, dict) or not isinstance(payload.get('paper'), dict):
        return None
    from .diagrams import prepare_drawings
    from .generation_normalization import normalize_authored_candidate
    from .listening_script import listening_required, validate_listening
    from .validation import normalize_paper, validate_paper

    try:
        raw, images = prepare_drawings(payload)
    except (ValueError, KeyError, TypeError):
        return None
    confirmed_title = ((job.get('input') or {}).get('spec') or {}).get('title')
    if confirmed_title:
        raw['title'] = confirmed_title
    has_template = bool(
        ((job.get('input') or {}).get('structure') or {}).get('sections')
        or (((job.get('input') or {}).get('spec') or {}).get('layout_preferences') or {}).get('source')
    )
    raw, stripped = normalize_authored_candidate(raw, has_template=has_template)
    issues = _partial_issues(raw, validation_error)
    listening = None
    try:
        listening = validate_listening(payload.get('listening'), required=listening_required((job.get('input') or {}).get('structure')))
    except (ValueError, KeyError, TypeError) as exc:
        msg = ' '.join(str(exc).split())[:200]
        if msg and msg not in issues:
            issues.append(msg)
    candidate = {
        **normalize_paper(raw),
        'revision': 1,
        'status': 'PARTIAL',
        'completeness_issues': issues[:20],
    }
    if listening:
        candidate['listening'] = listening
    try:
        paper = validate_paper(candidate)
    except (ValueError, KeyError, TypeError):
        return None
    if not any(node.get('kind') in {'question', 'subquestion'} for node in paper['nodes']):
        return None
    return {
        'paper': paper,
        'scoring_intent': _safe_scoring_intent(payload),
        'generated_images': images,
        'stripped_top_notes': stripped,
    }


def complete_generation(drafts, job, checked, update):
    extra = {}
    if checked.get('stripped_top_notes'):
        extra['stripped_top_notes'] = checked['stripped_top_notes']
    if job.get('pending_node_patch'):
        extra['pending_node_patch'] = None
    if extra:
        job = update(**extra) or job
    drafts.complete_generation(
        job, checked['paper'], checked['scoring_intent'],
        drawings=checked.get('generated_images', []),
    )


def fallback_after_failed_patch(drafts, job, issue, update, finish):
    """Clear an exhausted or unsafe single-question patch and drop to PARTIAL or PAUSED."""
    base_issue = (job.get('pending_node_patch') or {}).get('validation_error') or issue
    combined = f'{base_issue}；{issue}' if issue and issue != base_issue else base_issue
    job = update(pending_node_patch=None, validation_error=combined) or job
    partial = try_partial_draft(job, load_candidate(job), combined)
    if partial is not None:
        complete_generation(drafts, job, partial, update)
        return True
    finish(drafts, job, 'PAUSED', 'AI修复没有继续改善，可修改指令后重试。')
    return True


def handle_validation_failure(drafts, job, role, payload, exc, update, finish):
    """Record validation stall state; try bounded node patch, PARTIAL, or PAUSE."""
    issue = str(exc)
    if job['job_kind'] == 'draft_generation' and job.get('pending_node_patch'):
        return fallback_after_failed_patch(drafts, job, issue, update, finish)
    cand_fp, err_fp = digest(payload), error_fingerprint(issue)
    stop, _, same_err = should_stop_repair(job, role, cand_fp, err_fp)
    stalls = job.get('repair_stalls', 0) + 1 if same_err else 0
    fields = {
        'validation_error': issue, 'repair_stalls': stalls,
        'seen_candidates': [*job.get('seen_candidates', []), cand_fp],
        'seen_errors': [*job.get('seen_errors', []), err_fp],
    }
    if job['job_kind'] == 'draft_generation':
        from .node_patch import plan_node_patch
        source = payload if isinstance(payload, dict) else load_candidate(job)
        patch = plan_node_patch(job, source, issue)
        if patch is not None:
            update(
                **fields,
                pending_node_patch=patch,
                node_patch_used=True,
                seen_patch_keys=[*(job.get('seen_patch_keys') or []), patch['idempotency_key']],
            )
            return False
    job = update(**fields) or job
    if not stop:
        return False
    if job['job_kind'] == 'draft_generation':
        source = payload if isinstance(payload, dict) else load_candidate(job)
        partial = try_partial_draft(job, source, issue)
        if partial is not None:
            complete_generation(drafts, job, partial, update)
            return True
    finish(drafts, job, 'PAUSED', 'AI修复没有继续改善，可修改指令后重试。')
    return True

