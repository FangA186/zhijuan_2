"""Bounded snapshot mutation and safe activity for retained search reconciliation."""

def _mutate(jobs, job_id, update):
    for _ in range(3):
        job = jobs.get(job_id)
        if not job:
            return None
        version = job["version"]
        update(job)
        try:
            return jobs.replace(job, version)
        except RuntimeError:
            continue
    return None


def _record_event(jobs, job_id: str, event: dict) -> None:
    kind = event.get("event")
    if kind == "hermes_run_admitted":
        run_id = event.get("run_id")
        if isinstance(run_id, str) and run_id.startswith("run_"):
            _mutate(jobs, job_id, lambda job: job.update(hermes_run_id=run_id))
        public = {"event": "run.admitted", "run_id": run_id}
    elif kind == "hermes_run_completed":
        public = {"event": "run.completed", "usage": event.get("usage", {})}
    elif kind == "activity":
        data = event.get("data", {})
        if data.get("event") not in {"tool.started", "tool.completed", "tool.failed", "run.started", "run.completed"}:
            return
        public = {key: data[key] for key in ("event", "tool", "duration", "error") if key in data}
    else:
        return
    _mutate(jobs, job_id, lambda job: job.setdefault("activity", []).append(public))


