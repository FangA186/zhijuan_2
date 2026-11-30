"""Isolated one-call semantic binding proposal; no question generation capability."""
import hashlib
import json
from pathlib import Path
from .structure_runtime import TemplateStructureRuntime, MAX_INPUT_BYTES
from .native_semantic_compiler import semantic_rebind_input
from .native_vision_inputs import parser_vision_inputs


class TemplateSemanticRebindRuntime(TemplateStructureRuntime):
    def _request(self, job, bundle):
        from reference_code.adapter_contract import RunRequest
        from services.api.settings import settings
        path = Path(__file__).resolve().parents[2] / 'skills/template-semantic-rebind/SKILL.md'
        payload = semantic_rebind_input(bundle, job['semantic_original_structure'], job['semantic_original_native'])
        from .semantic_selector_contract import selector_contract, sanitize_owner_input
        from .semantic_private_input import minimize_semantic_input, retained_images
        minimize_semantic_input(payload, job['semantic_original_native'])
        sanitize_owner_input(payload)
        payload['selector_contract'] = selector_contract(payload)
        from .semantic_rebind_feedback import validate_feedback
        from copy import deepcopy
        feedback = job.get('semantic_repair_feedback')
        validate_feedback(feedback, job, settings.deepseek_model_id)
        if feedback: payload['rejected_semantic_repair'] = deepcopy(feedback)
        if len(json.dumps(payload, ensure_ascii=False).encode()) > MAX_INPUT_BYTES:
            raise ValueError('语义校正输入超过限制，未调用模型')
        return RunRequest(task_ref=f"workbench-structure-{job['job_id']}", provider='custom:totokens',
            model_id=settings.deepseek_model_id, role='template_semantic_rebind',
            input_payload={'input': payload}, schema_name='native_semantic_rebind_v1',
            skill_bundle_hash=hashlib.sha256(path.read_bytes()).hexdigest(), policy_hash='', max_iterations=1,
            deadline_utc=job['deadline_utc'], capability_grant_ref='isolated-local-template-parser-no-tools',
            vision_inputs=parser_vision_inputs(bundle, job, allowed_images=retained_images(job['semantic_original_native'])))
