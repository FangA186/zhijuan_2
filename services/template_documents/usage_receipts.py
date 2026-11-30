"""Deduplicate trusted usage receipts by their unique Hermes task reference."""


def record_usage(jobs, job_id, usage, mutate):
    if not isinstance(usage, dict) or usage.get("source") != "budget_proxy":
        return
    task_ref = usage.get("task_ref")
    if not isinstance(task_ref, str):
        return
    job = jobs.get(job_id) or {}
    runs = list(job.get("usage_runs", []))
    if any(isinstance(item, dict) and item.get("source") == "budget_proxy"
           and item.get("task_ref") == task_ref for item in runs):
        return
    runs.append(dict(usage))
    mutate(jobs, job_id, usage_runs=runs, usage_status="reported")
