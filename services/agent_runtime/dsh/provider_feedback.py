"""Content-free provider retry metadata; never forward provider text or reasoning."""
REASONS = {'SERVER', 'RATE_LIMIT', 'TIMEOUT', 'TRANSPORT', 'EMPTY_RESPONSE'}


def safe_retry(value):
    if not isinstance(value, dict):
        return None
    count, limit = value.get('retry_count'), value.get('retry_limit')
    status, reason = value.get('http_status'), value.get('reason')
    if (type(count) is not int or type(limit) is not int or not 1 <= count <= limit <= 20
            or not isinstance(reason, str) or reason not in REASONS):
        return None
    result = {'retry_count': count, 'retry_limit': limit, 'reason': reason}
    if type(status) is int and 400 <= status <= 599:
        result['http_status'] = status
    return result


def retry_activity(event):
    if not isinstance(event, dict) or event.get('type') != 'llm/retry':
        return None
    data = event.get('data')
    if not isinstance(data, dict):
        return None
    failure = data.get('failure')
    if not isinstance(failure, dict):
        return None
    retry = safe_retry({'retry_count': data.get('retry'), 'retry_limit': data.get('maxRetries'),
                        'reason': failure.get('code'), 'http_status': failure.get('status')})
    return {'event': 'provider.retry', **retry} if retry else None
