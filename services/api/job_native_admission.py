"""Revalidate native student-only identity inside the job admission transaction."""
from services.exam.generation_mode import validate_job_mode
from services.workbench.native_template_workflow import freeze_native


def assert_native_job_snapshot(conn, job, state):
    """Caller holds the workbench row FOR UPDATE; bundle is immutable once saved."""
    if validate_job_mode(job) != 'student_only':
        raise RuntimeError('Native layout admission requires student_only generation')
    structure = state.get('structure') or {}
    if (job.get('reference_layout_snapshot') or {}).get('mode')=='pdf_components':
        from services.workbench.pdf_component_workflow import freeze_pdf_components
        row=conn.execute('SELECT source_bundle FROM exam_template_document_sources WHERE template_id=%s FOR SHARE',
            (structure.get('template_id'),)).fetchone()
        if not row or freeze_pdf_components(state,row[0])!=job['reference_layout_snapshot']:
            raise RuntimeError('PDF component snapshot changed before job creation')
        return
    native = state.get('native_template')
    template_id = structure.get('template_id')
    if not native or not template_id:
        raise RuntimeError('Native reference layout missing before job creation')
    row = conn.execute(
        'SELECT source_bundle FROM exam_template_document_sources WHERE template_id=%s FOR SHARE',
        (template_id,),
    ).fetchone()
    if not row or not row[0]:
        raise RuntimeError('Native reference source missing before job creation')
    try:
        frozen = freeze_native(native, structure, row[0])
    except (ValueError, KeyError, TypeError) as exc:
        raise RuntimeError('Native reference layout changed before job creation') from exc
    from services.reference_layout.fidelity_policy import identity
    if frozen != identity(job.get('reference_layout_snapshot')):
        raise RuntimeError('Native reference snapshot changed before job creation')
