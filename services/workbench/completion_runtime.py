"""One bounded Hermes planner call; uncertain results use GET-only reconciliation."""
import copy
import hashlib
from datetime import datetime
from pathlib import Path
from reference_code.adapter_contract import RunRequest, RunResult
from services.api.settings import settings
from services.workbench.command_runtime import WorkbenchCommandRuntime
from services.workbench.template_completion import missing_fields
from services.blueprint.planner import SCHEMA


class TemplateCompletionRuntime(WorkbenchCommandRuntime):
    @staticmethod
    def expired_before_dispatch(job):
        """Only local start-after-deadline evidence proves no admission was possible."""
        if job.get('hermes_run_id') or job.get('usage'):
            return False
        try:
            started = datetime.fromisoformat(job['started_at'].replace('Z', '+00:00'))
            deadline = datetime.fromisoformat(job['deadline_utc'].replace('Z', '+00:00'))
            return started.tzinfo is not None and deadline.tzinfo is not None and started >= deadline
        except (KeyError, TypeError, ValueError, AttributeError):
            return False

    def run(self, job, workbench, user_text, emit, cancelled):
        if self.expired_before_dispatch(job):
            return RunResult('FAILED', None, (), {}, 'DEADLINE_EXPIRED_BEFORE_ADMISSION')
        return super().run(job, workbench, user_text, emit, cancelled)

    def reconcile(self, job, workbench, user_text):
        from services.agent_runtime.validation.final_payload import decode_final_payload
        from services.agent_runtime.validation.terminal import terminal_failure
        if self.expired_before_dispatch(job):
            return RunResult('FAILED', None, (), {}, 'DEADLINE_EXPIRED_BEFORE_ADMISSION')
        run_id = job.get('hermes_run_id')
        if not isinstance(run_id, str) or not run_id.startswith('run_'):
            return RunResult('UNKNOWN', None, (), {}, 'HERMES_RECONCILE_RUN_ID_MISSING')
        try:
            state = self.adapter.get_terminal(run_id)
        except Exception:
            state = None
        if not isinstance(state, dict):
            return RunResult('UNKNOWN', None, (), {}, 'HERMES_STATUS_UNKNOWN')
        if state.get('run_id') != run_id:
            return RunResult('UNKNOWN', None, (), {}, 'HERMES_RUN_ID_MISMATCH')
        if state.get('status') in {'failed', 'cancelled', 'interrupted'}:
            failure = terminal_failure(state, state.get('usage') or {})
            if failure.status == 'UNKNOWN':
                return failure
            return RunResult('FAILED', None, (), state.get('usage') or {}, 'HERMES_RECONCILED_TERMINAL')
        if state.get('status') != 'completed' or state.get('completed') is not True or state.get('partial'):
            return RunResult('UNKNOWN', None, (), state.get('usage') or {}, 'HERMES_RECONCILIATION_PENDING')
        payload, error = decode_final_payload(self._request(job, workbench, user_text), state)
        return RunResult('FAILED' if error else 'SUCCEEDED', payload, (), state.get('usage') or {}, error)

    def _request(self, job, workbench, user_text):
        request = job['template_completion']
        schema = copy.deepcopy(SCHEMA)
        schema['properties']['slots']['maxItems'] = 0
        expected = missing_fields(request['structure'])
        schema['properties']['template_completion'].update(minItems=len(expected), maxItems=len(expected))
        schema['properties']['template_completion']['items']['properties']['question_id']['enum'] = [x['question_id'] for x in expected]
        path = Path(__file__).resolve().parents[2] / 'skills/exam-planner/SKILL.md'
        return RunRequest(task_ref=f"{job['job_id']}:planner-completion", provider='custom:totokens',
            model_id=settings.deepseek_model_id, role='planner', schema_name='blueprint-design',
            input_payload={'phase': 'template_completion', 'structure': request['structure'],
                'fields_to_complete': expected, 'teacher_requirements': request['requirements'],
                'confirmed_requirements': request['args']['changes'], 'output_schema': schema,
                'instruction': '仅为新试卷规划补齐列出的未知题型与分值，不能声称恢复了原卷不可辨内容。'
                    '保留已知分值、题数、大题及父题总分。slots返回空数组；template_completion逐项返回。'
                    '结合教师题型要求；score_x100为百分之一分。无法满足总分时明确返回conflicts。'},
            skill_bundle_hash=hashlib.sha256(path.read_bytes()).hexdigest(), policy_hash='',
            max_iterations=1, deadline_utc=job['deadline_utc'],
            capability_grant_ref='isolated-local-generation')
