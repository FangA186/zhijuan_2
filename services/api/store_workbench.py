"""Session-owned workbench state accessors that refresh from PostgreSQL."""
from __future__ import annotations

import copy


class ExamStoreWorkbenchMixin:
    def get_template_selection(self):
        with self._lock:
            self._refresh()
            return copy.deepcopy(self.template_selection)

    def invalidate_template_binding(self):
        with self._lock:
            self._refresh()
            self.template_selection = None
            self.blueprint["confirmed"] = False
            self.blueprint["confirmed_by"] = None
            self.blueprint["confirmed_at"] = None
            self._persist()
