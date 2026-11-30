"""Stable import surface for the in-memory exam state store."""
from .store_candidates import ExamStoreCandidateMixin
from .store_publication import ExamStorePublicationMixin
from .store_state import ExamStoreState, ROOT, SEED_PATH
from .store_workbench import ExamStoreWorkbenchMixin
from re import fullmatch
from threading import RLock


class ExamStore(ExamStoreState, ExamStoreCandidateMixin, ExamStorePublicationMixin, ExamStoreWorkbenchMixin):
    pass


store = ExamStore("current")
_exam_stores = {"current": store}
_exam_store_lock = RLock()


def store_for_exam(exam_id: str = "current") -> ExamStore:
    """Return an isolated state object; current keeps its historical singleton identity."""
    if not isinstance(exam_id, str) or not fullmatch(r"[A-Za-z0-9][A-Za-z0-9:_-]{0,159}", exam_id):
        raise ValueError("invalid exam_id")
    with _exam_store_lock:
        if exam_id not in _exam_stores:
            _exam_stores[exam_id] = ExamStore(exam_id)
        return _exam_stores[exam_id]
