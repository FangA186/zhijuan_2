"""Reconcile durable generation and workbench jobs after worker restarts."""
from services.api.repositories import PostgresJobRepository


def reconcile_stale(*, repository=None) -> int:
    repo = repository or PostgresJobRepository()
    count = repo.reconcile_stale()
    if repository is None:
        from services.template_documents.reconciliation import reconcile_pending_template_parse_jobs
        count += reconcile_pending_template_parse_jobs()
        from services.workbench.command_worker import reconcile_pending_workbench_messages
        count += reconcile_pending_workbench_messages()
        from services.workbench.generation_workflow import reconcile_workbench_generation
        count += reconcile_workbench_generation()
        from services.workbench.layout_jobs import LayoutJobRepository
        count += LayoutJobRepository(repo).requeue_local_reconciling()
    return count
