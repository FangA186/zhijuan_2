"""Safe, non-sensitive error categories retained for source reconciliation."""
import re


def failure_reason(error: BaseException, *, pdf: bool = False) -> str:
    chain, current = [], error
    for _ in range(5):
        chain.append(current)
        current = current.__cause__ or current.__context__
        if current is None:
            break
    names = {type(item).__name__ for item in chain}
    messages = " ".join(str(item) for item in chain)
    if "SSLCertVerificationError" in names:
        return "TLS_CERTIFICATE_REJECTED"
    if names & {"BrokenPipeError", "RemoteDisconnected", "IncompleteRead"}:
        return "INCOMPLETE_RESPONSE"
    if names & {"TimeoutError", "ReadTimeout", "ConnectTimeout"} or "超时" in messages:
        return "FETCH_TIMEOUT"
    if match := re.search(r"HTTP\s+(\d{3})", messages):
        return f"HTTP_{match.group(1)}"
    if "类型不在允许范围" in messages:
        return "MIME_NOT_ALLOWED"
    if "PDF signature missing" in messages:
        return "PDF_SIGNATURE_MISMATCH"
    if any(label in messages for label in ("非公网", "私网", "本机", "私有地址")):
        return "ADDRESS_REJECTED"
    if "重定向" in messages:
        return "REDIRECT_REJECTED"
    if "超过大小" in messages:
        return "SIZE_LIMIT_EXCEEDED"
    if pdf:
        return "PDF_NOT_READABLE"
    return "SOURCE_FETCH_REJECTED"
