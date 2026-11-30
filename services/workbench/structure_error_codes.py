"""Allowlisted structure failure codes; never publish raw provider/file diagnostics."""
import re


def safe_structure_error(job):
    code = job.get("error_code")
    from .structure_failure import ERRORS
    raw = job.get('error')
    if isinstance(raw, str) and raw in ERRORS:
        return raw
    if raw == '原件隔离预处理未能确认完整性；未调用模型：原卷含外部链接资源，请先将图片等资源嵌入文档':
        return 'NATIVE_CAPABILITY_UNTRUSTED_RELATION:EXTERNAL'
    if isinstance(code, str) and code in ERRORS:
        return code
    render_errors = {
        '原件隔离预处理未能确认完整性；未调用模型：PDF字体或页面内容未能完整渲染，请使用嵌入字体的原件或修复渲染环境',
        '原件隔离预处理未能确认完整性；未调用模型：PDF字体映射数据缺失（Adobe CMap）；请修复服务器PDF渲染环境，原件无需重新上传',
    }
    if job.get('error') in render_errors:
        return 'HERMES_PDF_RENDER_ENVIRONMENT'

    if job.get("error") == "结构引用了不存在的原卷页码":
        return "HERMES_STRUCTURE_SOURCE_PAGE_INVALID"
    if job.get("error") == "NATIVE_SELECTOR_INVALID":
        return "HERMES_STRUCTURE_BINDING_INVALID"
    if isinstance(code, str) and re.fullmatch(r"HERMES_[A-Z0-9_]+(?::[A-Za-z0-9_.:/\[\]-]{1,160})?", code):
        return code
    return None


