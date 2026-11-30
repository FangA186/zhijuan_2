"""Only source-bound AI suggestions may prefill scope; no regex/document guessing."""

def requirements_hint(state, session=None):
    record = state.get('scope_prefill') or {}
    status = record.get('status')
    if not status: return None
    if status in {'READY','NEEDS_REVIEW'}:
        if session is None: return None
        from .scope_prefill_contract import epoch
        try: current = epoch(session) == record.get('epoch')
        except Exception: current = False
        if not current: status = 'STALE'
    result = record.get('result') or {}
    messages = {'RUNNING': 'AI正在整理考查范围，请稍候。',
                'FAILED': 'AI范围整理失败，材料已保留；当前没有有效范围建议。',
                'RECONCILING': 'AI运行结果待核对，不会自动重复调用。',
                'STALE': '材料或要求已变化，旧范围建议未应用。'}
    return {'source': 'AI范围建议（待确认）', 'status': status,
            'scope': result.get('scope_text', '') if status in {'READY','NEEDS_REVIEW'} else '',
            'requirements': result.get('requirements', []) if status in {'READY','NEEDS_REVIEW'} else [],
            'questions': result.get('questions', []) if status in {'READY','NEEDS_REVIEW','NO_SCOPE'} else [],
            'message': messages.get(status, '')}
