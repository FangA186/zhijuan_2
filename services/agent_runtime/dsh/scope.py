"""Pure request scoping helpers shared by the dsh adapter and its tests."""
from __future__ import annotations

import dataclasses
import time
from datetime import datetime

from services.agent_runtime.contract import AgentRequest
from services.agent_runtime.skills import skill_for_role

ENGINE = "deepseek_harness"
from .office_runtime import bundled_version
ENGINE_VERSION = bundled_version()


def scoped_request(request: AgentRequest, default_model: str, engine_version: str = ENGINE_VERSION) -> AgentRequest:
    skill = skill_for_role(request.role)
    return dataclasses.replace(request, provider="deepseek-official", model_id=default_model,
                               engine=ENGINE, engine_version=engine_version,
                               input_payload={"skill_name": skill.name,
                                              "skill_instructions": skill.system_prompt,
                                              "input": dict(request.input_payload)})


def deadline_ts(request: AgentRequest) -> float:
    if not request.deadline_utc:
        return time.time() + 60
    try:
        return datetime.fromisoformat(request.deadline_utc.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return -1.0