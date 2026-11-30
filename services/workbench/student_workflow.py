"""Scope matching for historical sessions and new student-only requests."""
from services.exam.generation_mode import generation_mode, validate_job_mode


def mode_matches(workflow, *, spec=None, job=None):
    expected = generation_mode(workflow)
    try:
        actual = validate_job_mode(job) if job is not None else generation_mode(spec or {})
    except ValueError:
        return False
    return expected == actual


def render_context(session, job, rows, confirmed):
    if (job.get('reference_layout_snapshot') or {}).get('mode') == 'pdf_components':
        from .pdf_component_workflow import pdf_render_context
        return pdf_render_context(session,job)
    if (job.get('reference_layout_snapshot') or {}).get('mode') == 'native':
        from .native_template_workflow import native_render_context
        return native_render_context(session, job, rows)
    from .layout_workflow import layout_snapshot_matches
    from .reference_layout_docx_source import resolve_or_report_source_docx
    from .reference_layout_renderer import LayoutRenderError
    layout = session['state'].get('reference_layout')
    if not layout_snapshot_matches(job.get('reference_layout_snapshot'), layout or {},
            session['session_id'], job.get('workbench_session_id'),
            (session['state'].get('structure') or {}).get('version'), confirmed.get('structure_version')):
        raise LayoutRenderError({'status': 'UNSUPPORTED', 'accepted': False, 'page_count': 0,
            'overflow': [], 'issues': [{'code': 'LAYOUT_LOCK_STALE', 'message': '参考版式与任务版本不一致'}]})
    return layout, resolve_or_report_source_docx(layout, confirmed.get('template_id'))
