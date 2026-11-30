"""A fresh no-tool Hermes call for each interpretation/repair stage."""
from datetime import datetime, timedelta, timezone
from reference_code.adapter_contract import RunRequest
from services.workbench.completion_runtime import TemplateCompletionRuntime


class RequirementsRuntime(TemplateCompletionRuntime):
    def _request(self, job, workbench=None, user_text=None):
        from services.api.settings import settings
        request = job['active_request']
        from services.requirements.vision import payloads as vision_payloads
        vision = (vision_payloads(job['input'].get('vision'))
                  if request['role'] == 'requirements_interpreter' else ())
        return RunRequest(task_ref=request['task_ref'], provider='custom:totokens', model_id=settings.deepseek_model_id,
                          role=request['role'], schema_name=request['schema'], input_payload=request['payload'],
                          skill_bundle_hash='', policy_hash='', max_iterations=1,
                          deadline_utc=request['deadline'], capability_grant_ref='isolated-requirements-no-tools',
                          budget_group_id=job['target_exam_id'] if job.get('budget_enabled') else None, budget_required=job.get('budget_enabled', False),
                          vision_inputs=vision)


def next_request(job, role, payload):
    attempt = len(job.get('attempts', [])) + 1
    return {'task_ref': f"{job['job_id']}:requirements:{attempt}", 'role': role, 'payload': payload,
            'schema': {'requirements_interpreter': 'requirements-proposal-v1', 'requirements_reviewer': 'requirements-review-v1', 'planner_repair': 'planner-repair-v1'}[role],
            'deadline': (datetime.now(timezone.utc) + timedelta(minutes=30)).isoformat()}
