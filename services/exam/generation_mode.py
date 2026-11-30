"""Immutable generation scope; absent fields retain the legacy full contract."""


def generation_mode(spec):
    mode = spec.get("generation_mode", "full")
    if mode not in {"full", "student_only"}:
        raise ValueError("不支持的出卷模式")
    return mode


def validate_job_mode(job):
    mode = generation_mode(job.get("spec_snapshot") or {})
    if job.get("generation_mode", "full") != mode:
        raise ValueError("任务与冻结规格的出卷模式不一致；没有继续调用模型")
    plan = job.get("plan_snapshot") or job.get("skeleton") or {}
    if plan.get("canonical_spec") and generation_mode(plan["canonical_spec"]) != mode:
        raise ValueError("蓝图与冻结规格的出卷模式不一致")
    return mode


def verify_mode_replay(existing, spec):
    from .job_contracts import AcceptError
    if validate_job_mode(existing) != generation_mode(spec):
        raise AcceptError(409, "GENERATION_MODE_CHANGED", "同一蓝图已有不同出卷模式任务，请先核对旧任务")
