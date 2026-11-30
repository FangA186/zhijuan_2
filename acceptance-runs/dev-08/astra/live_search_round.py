"""One explicit regional-search request through API/outbox/worker/Hermes."""
import json
from datetime import datetime, timezone
from pathlib import Path
import sys
import urllib.error
import urllib.request

OUT = Path(__file__).resolve().parent
API = "http://127.0.0.1:8018/v1/exams"
KEY = "astra-live-search-20261001-01"
REQUEST = {"curriculum": {"textbook_id": "5f325e4e-50ac-4bf0-948d-00e1adf9b69d",
            "subject": "语文", "grade": "高一", "volume": "必修 上册"},
           "target_region": {"province_code": "310000", "city_code": "310100",
                             "data_version": "cn-mainland-2023-06-30-v1"},
           "purpose": "review",
           "prompt": "查找上海市高一语文统编版必修上册的期中、期末或复习试卷。优先完整PDF或可直接读取的完整卷面附件，需要能看清全部题目和分值。不要仅目录、摘要、付费预览；不要把参考答案交给命题Agent。来源网站不限。"}


def call(method, path, body=None, key=None):
    headers = {"Content-Type": "application/json"}
    if key:
        headers["Idempotency-Key"] = key
    request = urllib.request.Request(API + path,
        data=json.dumps(body, ensure_ascii=False).encode() if body is not None else None,
        method=method, headers=headers)
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(request, timeout=30) as response:
            return response.status, json.load(response)
    except urllib.error.HTTPError as exc:
        data = exc.read()
        try:
            value = json.loads(data)
        except json.JSONDecodeError:
            value = {"detail": "NON_JSON_HTTP_ERROR", "response_bytes": len(data),
                     "content_type": exc.headers.get("Content-Type")}
        return exc.code, value


mode = sys.argv[1] if len(sys.argv) > 1 else "get"
if mode == "start":
    status, result = call("POST", "/template-search/jobs", REQUEST, KEY)
    record = {"executor": "GPT-6-Astra", "requested_at": datetime.now(timezone.utc).isoformat(),
              "http_status": status, "idempotency_key": KEY, "request": REQUEST, "response": result}
    (OUT / "live-search-01-start.json").write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"http_status": status, "job_id": result.get("job_id"), "status": result.get("status"),
                      "progress": result.get("progress"), "error": result.get("detail")}, ensure_ascii=False))
elif mode in {"get", "replay", "conflict"}:
    started = json.loads((OUT / "live-search-01-start.json").read_text())
    job_id = started["response"]["job_id"]
    if mode == "get":
        status, result = call("GET", f"/template-search/jobs/{job_id}")
    else:
        body = dict(REQUEST)
        if mode == "conflict":
            body["prompt"] += " 仅用于确认同一幂等键的条件冲突。"
        status, result = call("POST", "/template-search/jobs", body, KEY)
    stamp = datetime.now(timezone.utc).strftime("%H%M%S")
    record = {"executor": "GPT-6-Astra", "observed_at": datetime.now(timezone.utc).isoformat(),
              "mode": mode, "http_status": status, "response": result}
    (OUT / f"live-search-01-{mode}-{stamp}.json").write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"http_status": status, "job_id": result.get("job_id"), "status": result.get("status"),
                      "progress": result.get("progress"), "error": result.get("detail", result.get("error")),
                      "tool_calls": [{"kind": item["kind"], "status": item["status"],
                                      "provider_request_id": item.get("provider_request_id"),
                                      "usage": item.get("usage", {})}
                                     for item in result.get("tool_calls", [])],
                      "activity_count": len(result.get("activity", []))}, ensure_ascii=False))
else:
    raise SystemExit("Expected start, get, replay or conflict")
