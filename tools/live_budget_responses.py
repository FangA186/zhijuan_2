"""Trusted Responses API profile and accounting helpers for the local relay."""
from __future__ import annotations

import json
import hashlib
import os
import re

try:
    from tools.deepseek_json_contract import output_schema
except ModuleNotFoundError:
    from deepseek_json_contract import output_schema

PROVIDER = "custom:totokens"
MODEL = "deepseek-flash"
UPSTREAM = os.getenv("ZHIJUAN_UPSTREAM_URL", "https://api.deepseek.com/responses")
ROLE_PATTERN = re.compile(r"Role:\s*([A-Za-z0-9_-]+)\.")
RUN_REF_PATTERN = re.compile(r"Run-Ref: ([A-Za-z0-9][A-Za-z0-9._:-]{0,159})\Z")
ROLES = {"requirements_interpreter", "requirements_reviewer", "planner_repair", "student_author", "planner", "author", "solver", "reviewer", "exam_reviewer", "template_search",
         "template_parser", "template_structure_parser", "template_structure_repair", "template_semantic_rebind", "workbench_command"}


def configured_model() -> str:
    return os.getenv("ZHIJUAN_GPT_MODEL_ID", MODEL)


def _instructions(body: dict) -> str:
    value = body.get("instructions")
    if isinstance(value, str):
        return value
    messages = body.get("messages")
    if isinstance(messages, list):
        return "\n".join(m.get("content", "") for m in messages
                          if isinstance(m, dict) and m.get("role") == "system"
                          and isinstance(m.get("content"), str))
    return ""


def declared_role(body: dict) -> str | None:
    markers = ROLE_PATTERN.findall(_instructions(body))
    return markers[0] if len(markers) == 1 and markers[0] in ROLES else None


def trusted_run_ref(body: dict) -> str | None:
    if declared_role(body) not in {"requirements_interpreter", "requirements_reviewer", "planner_repair", "student_author", "planner", "template_parser", "template_structure_parser", "template_structure_repair", "template_semantic_rebind"}:
        return None
    refs = [line for line in _instructions(body).splitlines() if line.startswith("Run-Ref:")]
    match = RUN_REF_PATTERN.fullmatch(refs[0]) if len(refs) == 1 else None
    return match.group(1) if match else None


def model_allowed_for_role(model: object, role: str | None) -> bool:
    return role in ROLES and model == configured_model()


def prepare_request(body: dict) -> dict:
    """Discard client-controlled routing, tools, storage, and output schemas."""
    if not isinstance(body, dict) or set(body) - {
        "model", "provider", "instructions", "input", "messages", "stream", "store",
        "max_output_tokens", "max_tokens", "reasoning", "text", "metadata", "include",
        "parallel_tool_calls", "prompt_cache_key", "prompt_cache_retention", "tools", "tool_choice",
    }:
        raise ValueError("unsupported request")
    if body.get("tools", []) not in ([], None):
        raise ValueError("tools are not allowed")
    if body.get("parallel_tool_calls") not in (None, True, False):
        raise ValueError("invalid parallel_tool_calls")
    if body.get("include") not in (None, []) and body.get("include") != ["reasoning.encrypted_content"]:
        raise ValueError("unsupported include")
    cache_key = body.get("prompt_cache_key")
    if cache_key is not None and (not isinstance(cache_key, str) or len(cache_key) > 64
                                  or not re.fullmatch(r"[A-Za-z0-9_.:-]+", cache_key)):
        raise ValueError("invalid prompt_cache_key")
    retention = body.get("prompt_cache_retention")
    if retention not in (None, "in-memory", "24h"):
        raise ValueError("invalid prompt_cache_retention")
    role = declared_role(body)
    if role is None or not isinstance(body.get("input", body.get("messages")), (str, list)):
        raise ValueError("unsupported request")
    if role in {"requirements_interpreter", "requirements_reviewer", "planner_repair", "student_author", "planner", "template_parser", "template_structure_parser", "template_structure_repair", "template_semantic_rebind"} and trusted_run_ref(body) is None:
        raise ValueError("missing trusted run reference")
    source = dict(body)
    source.pop("provider", None)
    source.pop("messages", None)
    for key in ("include", "parallel_tool_calls", "prompt_cache_key", "prompt_cache_retention",
                "tools", "tool_choice", "metadata"):
        source.pop(key, None)
    source["model"] = configured_model()
    source["store"] = False
    source["stream"] = body.get("stream") is True
    source["reasoning"] = {"effort": "high" if role == "student_author" else "xhigh"}
    source.pop("max_tokens", None)
    try:
        from tools.scoped_output_schema import schema_for_input, input_context
    except ModuleNotFoundError:
        from scoped_output_schema import schema_for_input, input_context
    context = input_context(body)
    base_schema = output_schema(role)
    schema = schema_for_input(role, context, base_schema=base_schema)
    scoped = schema != base_schema
    if 'Output-Contract: scoped-v1' in _instructions(body) and not scoped:
        raise ValueError('OUTPUT_SCOPE_MISSING')
    # DeepSeek's Responses API rejects anyOf object schemas; fall back to JSON mode
    # and keep the same local schema validation after the call.
    mode = os.getenv("ZHIJUAN_OUTPUT_SCHEMA_MODE", "json_schema")
    if mode == "auto":
        mode = "json_object" if "api.deepseek.com" in UPSTREAM else "json_schema"
    if mode == "json_schema" and "api.deepseek.com" in UPSTREAM:
        try:
            from tools.deepseek_schema_compat import for_deepseek
        except ModuleNotFoundError:
            from deepseek_schema_compat import for_deepseek
        schema = for_deepseek(schema)
    if mode == "json_object":
        instructions = _instructions(body)
        if "json" not in instructions.lower():
            source["instructions"] = (source.get("instructions") or "") + "\nReturn one JSON object only."
        source["text"] = {"format": {"type": "json_object"}}
        print(json.dumps({'event': 'structured_output_contract', 'role': role, 'scoped': scoped,
            'mode': 'json_object',
            'schema_sha256': hashlib.sha256(json.dumps(schema, sort_keys=True).encode()).hexdigest(),
            'task_ref': trusted_run_ref(body)}), flush=True)
        return source
    source["text"] = {"format": {"type": "json_schema", "name": f"{role}_{'scoped_' if scoped else ''}result",
                                  "strict": True, "schema": schema}}
    print(json.dumps({'event': 'structured_output_contract', 'role': role, 'scoped': scoped,
        'mode': 'json_schema',
        'schema_sha256': hashlib.sha256(json.dumps(schema, sort_keys=True).encode()).hexdigest(),
        'task_ref': trusted_run_ref(body)}), flush=True)
    return source


def usage_metadata(usage: object) -> dict:
    usage = usage if isinstance(usage, dict) else {}
    incoming, outgoing = usage.get("input_tokens"), usage.get("output_tokens")
    total = usage.get("total_tokens")
    if (isinstance(incoming, int) and not isinstance(incoming, bool) and incoming >= 0
            and isinstance(outgoing, int) and not isinstance(outgoing, bool) and outgoing >= 0):
        total = total if isinstance(total, int) and not isinstance(total, bool) else incoming + outgoing
        if total == incoming + outgoing:
            return {"prompt_tokens": incoming, "completion_tokens": outgoing, "total_tokens": total}
    return {}


def response_metadata(payload: dict) -> dict:
    return {"usage": usage_metadata(payload.get("usage")),
            "provider_model": _safe_token(payload.get("model")),
            "provider_request_id": _safe_token(payload.get("id"))}


def _safe_token(value: object) -> str | None:
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}", value):
        return None
    return value


def public_response(payload: dict) -> dict:
    if __package__:
        from tools.live_budget_public_response import public_response as project
    else:
        from live_budget_public_response import public_response as project
    return project(payload)


def stream_event_metadata(event: dict, diagnostics: dict) -> None:
    name = event.get("type")
    response = event.get("response") if isinstance(event.get("response"), dict) else {}
    for key, value in (("provider_model", response.get("model")), ("provider_request_id", response.get("id"))):
        safe = _safe_token(value)
        if safe is not None:
            diagnostics[key] = safe
    if name in {"response.completed", "response.failed", "response.incomplete"}:
        diagnostics["terminal_event"] = name
        diagnostics["usage"] = usage_metadata(response.get("usage"))
        reason = (response.get("incomplete_details") or {}).get("reason")
        diagnostics["finish_reason"] = reason if reason in {"max_output_tokens", "content_filter"} else name.split(".")[1]


def public_stream_event(event: dict) -> dict | None:
    if __package__:
        from tools.live_budget_public_response import public_stream_event as project
    else:
        from live_budget_public_response import public_stream_event as project
    return project(event)


def encode_public_sse_frame(frame: list[bytes], diagnostics: dict) -> bytes:
    if __package__:
        from tools.live_budget_sse import encode_public_sse_frame as encode
    else:
        from live_budget_sse import encode_public_sse_frame as encode
    return encode(frame, diagnostics)
