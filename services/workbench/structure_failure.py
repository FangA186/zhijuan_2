"""Public, actionable parser diagnostics from trusted codes and bounded metadata."""
from services.agent_runtime.dsh.provider_feedback import safe_retry

SOURCE_ERRORS = {
    'NATIVE_CAPABILITY_UNTRUSTED_RELATION:MISSING': 'Word 中有图片或嵌入对象缺少有效引用。',
    'NATIVE_CAPABILITY_UNTRUSTED_RELATION:EXTERNAL': 'Word 中有图片或嵌入对象引用了外部资源。',
    'NATIVE_CAPABILITY_UNTRUSTED_RELATION:TARGET': 'Word 中有图片或嵌入对象，其引用无法定位到文档内的文件。',
    'NATIVE_CAPABILITY_DOCUMENT_INVALID': 'Word 正文无法读取。',
    'NATIVE_CAPABILITY_DUPLICATE_RELATION': 'Word 中存在重复的资源编号，无法确认图片对应关系。',
    'NATIVE_CAPABILITY_IMAGE_FORMAT_MISMATCH': 'Word 内嵌图片的格式与内容不一致。',
    'DOCX_IMAGE_REFERENCE_MISSING': 'Word 中的图片引用无法定位到原图。',
    'DOCX_IMAGE_UNSUPPORTED': 'Word 中有图片未能安全解码。',
}
MINERU_ERRORS = {
    'MINERU_MEMORY_LIMIT': '本次文件超出本地解析内存限制，请拆分参考卷后重新上传。',
    'MINERU_RUNTIME_UNAVAILABLE': '本地 MinerU 程序或模型尚未就绪，请管理员恢复解析环境后重试。',
    'MINERU_ISOLATION_UNAVAILABLE': 'MinerU 的离线隔离环境不可用，请管理员检查运行配置。',
    'MINERU_TIMEOUT': 'MinerU 读取文件超时，可拆分文件后重新上传。',
    'MINERU_BLOCK_UNREADABLE': 'MinerU 未读出完整内容，请核对原件清晰度或更换参考卷。',
    'MINERU_PARSE_FAILED': 'MinerU 文件解析失败，请查看任务记录或用完整的 Word/PDF 重新上传。',
    'MINERU_IMAGE_INVALID': 'MinerU 输出的图像无法核验，请检查图像或重新导出文件。',
    'MINERU_OUTPUT_INVALID': 'MinerU 输出无法读取，请检查解析环境。',
    'MINERU_OUTPUT_INCOMPLETE': 'MinerU 输出的页数或内容不完整，请核对文件后重新解析。',
}
ERRORS = {
    **SOURCE_ERRORS, **MINERU_ERRORS,
    'NATIVE_CAPABILITY_UNTRUSTED_RELATION': '上次解析停在 Word 绘图引用检查。',
    'HERMES_PDF_RENDER_ENVIRONMENT': '文件已上传，但服务器 PDF 字体或中文映射环境未能完成渲染；尚未调用模型。',
    'HERMES_LOCAL_PARSE_PHASE_EXPIRED': '本地解析阶段已过期；原任务保留，不自动重发。',
    'HERMES_STRUCTURE_SOURCE_PAGE_INVALID': '参考卷页码校验失败：分析结果引用了文件中不存在的页面。',
    'HERMES_STRUCTURE_BINDING_INVALID': '原版式绑定校验失败：部分题目或材料的对应关系无效。',
    'HERMES_DEADLINE_EXPIRED_BEFORE_ADMISSION': '任务等待或准备期间已超过期限，未发送模型请求。',
    'HERMES_UPSTREAM_RESULT_UNKNOWN': '上游响应结果尚未确认；任务保留在核对状态。',
    'HERMES_STREAM_INCOMPLETE': '上游响应流未返回完整终态；任务结果尚未确认。',
    'HERMES_OUTPUT_INVALID': '模型未返回有效的参考卷结构，结果未通过格式或一致性校验。',
    'HERMES_OUTPUT_INVALID:EMPTY_SECTIONS': '参考卷未识别到任何试题；请核对是否将试卷说明、考试大纲或答题卡设成了参考卷。',
    'HERMES_OUTPUT_TRUNCATED': '模型返回的参考卷结构被截断，未保存不完整结果。',
    'HERMES_RECONCILED_TERMINAL': '上游解析调用已终止且没有返回内容（网络或服务中断）。',
    'DSH_PROVIDER_BALANCE_INSUFFICIENT': '模型服务余额不足或配额已耗尽（HTTP 402/403），本次解析未完成。',
    'DSH_LOCAL_PROXY_AUTH_FAILED': '本地模型代理鉴权失败（HTTP 403），本次解析未完成。',
    'DSH_PROVIDER_AUTH_FAILED': '模型服务认证失败，本次解析未完成。',
    'DSH_PROVIDER_RATE_LIMITED': '模型服务请求过于频繁（HTTP 429），本次解析未完成。',
    'DSH_PROVIDER_TRANSPORT_ERROR': '模型服务连接中断，没有收到完整解析结果。',
    'DSH_PROVIDER_SERVER_ERROR': '模型服务返回服务器错误（HTTP 5xx），本次解析未完成。',
    'DSH_OUTPUT_TRUNCATED': '模型输出达到长度上限，未保存不完整解析结果。',
    'DSH_AGENT_ERROR': '模型运行失败，未取得有效解析结果。',
}


def retry_summary(raw):
    retry = safe_retry(raw)
    if not retry:
        return None
    reason = {'SERVER': '模型服务繁忙或内部错误', 'RATE_LIMIT': '模型服务限流',
              'TIMEOUT': '模型服务响应超时', 'TRANSPORT': '模型服务连接异常',
              'EMPTY_RESPONSE': '模型服务返回空响应'}[retry['reason']]
    status = f"（HTTP {retry['http_status']}）" if retry.get('http_status') else ''
    return f"{reason}{status}；已重试 {retry['retry_count']}/{retry['retry_limit']} 次"


def structure_failure(job, code):
    if job.get('status') not in {'FAILED', 'RECONCILING'}:
        return None
    summary = ERRORS.get(code) or ERRORS.get((code or '').split(':')[0])
    if not summary:
        labels = {'preprocessing': '读取文件', 'parsing': '提取参考卷结构',
                  'validating': '核对题目结构', 'rendering': '生成空白模板'}
        from .structure_feedback import public_structure_feedback
        events = (public_structure_feedback(job) or {}).get('events', [])
        phase = next((labels[e['stage']] for e in reversed(events) if e['stage'] in labels), '处理参考卷')
        summary = f'{phase}时遇到异常，服务端尚未确认具体原因。'
    feedback = job.get('feedback')
    retry = retry_summary(feedback.get('upstream')) if isinstance(feedback, dict) else None
    if retry:
        summary = retry + '。' + summary
    action = '原件和命题要求已保留，无需重新上传；可稍后点击“重试这次上传”重新解析。'
    if job.get('status') == 'RECONCILING':
        action = '请先重新读取状态，系统不会自动重发尚未确认结果的请求。'
    elif code in SOURCE_ERRORS:
        action = '请在 WPS 或 Word 中核对图片和对象，嵌入原图并另存 DOCX，或导出显示完整的 PDF 后更换参考卷。已填要求可继续编辑。'
        return {'summary': summary, 'action': action, 'recovery': 'replace_source'}
    elif code == 'NATIVE_CAPABILITY_UNTRUSTED_RELATION':
        action = '新版已支持文本框和线条的空兼容标记。请用原文件重试解析；如提示缺图，请嵌入原图或导出 PDF 后更换参考卷。'
    elif not code or code not in ERRORS and code.split(':')[0] not in ERRORS:
        action = '原件和要求已保存。请重新读取状态；若仍显示失败，可用原件重试一次。再次失败时，请将下方诊断信息中的任务 ID 提供给维护人员。'
    elif code == 'HERMES_PDF_RENDER_ENVIRONMENT':
        action = '请修复服务器渲染环境后重试，原件无需重新上传。'
    elif code == 'DSH_PROVIDER_BALANCE_INSUFFICIENT':
        action = '请为模型服务账户充值或调整配额后重试，原件无需重新上传。'
    elif code == 'DSH_LOCAL_PROXY_AUTH_FAILED':
        action = '请管理员检查服务端本地代理鉴权配置后重试，原件无需重新上传。'
    elif code == 'DSH_PROVIDER_AUTH_FAILED':
        action = '请管理员检查模型服务认证配置后重试，原件无需重新上传。'
    elif code == 'HERMES_OUTPUT_INVALID:EMPTY_SECTIONS':
        action = '请核对附件用途，将包含试题的文件设为“原卷参考”后重新解析。'
    elif code == 'HERMES_STRUCTURE_BINDING_INVALID':
        action = '请保留原件与诊断信息，修复题目和材料绑定后重新解析。'
    return {'summary': summary, 'action': action}
