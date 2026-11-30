"""Bounded no-tool model calls for draft-first roles."""
import hashlib
from datetime import datetime, timedelta, timezone
from reference_code.adapter_contract import RunRequest
from services.workbench.completion_runtime import TemplateCompletionRuntime

SCHEMAS = {'layout_visual_reviewer':'layout-visual-review-v1', 'style_advisor':'style-advice-v1', 'answer_layout_reader': 'answer-template-visual-v1', 'material_image_reader': 'material-image-reading-v1', 'draft_author': 'draft-generation-v1', 'paper_editor': 'paper-operation-v1',
           'scoring_planner': 'scoring-plan-v1', 'paper_reviewer': 'paper-review-v1',
           'draft_layout_mapper': 'draft-container-binding-v1', 'answer_author': 'teacher-answers-v1'}


def next_request(job, role, payload):
    attempt = len(job.get('attempts', [])) + 1
    schema = ('draft-difficulty-review-v1' if role == 'paper_reviewer'
              and payload.get('phase') == 'difficulty_classification' else SCHEMAS[role])
    return {'task_ref': f"{job['job_id']}:draft:{attempt}", 'role': role, 'payload': payload,
            'schema': schema,
            'deadline': (datetime.now(timezone.utc) + timedelta(minutes=30)).isoformat()}


class DraftRuntime(TemplateCompletionRuntime):
    def _request(self, job, workbench=None, user_text=None):
        from services.api.settings import settings
        from services.agent_runtime.skills import skill_for_role
        request = job['active_request']
        skill = skill_for_role(request['role'])
        vision = ()
        if request['role'] in {'draft_author', 'material_image_reader'}:
            from services.requirements.vision import payloads
            rows = job['input'].get('vision') or []
            if request['role'] == 'material_image_reader':
                rows = [r for r in rows if r['asset_id'] == request['payload']['asset_id'] and 'pdf_origin' in r]
                if len(rows) != 1:
                    raise ValueError('补充图片来源绑定失效')
            else:
                rows = [r for r in rows if 'pdf_origin' not in r]
            vision = payloads(rows)
        if request['role'] == 'answer_layout_reader':
            from services.requirements.vision import payloads
            vision = payloads(job['input']['spec']['paper_delivery']['answer_template']['visual']['pages'])
        if request['role'] == 'layout_visual_reviewer':
            vision = tuple(request['payload'].get('vision_inputs', []))
        return RunRequest(task_ref=request['task_ref'], provider='custom:totokens',
            model_id=settings.deepseek_model_id, role=request['role'], schema_name=request['schema'],
            input_payload={k:v for k,v in request['payload'].items() if k != 'vision_inputs'},
            skill_bundle_hash=hashlib.sha256(skill.file_path.read_bytes()).hexdigest(), policy_hash='',
            max_iterations=max(8, min(20, len(vision) + 4)) if request['role'] == 'layout_visual_reviewer' else 1,
            deadline_utc=request['deadline'],
            capability_grant_ref=('isolated-layout-visual-review-tools'
                                  if request['role'] == 'layout_visual_reviewer'
                                  else 'isolated-draft-first-no-tools'),
            vision_inputs=vision,
            material_paths=(tuple(request['payload'].get('material_paths', []))
                            if request['role'] == 'layout_visual_reviewer'
                            else tuple(job['input'].get('material_paths', []))
                            if request['role'] == 'draft_author' else ()))
