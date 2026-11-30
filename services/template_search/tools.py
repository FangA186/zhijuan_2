"""The narrow job-bound MCP search/read tool surface."""
from __future__ import annotations

import os
from uuid import UUID

from .job_repository import TemplateSearchJobRepository
from .records import TemplateRecords
from .repository import TemplateRepository
from .read_tool import read_bound_url
from .search_tool import search_bound_job

TOOLS = [
    {"name": "web_search", "description": "Search the public web for the current teacher-selected exam context.",
     "inputSchema": {"type": "object", "properties": {"query": {"type": "string", "maxLength": 600}},
                     "required": ["query"], "additionalProperties": False}},
    {"name": "web_read", "description": "Safely read one public URL returned by this search round.",
     "inputSchema": {"type": "object", "properties": {"url": {"type": "string", "maxLength": 8192}},
                     "required": ["url"], "additionalProperties": False}},
]


class TemplateSearchTools:
    def __init__(self):
        self.jobs = TemplateSearchJobRepository()
        self.templates = TemplateRepository(jobs=self.jobs.jobs)
        self.records = TemplateRecords(self.templates)
        self.job_id = os.environ.get("ZHIJUAN_TEMPLATE_SEARCH_JOB_ID", "")
        try:
            UUID(self.job_id)
        except ValueError as exc:
            raise RuntimeError("trusted search runtime job binding is missing") from exc

    def call(self, name: str, arguments: dict):
        if not isinstance(arguments, dict):
            raise ValueError("tool arguments are invalid")
        if name == "web_search" and set(arguments) == {"query"}:
            return search_bound_job(self.jobs, self.job_id, arguments["query"])
        if name == "web_read" and set(arguments) == {"url"}:
            return read_bound_url(self.jobs, self.records, self.job_id, arguments["url"])
        raise ValueError("tool name or arguments are invalid")
