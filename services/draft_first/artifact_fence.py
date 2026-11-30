"""Late model/render results never cross an interrupted artifact job."""
def artifact_job_active(job):
    return bool(job and job.get('status') == 'RUNNING' and not job.get('stop_requested') and not job.get('control_interrupt'))
