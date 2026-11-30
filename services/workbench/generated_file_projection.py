"""Current native drafts are reviewable artifacts, never layout approval."""
from uuid import NAMESPACE_URL, uuid5
from .native_template_workflow import digest


def generated_pdf_for_word(file, data, job):
    """Pair only current files; never select an archived render of the same job."""
    if file.get('kind') != 'generated' or file.get('status') != 'READY':
        return None
    native = ((job or {}).get('generation_mode') == 'student_only'
        and ((job or {}).get('reference_layout_snapshot') or {}).get('mode') in {'native','pdf_components'})
    if native and not current_native_draft(file, data, job):
        return None
    candidates = [asset for asset in data.get('files', [])
        if asset.get('kind') == 'generated' and asset.get('status') == 'READY'
        and asset.get('media_type') == 'application/pdf'
        and all(asset.get(key) == file.get(key)
                for key in ('job_id', 'audience', 'version', 'exam_id', 'session_id'))
        and (not native or current_native_draft(asset, data, job))]
    return candidates[0] if len(candidates) == 1 else None


def current_native_draft(file, data, job):
    state = data.get('state') or {}
    workflow = state.get('workflow') or {}
    frozen = (job or {}).get('reference_layout_snapshot') or {}
    report = workflow.get('render_fit_report') or {}
    structure = state.get('structure') or {}
    native = state.get('native_template') or {}
    manifest = native.get('manifest') or {}
    validation = native.get('system_validation') or {}
    job_id = (job or {}).get('job_id')
    if (not job_id or job.get('status') != 'COMPLETED' or job.get('generation_mode') != 'student_only'
            or frozen.get('mode') not in {'native','pdf_components'} or workflow.get('stage') != 'completed'
            or workflow.get('generation_mode') != 'student_only'
            or workflow.get('file_job_id') != job_id or workflow.get('generation_job_id') != job_id
            or job.get('exam_id') != data.get('exam_id')
            or job.get('workbench_session_id') != data.get('session_id')
            or file.get('kind') != 'generated' or file.get('status') != 'READY'
            or file.get('audience') != 'student' or file.get('job_id') != job_id
            or file.get('template_id') != job_id or file.get('version') != job.get('revision')
            or file.get('exam_id') != data.get('exam_id') or file.get('session_id') != data.get('session_id')
            or report.get('status') != 'REVIEW' or report.get('accepted') is not False):
        return False
    if frozen.get('mode')=='pdf_components':
        from .pdf_component_projection import pdf_component_projection
        record=state.get('pdf_component_template') or {}
        binding=record.get('binding') or {}
        if (not pdf_component_projection(state) or frozen.get('component_digest')!=binding.get('digest')
                or frozen.get('backgrounds_digest')!=digest(record.get('backgrounds'))
                or frozen.get('source_basis_digest')!=digest(record.get('source_basis'))
                or report.get('component_digest')!=binding.get('digest')
                or report.get('source_sha256')!=frozen.get('source_sha256')
                or report.get('mechanical_pdf_validation',{}).get('status')!='PASS'):
            return False
        return _matches_current_bytes(file,job_id,report)
    if (validation.get('status') != 'DRAFT_ONLY_READY' or validation.get('publication_approved') is not False
            or frozen.get('template_id') != structure.get('template_id')
            or frozen.get('structure_version') != structure.get('version')
            or frozen.get('structure_digest') != digest(structure)
            or frozen.get('semantic_digest') != native.get('semantic_digest')
            or frozen.get('source_sha256') != manifest.get('source_sha256')
            or frozen.get('manifest_digest') != manifest.get('manifest_digest')
            or report.get('source_sha256') != frozen.get('source_sha256')
            or report.get('manifest_digest') != frozen.get('manifest_digest')):
        return False
    return _matches_current_bytes(file,job_id,report)


def _matches_current_bytes(file,job_id,report):
    ext = {'application/pdf': 'pdf',
           'application/vnd.openxmlformats-officedocument.wordprocessingml.document': 'docx'}.get(file.get('media_type'))
    from .generated_file_identity import matches_generated_file
    return bool(ext and report.get(f'student_{ext}_sha256') and
        matches_generated_file(file, job_id, ext, report[f'student_{ext}_sha256']))
