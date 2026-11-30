"""Classify transport terminal failures without exposing provider error text."""
import re

_QUOTA_CODES = frozenset({
    'quota', 'insufficient_quota', 'insufficient_balance',
    'quota_exceeded', 'balance_insufficient', 'billing_not_active',
})
_QUOTA_PHRASES = (
    'insufficient balance', 'insufficient quota', 'quota exceeded',
    'out of credits', 'exceeded your current quota',
    '余额不足', '配额不足', '额度不足', '欠费',
)


def _embedded_token(message, pattern):
    match = re.search(pattern, message)
    return match.group(1) if match else ''


def _is_local_auth(failure, status, diagnostics, message):
    code = str(failure.get('code') or '').strip().lower()
    etype = str(failure.get('type') or '').strip().lower()
    if code == 'local_proxy_auth_failed' or etype == 'local_proxy_auth_error':
        return True
    if 'local_proxy_auth_failed' in message or 'local proxy authentication failed' in message:
        return True
    if status == 403 and isinstance(diagnostics, list) and diagnostics:
        last = diagnostics[-1]
        if isinstance(last, dict) and last.get('stage') == 'local_auth' and last.get('status') == 403:
            return True
    return False


def terminal_failure_code(kind, reason=None, diagnostics=None):
    failure = (reason or {}).get('error') or (reason or {}).get('failure') or {}
    if not isinstance(failure, dict):
        failure = {}
    if failure.get('code') == 'TRANSPORT':
        return 'DSH_PROVIDER_TRANSPORT_ERROR'
    status = failure.get('status')
    message = str(failure.get('message') or '').strip().lower()
    upstream_status = failure.get('upstream_status')
    if upstream_status is None:
        raw_status = _embedded_token(message, r'"upstream_status"\s*:\s*(\d{3})')
        upstream_status = int(raw_status) if raw_status.isdigit() else None
    code = str(failure.get('code') or '').strip().lower()
    pcode = (str(failure.get('provider_error_code') or '').strip().lower()
             or _embedded_token(message, r'"provider_error_code"\s*:\s*"([a-z0-9_]+)"'))
    if _is_local_auth(failure, status, diagnostics, message):
        return 'DSH_LOCAL_PROXY_AUTH_FAILED'
    if (status == 402 or upstream_status == 402 or code in _QUOTA_CODES or pcode in _QUOTA_CODES
            or (status in (403, 502) and any(phrase in message for phrase in _QUOTA_PHRASES))):
        return 'DSH_PROVIDER_BALANCE_INSUFFICIENT'
    if status in (401, 403) or upstream_status in (401, 403):
        return 'DSH_PROVIDER_AUTH_FAILED'
    if status == 429 or upstream_status == 429 or 'rate_limit' in code or 'rate_limit' in pcode:
        return 'DSH_PROVIDER_RATE_LIMITED'
    if type(status) is int and 500 <= status <= 599:
        return 'DSH_PROVIDER_SERVER_ERROR'
    return {'max-tokens': 'DSH_OUTPUT_TRUNCATED', 'error': 'DSH_AGENT_ERROR',
            'cancelled': 'DSH_CANCELLED'}.get(kind, 'DSH_TERMINAL_FAILED')


def resolve_terminal_error(finish, tracker, client):
    """Refine terminal failure code using local loopback proxy diagnostics if available."""
    code = tracker.terminal_error_code or terminal_failure_code(finish)
    diagnostics = getattr(getattr(client, 'provider_proxy', None), 'diagnostics', None)
    if code == 'DSH_PROVIDER_AUTH_FAILED' and isinstance(diagnostics, list) and diagnostics:
        last = diagnostics[-1]
        if isinstance(last, dict) and last.get('stage') == 'local_auth' and last.get('status') == 403:
            return 'DSH_LOCAL_PROXY_AUTH_FAILED'
    return code
