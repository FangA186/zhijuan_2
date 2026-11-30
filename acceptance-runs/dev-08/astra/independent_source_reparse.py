"""Reparse two already retrieved public sources; retain no question/answer text."""
import hashlib
import json
from pathlib import Path
import sys
import urllib.request

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from services.template_search.records import _detect_source_region
from services.template_search.storage import validate_files
from services.template_search.structure import parse_structure

OUT = Path(__file__).resolve().parent / (sys.argv[1] if len(sys.argv) > 1 else "search3-source-reparse-astra-r2.json")
assert not OUT.exists()
api = "http://127.0.0.1:8018"
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
records = []
for template_id in ("db8e93e4-69ae-4223-8d59-dce2eba90129", "81193c08-004e-4474-80ef-e1db2725ee7e"):
    with opener.open(f"{api}/v1/exams/templates/{template_id}") as response:
        stored = json.load(response)
    ref = stored["file_refs"][0]
    with opener.open(api + ref["original_url"]) as response:
        data = response.read()
    parsed = parse_structure(validate_files([(ref["filename"], data)]))
    source, region_evidence = _detect_source_region(parsed["question_text"])
    sections = parsed["structure"]["sections"]
    records.append({"template_id": template_id, "bytes": len(data),
        "original_sha256": hashlib.sha256(data).hexdigest(), "source_region": source,
        "region_evidence": region_evidence, "complete": parsed["complete"],
        "section_headers": [section["title"] for section in sections],
        "section_count": len(sections), "review_codes": [item["code"] for item in parsed["review_items"]],
        "completeness_evidence": parsed["completeness_evidence"],
        "answer_heading_excluded_from_question_text": "答案解析部分" not in parsed["question_text"]})
checks = {"formal_language_expression_section_recognized": records[0]["section_count"] == 8 and any(
    "语言表达" in title for title in records[0]["section_headers"]),
    "answer_question_numbers_excluded": records[0]["completeness_evidence"]["question_coverage"][-1]["observed_question_numbers"] == [23],
    "answer_only_source_has_no_sections": records[1]["section_count"] == 0 and not records[1]["complete"],
    "unknown_source_region_not_fabricated": all(record["source_region"] is None for record in records),
    "missing_scores_still_reported": "SECTION_SCORES_UNKNOWN" in records[0]["review_codes"]}
files = ("services/exam/template_parser.py", "services/template_search/structure.py")
report = {"executor": "GPT-6-Astra", "status": "PASS" if all(checks.values()) else "FAIL",
    "model_calls": 0, "api_methods": ["GET"], "persisted_source_text_or_answer_text": False,
    "mutated_original_records_or_current_selection": False, "checks": checks, "records": records,
    "limitation": "This is a new parser run over the existing trusted original bytes; historical stored template snapshots were not rewritten, and neither document is promoted to a search candidate.",
    "source_files": {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in files}}
OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
print(json.dumps({"status": report["status"], "checks": checks}, ensure_ascii=False))
