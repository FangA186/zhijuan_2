"""Understanding jobs use the shared queue without the template-parser kind filter."""
from services.api.repositories import PostgresJobRepository


class UnderstandingJobs:
    def __init__(self, jobs=None):
        self.jobs = jobs or PostgresJobRepository()

    def get(self, job_id):
        job = self.jobs.get_by_job_id(job_id)
        return job if job and job.get('job_kind') == 'material_understanding' else None

    def replace(self, job, expected):
        if job.get('job_kind') != 'material_understanding':
            raise ValueError('wrong understanding job kind')
        return self.jobs.replace(job, expected)
