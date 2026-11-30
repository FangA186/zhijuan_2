"""Generate frozen slots through the configured agent engine, then collect independent, version-bound checks."""
from __future__ import annotations

import os
from typing import Any
from ..api.store import store, store_for_exam
from ..api.settings import settings
from ..agent_runtime import get_agent_runner
from .generation_context import GenerationFailure
from .question_revisions import parse_edit_revision


class QuestionService:
    @staticmethod
    def get_adapter():
        return get_agent_runner(settings.agent_engine, default_model=settings.deepseek_model_id, timeout=360)

    @staticmethod
    def _current_results(exam_id: str):
        from .job_service import GenerationJobService
        if not __import__('os').getenv('DATABASE_URL'):
            return None
        repo = GenerationJobService.repository()
        return repo.current_results(exam_id)

    @classmethod
    def list_candidates(cls, exam_id: str = 'current') -> list[dict[str, Any]]:
        results = cls._current_results(exam_id)
        return [{**r['candidate'], 'edit_revision': r['edit_revision']} for r in results] if results is not None else (store if exam_id == "current" else store_for_exam(exam_id)).get_candidates()

    @classmethod
    def get_validation(cls, exam_id: str = 'current') -> dict:
        results = cls._current_results(exam_id)
        return {r['candidate']['public']['local_id']:r['validation'] for r in results} if results is not None else (store if exam_id == "current" else store_for_exam(exam_id)).get_validation()

    @classmethod
    def get_candidate(cls, local_id: str, exam_id: str = 'current') -> dict | None:
        return next((c for c in cls.list_candidates(exam_id) if c.get('public', {}).get('local_id') == local_id), None)

    @classmethod
    def update_candidate(cls, candidate: dict, exam_id: str = 'current', *, if_match: str | None = None) -> dict:
        if os.getenv('DATABASE_URL'):
            from ..api.repositories import PostgresJobRepository
            token = parse_edit_revision(if_match)
            public = candidate.get('public') if isinstance(candidate, dict) else None
            local_id = public.get('local_id') if isinstance(public, dict) else None
            result = PostgresJobRepository().revise_candidate(exam_id, local_id, candidate, token)
            return result
        from ..agent_runtime.validation.schema_validator import validate_candidate as validate_structure
        validate_structure(candidate)
        clean = dict(candidate)
        clean.pop('edit_revision', None)
        return (store if exam_id == "current" else store_for_exam(exam_id)).update_candidate(clean)

    @classmethod
    def generate_slot_result(cls, local_id: str, exam_id: str = 'current', **kwargs) -> dict:
        from .question_generation import generate
        return generate(cls, local_id, exam_id, **kwargs)

    @classmethod
    def regenerate_question_slot(cls, local_id: str, exam_id: str = 'current') -> dict:
        # Until per-question revision jobs are integrated, never make synchronous untracked calls.
        raise ValueError('Single-question regeneration requires a versioned queued job; use a confirmed full blueprint')
