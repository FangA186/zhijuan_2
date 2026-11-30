"""Dispatch the workbench-specific job kinds from the shared durable queue."""

def dispatch_workbench_job(job_id, job, repository):
    if job.get('job_kind') == 'exam_batch_dispatch':
        from services.exam_batches.worker import run_batch_dispatch
        run_batch_dispatch(job_id, repository=repository)
        return True
    if job.get('job_kind') == 'presentation':
        from services.presentations.jobs import run
        run(job_id, repository=repository)
        return True
    if job.get('job_kind') == 'material_understanding':
        from services.material_understanding.worker import run_understanding
        run_understanding(job_id, repository=repository)
        return True
    if job.get('job_kind') == 'draft_style_advice':
        from services.draft_first.style_advice_worker import run_style_advice
        run_style_advice(job_id, repository=repository)
        return True
    if job.get("job_kind") in {"draft_generation", "draft_paper_operation", "draft_review"}:
        from services.draft_first.worker import run_draft_job
        run_draft_job(job_id, repository=repository)
        return True
    if job.get("job_kind") == "draft_layout":
        from services.draft_first.layout_worker import run_layout_job
        run_layout_job(job_id, repository=repository)
        return True
    if job.get("job_kind") == "draft_artifact":
        from services.draft_first.artifact_worker import run_artifact_job
        run_artifact_job(job_id, repository=repository)
        return True
    if job.get("job_kind") == "requirements_interpretation":
        from services.requirements.worker import run_interpretation
        run_interpretation(job_id, repository=repository)
        return True
    if job.get("native_bootstrap") and job.get("job_kind") == "template_parse":
        from services.workbench.native_binding_worker import run_native_binding
        run_native_binding(job_id, repository=repository)
        return True
    if job.get("job_kind") == "template_parse" and job.get("output_mode") == "structure_only":
        from services.workbench.structure_worker import run_structure_parse_job
        run_structure_parse_job(job_id, repository=repository)
        return True
    if job.get("job_kind") == "listening_audio":
        from services.listening_tts.worker import run_listening_audio
        run_listening_audio(job_id, repository=repository)
        return True
    if job.get("job_kind") == "workbench_message":
        from services.workbench.command_worker import run_workbench_message
        run_workbench_message(job_id, repository=repository)
        return True
    if job.get("job_kind") == "reference_layout":
        from services.workbench.reference_layout_worker import run_reference_layout_job
        run_reference_layout_job(job_id, repository=repository)
        return True
    if job.get("job_kind") == "reference_layout_adaptation":
        from services.workbench.layout_adaptation import run_reference_layout_adaptation
        run_reference_layout_adaptation(job_id, repository=repository)
        return True
    return False
