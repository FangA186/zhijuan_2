"""Pass through Responses SSE while settling only from the terminal usage event."""
from __future__ import annotations

import json
import urllib.error
import urllib.request

if __package__:
    from tools.live_budget_ledger import reserve, record_result, _LedgerMissingError
    from tools.live_budget_receipts import bind_receipt
    from tools.live_budget_responses import UPSTREAM, declared_role, encode_public_sse_frame
    from tools.live_budget_sse import safe_diagnostics, MAX_FRAME_BYTES, mark_protocol_error
    from tools.live_budget_http_diagnostics import capture_headers, phase_log, public_rejection_payload, read_bounded_error
    from tools.live_budget_stream_receipts import metadata_bytes
    from tools.live_budget_upstream import is_known_provider_rejection
else:
    from live_budget_ledger import reserve, record_result, _LedgerMissingError
    from live_budget_receipts import bind_receipt
    from live_budget_responses import UPSTREAM, declared_role, encode_public_sse_frame
    from live_budget_sse import safe_diagnostics, MAX_FRAME_BYTES, mark_protocol_error
    from live_budget_http_diagnostics import capture_headers, phase_log, public_rejection_payload, read_bounded_error
    from live_budget_stream_receipts import metadata_bytes
    from live_budget_upstream import is_known_provider_rejection


def _metadata(diagnostics):
    return metadata_bytes(diagnostics.get("provider_request_id"), diagnostics.get("provider_model"),
                          diagnostics.get("usage"),
                          error_type=diagnostics.get("provider_error_type") or ("protocol_error" if diagnostics.get("protocol_error") else None),
                          error_code=diagnostics.get("provider_error_code") or diagnostics.get("protocol_error_reason"),
                          finish_reason=diagnostics.get("finish_reason"),
                          terminal_event=None if diagnostics.get("protocol_error") else diagnostics.get("terminal_event"))


def serve_stream(handler, proxy, raw):
    status, prepared = proxy.prepare(handler.path, handler.headers.get("Authorization", ""), raw)
    if status != 200:
        handler._send_json(status, prepared)
        return
    try:
        reservation = reserve(proxy.ledger)
    except _LedgerMissingError:
        handler._send_json(503, b'{"error":"budget_proxy_ledger_missing"}')
        return
    body = json.loads(prepared)
    try:
        bind_receipt(proxy.ledger, reservation, body)
    except Exception:
        record_result(proxy.ledger, reservation, "NOT_DISPATCHED", 503)
        handler._send_json(503, b'{"error":"receipt_binding_unavailable"}')
        return
    diagnostics, started = {"prepared_bytes": len(prepared)}, False
    try:
        timeout = 600 if declared_role(body) == "student_author" else 360
        request = urllib.request.Request(UPSTREAM,
            data=prepared, method="POST", headers={
                "Authorization": f"Bearer {proxy.upstream_key}", "Content-Type": "application/json",
                "x-openai-actor-authorization": "local-image-extension"})
        proxy.mark_dispatch(body)
        phase_log(diagnostics, reservation, "before_open")
        with urllib.request.urlopen(request, timeout=timeout) as response:
            capture_headers(response, diagnostics)
            phase_log(diagnostics, reservation, "headers_received")
            if diagnostics.get("content_type") != "text/event-stream":
                phase_log(diagnostics, reservation, "non_sse_response")
                read_bounded_error(response, diagnostics)
                mark_protocol_error(diagnostics, "non_sse_content_type")
                record_result(proxy.ledger, reservation, "UNKNOWN", diagnostics.get("http_status"),
                              _metadata(diagnostics))
                print(json.dumps({"event": "responses_stream_protocol_error", "reservation": reservation,
                                  **safe_diagnostics(diagnostics)}), flush=True)
                handler._send_json(502, b'{"error":"invalid_provider_stream"}')
                return
            diagnostics["phase"] = "stream_reading"
            handler.send_response(200)
            handler.send_header("Content-Type", "text/event-stream")
            handler.send_header("Cache-Control", "no-cache")
            handler.end_headers()
            started = True
            frame = []

            def forward_frame(lines):
                output = encode_public_sse_frame(lines, diagnostics)
                if not diagnostics.get("client_disconnected"):
                    try:
                        handler.wfile.write(output)
                        handler.wfile.flush()
                    except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                        diagnostics["client_disconnected"] = True

            frame_bytes, discarding = 0, False
            for line in response:
                if discarding:
                    diagnostics["byte_count"] = diagnostics.get("byte_count", 0) + len(line)
                    if line in {b"\n", b"\r\n"}:
                        discarding = False
                    continue
                frame.append(line)
                frame_bytes += len(line)
                if frame_bytes > MAX_FRAME_BYTES:
                    forward_frame(frame)
                    frame, frame_bytes, discarding = [], 0, line not in {b"\n", b"\r\n"}
                    continue
                if line not in {b"\n", b"\r\n"}:
                    continue
                forward_frame(frame)
                frame, frame_bytes = [], 0
                if diagnostics.get("done_marker"):
                    break
            if frame:
                forward_frame(frame)
        phase_log(diagnostics, reservation, "stream_consumed")
        metadata = _metadata(diagnostics)
        if diagnostics.get("protocol_error"):
            print(json.dumps({"event": "responses_stream_protocol_error", "reservation": reservation,
                              **safe_diagnostics(diagnostics)}), flush=True)
            outcome = "INVALID_OUTPUT" if diagnostics.get("terminal_event") else "UNKNOWN"
            record_result(proxy.ledger, reservation, outcome, diagnostics.get("http_status"), metadata)
        elif diagnostics.get("terminal_event") == "response.completed":
            record_result(proxy.ledger, reservation, "SUCCEEDED", diagnostics.get("http_status"), metadata)
        elif diagnostics.get("terminal_event") in {"response.failed", "response.incomplete"}:
            outcome = "TRUNCATED_OUTPUT" if diagnostics["terminal_event"] == "response.incomplete" else "UPSTREAM_ERROR"
            record_result(proxy.ledger, reservation, outcome, diagnostics.get("http_status"), metadata)
        else:
            print(json.dumps({"event": "responses_stream_unknown", "reservation": reservation,
                              **safe_diagnostics(diagnostics, "terminal_not_completed" if diagnostics.get("terminal_event") else "missing_terminal")}), flush=True)
            record_result(proxy.ledger, reservation, "UNKNOWN", diagnostics.get("http_status"), metadata)
    except urllib.error.HTTPError as exc:
        capture_headers(exc, diagnostics)
        phase_log(diagnostics, reservation, "http_error")
        read_bounded_error(exc, diagnostics)
        exc.close()
        rejected = is_known_provider_rejection(exc.code)
        record_result(proxy.ledger, reservation, "UPSTREAM_ERROR" if rejected else "UNKNOWN", exc.code,
                      _metadata(diagnostics))
        print(json.dumps({"event": "responses_stream_unknown", "reservation": reservation,
                          **safe_diagnostics(diagnostics, "http_error")}), flush=True)
        if not started:
            handler._send_json(502, public_rejection_payload(
                rejected, exc.code, diagnostics.get("provider_error_code"), diagnostics.get("provider_error_type"),
            ))
    except Exception as exc:
        print(json.dumps({"event": "responses_stream_unknown", "reservation": reservation,
                          "error_type": type(exc).__name__,
                          "reason_type": type(getattr(exc, "reason", None)).__name__,
                          "reason_errno": getattr(getattr(exc, "reason", None), "errno", None),
                          **safe_diagnostics(diagnostics, "transport_error")}), flush=True)
        try:
            record_result(proxy.ledger, reservation, "UNKNOWN", diagnostics.get("http_status"), _metadata(diagnostics))
        except Exception:
            pass
        if not started:
            handler._send_json(502, b'{"error":"upstream_result_unknown"}')
