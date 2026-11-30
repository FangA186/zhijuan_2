"""Fast admission and read-only progress for a single bounded planner call."""
import copy
from uuid import uuid4
from services.api.planning_repository import PlanningRepository
from services.api.store import store, store_for_exam
from services.blueprint.generator import BlueprintGenerator
from .job_contracts import _now
from .generation_mode import generation_mode, validate_job_mode
from .job_service import GenerationJobService
from .template_generation import generation_template


class PlanningService:
    @staticmethod
    def current(repository=None, exam_id="current"):
        return (repository or PlanningRepository()).get(f"planning:{exam_id}")

    @staticmethod
    def public(job):
        if not job:
            return None
        return {k: copy.deepcopy(job[k]) for k in ('job_id', 'status', 'spec_revision', 'version',
            'updated_at', 'activity', 'error', 'result', 'usage', 'request_key') if k in job}

    @staticmethod
    def start(request_key, expected_revision, repository=None, exam_id="current"):
        repo = repository or PlanningRepository()
        state = store if exam_id == "current" else store_for_exam(exam_id)
        if state.get_spec_revision() != expected_revision:
            raise ValueError('配置版本已变化，请重新加载')
        spec = state.get_canonical_spec()
        template_context = generation_template(spec) if exam_id == "current" else generation_template(spec, exam_id=exam_id)
        planning_id = f"planning:{exam_id}"
        old = repo.get(planning_id)
        if old and (old.get('request_key') == request_key or old['status'] in {'QUEUED', 'RUNNING', 'RECONCILING'}):
            validate_job_mode(old)
            if generation_mode(old.get('spec_snapshot') or {}) != generation_mode(spec):
                raise ValueError('旧规划任务出卷模式不同，请先核对执行记录')
            if old['spec_revision'] != expected_revision:
                raise ValueError('旧规划任务尚未结束或待对账，请先核对执行记录')
            if old.get('skeleton', {}).get('template_snapshot') != template_context:
                raise ValueError('确认模板已变化，请重新规划')
            return old  # Lost HTTP replies and repeated clicks never duplicate a paid call.
        current = state.get_blueprint()
        skeleton = BlueprintGenerator.generate(spec, exam_id=exam_id, revision=int(current.get('revision', 0)) + 1,
                                               spec_revision=expected_revision,
                                               template_context=template_context)
        from services.workbench.repository import WorkbenchRepository
        from services.requirements.integration import attach_requirements
        session = WorkbenchRepository(repo).get(exam_id) if exam_id != 'current' else None
        if session: skeleton = attach_requirements(skeleton, session)
        if not GenerationJobService.runtime_readiness().get('ready'):
            raise ValueError('规划服务尚未就绪，请检查 Hermes、Worker 和预算服务')
        return repo.admit({'job_id': str(uuid4()), 'exam_id': planning_id, 'target_exam_id': exam_id, 'job_kind': 'planning',
            'status': 'QUEUED', 'version': 1, 'updated_at': _now(), 'started_at': None,
            'spec_revision': expected_revision, 'generation_mode': generation_mode(spec), 'spec_snapshot': spec, 'skeleton': skeleton,
            'base_plan_hash': current.get('plan_hash'), 'request_key': request_key,
            'activity': [], 'usage': {}, 'max_calls': 1})
