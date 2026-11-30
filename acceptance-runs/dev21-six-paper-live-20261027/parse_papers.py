"""六份样本试卷：上传 -> 结构解析 -> 记录结构/失败码（不触发生成）。

只读用途：除上传与解析（一次模型调用/份）外不产生副作用；每份独立会话，结果落盘 JSON。
用法：`.venv/bin/python acceptance-runs/dev21-six-paper-live-20261027/parse_papers.py [序号...]`
"""
import base64
import hashlib
import json
import os
import sys
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[2]
PAPERS = sorted((ROOT / "shijuan").glob("*"))
OUT = Path(__file__).resolve().parent / "parse-results.json"
CLIENT = httpx.Client(base_url="http://127.0.0.1:8000", timeout=120, trust_env=False)
TEXT = "请按参考卷保持原版式，先提取结构。本次只生成学生卷。"


def latest_snapshot(session_id):
    return CLIENT.get(f"/v1/workbench/sessions/{session_id}").json()


def summarize(snapshot):
    structure = snapshot.get("structure") or {}
    guidance = snapshot.get("guidance") or {}
    sections = structure.get("sections") or []
    kinds = [q.get("kind") for s in sections for q in (s.get("questions") or []) if q.get("kind")]
    children = [c.get("kind") for s in sections for q in (s.get("questions") or [])
                for c in (q.get("children") or []) if c.get("kind")]
    task = snapshot.get("task") or {}
    return {
        "status": task.get("status"),
        "stage": task.get("stage"),
        "error": task.get("error"),
        "guidance_stage": guidance.get("stage"),
        "missing_fields": guidance.get("missing_fields"),
        "source_completeness": guidance.get("source_completeness"),
        "template_summary": guidance.get("template_summary"),
        "structure_version": structure.get("version"),
        "section_count": len(sections),
        "top_level_questions": len(kinds),
        "child_questions": len(children),
        "question_kinds": sorted(set(kinds) | set(children)),
        "files": [{"name": f.get("name"), "media_type": f.get("media_type"),
                   "purpose": f.get("source_purpose")} for f in snapshot.get("files") or []],
    }


def parse(index, path):
    data = path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()[:12]
    key = f"dev21-live-{digest}-a{os.getenv('DEV21_ATTEMPT', '1')}"
    created = CLIENT.post("/v1/workbench/sessions", headers={"Idempotency-Key": key}).json()
    session_id, version = created["session_id"], created["version"]
    response = CLIENT.post(
        f"/v1/workbench/sessions/{session_id}/uploads",
        headers={"Idempotency-Key": key + "-upload"},
        json={"target_version": version,
              "files": [{"filename": path.name, "content_base64": base64.b64encode(data).decode()}],
              "structure_upload_indexes": [0], "text": TEXT})
    record = {"index": index, "name": path.name, "attempt": int(os.getenv('DEV21_ATTEMPT', '1')),
              "bytes": len(data), "sha256_12": digest,
              "session_id": session_id, "upload_status": response.status_code,
              "upload_detail": None if response.is_success else response.json().get("detail")}
    if not response.is_success:
        record["result"] = "REJECTED_AT_UPLOAD"
        return record
    deadline = time.time() + 900
    while time.time() < deadline:
        snapshot = latest_snapshot(session_id)
        task = snapshot.get("task") or {}
        if task.get("status") in {"COMPLETED", "FAILED", "CANCELLED"}:
            break
        time.sleep(5)
    record.update(summarize(snapshot))
    record["result"] = "PARSED" if record["status"] == "COMPLETED" else "FAILED"
    return record


def main():
    chosen = [int(value) for value in sys.argv[1:]]
    existing = json.loads(OUT.read_text()) if OUT.exists() else []
    by_name = {row["name"]: row for row in existing}
    for index, path in enumerate(PAPERS):
        if chosen and index not in chosen:
            continue
        if path.name in by_name and by_name[path.name].get("result") == "PARSED":
            print(f"skip {index} {path.name}", flush=True)
            continue
        record = parse(index, path)
        by_name[path.name] = record
        OUT.write_text(json.dumps(list(by_name.values()), ensure_ascii=False, indent=2))
        print(f"{index} {path.name} -> {record['result']} {record.get('status')} "
              f"sections={record.get('section_count')} q={record.get('top_level_questions')}+"
              f"{record.get('child_questions')} err={str(record.get('error'))[:120]}", flush=True)


if __name__ == "__main__":
    main()
