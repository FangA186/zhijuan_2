"""Minimal local-teacher projection; never add the private sources to student APIs."""
from .catalogue import digest
from .progress import progress


def projection(session, jobs):
    selected = session['state'].get('requirements_interpretation')
    if not selected: return None
    job = jobs.get_by_job_id(selected['job_id'])
    if not job or job.get('session_id') != session['session_id']: return None
    result = job.get('result') or {}
    proposal = result.get('proposal') or {}
    confirmation = session['state'].get('requirements_confirmation') or {}
    def scope_labels(field, fallback):
        nodes=job['input'].get('catalogue', {})
        ids=(result.get('scope') or {}).get(field, [])
        return [((nodes[x].get('material_title','')+' · ') if nodes[x].get('material_id') else '')+nodes[x]['title'] for x in ids] if ids and all(x in nodes for x in ids) else fallback
    return {'progress': progress(job), 'job_id': job['job_id'], 'status': 'CONFIRMED' if confirmation.get('job_id') == job['job_id'] else job['status'],
            'can_resume': job.get('paused_reason') in {'RECOVERED', 'BUDGET', 'REVIEW_REQUIRED'}, 'rounds': len(job.get('attempts', [])), 'error': job.get('error'),
            'summary': proposal.get('summary'), 'questions': result.get('questions') or proposal.get('questions') or [],
            'included': scope_labels('included_ids', (result.get('scope') or {}).get('topics', [])),
            'excluded': scope_labels('excluded_ids', (result.get('scope') or {}).get('excluded_topics', [])),
            'requirements': [{'id': r['id'], 'text': r['text'], 'kind': r['kind'], 'score_x100': r['score_x100'],
                              'question_ids': r['question_ids']} for r in proposal.get('requirements', [])],
            'adjustments': proposal.get('adjustments', []), 'proposal_hash': digest(proposal) if proposal else None,
            'previous': job.get('previous_confirmation', {}).get('scope'), 'values': job['input']['values'], 'material': job['input']['material']}


def planning_repair_projection(job):
    repair = (job or {}).get('planning_repair') or {}
    return {'has_proposal': bool(repair.get('proposal')), **{k: repair[k] for k in ('status', 'issues', 'rounds') if k in repair}} if repair else None
