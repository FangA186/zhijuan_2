"""Map a native terminal state to the neutral result without trusting prose."""
from __future__ import annotations

from ..contract import AgentResult as RunResult


def terminal_failure(state, usage):
    error = str(state.get('error', ''))
    if 'provider_output_truncated' in error:
        return RunResult('FAILED', None, (), usage, 'HERMES_OUTPUT_TRUNCATED')
    if 'provider_stream_invalid_json' in error:
        return RunResult('FAILED', None, (), usage, 'HERMES_OUTPUT_INVALID')
    if ('upstream_result_unknown' in error
            or 'Codex Responses stream did not emit a terminal response' in error):
        return RunResult('UNKNOWN', None, (), usage, 'HERMES_PROVIDER_RECONCILE')
    return RunResult('FAILED', None, (), usage, 'HERMES_PARTIAL' if state.get('partial') else 'HERMES_FAILED')