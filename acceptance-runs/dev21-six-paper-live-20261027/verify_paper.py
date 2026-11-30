"""Independent check of a generated student paper: pages, flags, forbidden phrases.

Usage: `.venv/bin/python acceptance-runs/dev21-six-paper-live-20261027/verify_paper.py <session_id>`
Reads the latest READY student files, extracts PDF text with pypdf, and reports whether
any authoring/answer meta-text is visible. Writes verify-paper.json next to this file.
"""
import io
import json
import sys
from pathlib import Path

import httpx
from pypdf import PdfReader

HERE = Path(__file__).resolve().parent
CLIENT = httpx.Client(base_url="http://127.0.0.1:8000", timeout=120, trust_env=False)
FORBIDDEN = ("命题者提示", "命题人提示", "以下为命题者", "以下材料为命题者",
             "参考答案", "评分标准", "【解析】", "【答案】")


def main():
    session_id = sys.argv[1]
    snapshot = CLIENT.get(f"/v1/workbench/sessions/{session_id}").json()
    files = [item for item in snapshot.get("files") or []
             if item.get("kind") == "generated" and item.get("status") == "READY"
             and item.get("audience") == "student"]
    pdf = next((item for item in reversed(files) if item.get("name", "").endswith(".pdf")), None)
    record = {"session_id": session_id, "workflow": (snapshot.get("workflow") or {}).get("stage"),
              "summary": (snapshot.get("workflow") or {}).get("summary"),
              "files": [{"name": item.get("name"), "layout_review_required": item.get("layout_review_required"),
                         "student_meta_text_leak": item.get("student_meta_text_leak")} for item in files]}
    docx = next((item for item in reversed(files) if item.get("name", "").endswith(".docx")), None)
    if not pdf:
        record["result"] = "NO_READY_STUDENT_FILE"
    else:
        data = CLIENT.get(pdf["download_url"]).content
        reader = PdfReader(io.BytesIO(data))
        text = "".join(page.extract_text() or "" for page in reader.pages)
        hits = [phrase for phrase in FORBIDDEN if phrase in text]
        record.update(pages=len(reader.pages), pdf_bytes=len(data), forbidden_hits=hits,
                      result="META_TEXT_FOUND" if hits else "CLEAN")
        if docx:
            import io as _io
            from docx import Document
            body = Document(_io.BytesIO(CLIENT.get(docx["download_url"]).content)).paragraphs
            texts = [p.text.strip() for p in body if p.text.strip()]
            record["body_paragraphs"] = len(texts)
            record["short_paragraphs"] = sum(1 for text in texts if len(text) < 15)
    (HERE / "verify-paper.json").write_text(json.dumps(record, ensure_ascii=False, indent=2))
    print(json.dumps(record, ensure_ascii=False))


if __name__ == "__main__":
    main()
