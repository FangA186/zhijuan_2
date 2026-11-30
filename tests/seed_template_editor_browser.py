"""Seed one explicitly synthetic editor fixture in the dedicated acceptance DB."""
import io
import json
import os
from uuid import uuid4

import psycopg
from PIL import Image, ImageDraw
from psycopg.conninfo import conninfo_to_dict, make_conninfo

from services.template_search.storage import TemplateFileStore

TARGET_DB = "zhijuan_dev08_acceptance_20260930"


def _png(label, color):
    image = Image.new("RGB", (900, 1200), color)
    ImageDraw.Draw(image).text((70, 70), label, fill="black")
    output = io.BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()


def _block(block_id, text, source_id, asset_id, page, *, kind="text", rows=None, media=None):
    return {"id": block_id, "type": kind, "origin": "source", "text": text,
        "rows": rows, "asset_id": media, "source_ids": [source_id],
        "source_anchor": {"asset_id": asset_id, "page": page,
            "paragraph_id": source_id, "bbox": None}}


def seed():
    dsn = os.environ.get("DATABASE_URL", "")
    cfg = conninfo_to_dict(dsn)
    if cfg.get("dbname") != TARGET_DB:
        raise RuntimeError("DATABASE_URL must target the dedicated acceptance database")
    root = os.environ.get("ZHIJUAN_TEMPLATE_STORE_DIR", "")
    if not root:
        raise RuntimeError("Set ZHIJUAN_TEMPLATE_STORE_DIR to the API's configured store root")
    template_id, revision = str(uuid4()), str(uuid4())
    store = TemplateFileStore(root)
    originals, assets = [], []
    for page, color in ((1, "#f4efe4"), (2, "#eaf1f7")):
        original = {**store.save(template_id, f"synthetic-page-{page}.png", _png(f"SYNTHETIC PAGE {page}", color)), "role": "original"}
        preview = {**store.save(template_id, f"synthetic-preview-{page}.png", _png(f"PAGE {page} PREVIEW", color)),
            "role": "page_preview", "source_asset_id": original["asset_id"]}
        originals.append(original)
        assets.extend((original, preview))
    embedded = {**store.save(template_id, "synthetic-embedded.png", _png("SYNTHETIC FIGURE", "#ffffdd")),
        "role": "embedded_image", "source_asset_id": originals[0]["asset_id"]}
    assets.append(embedded)
    a1, a2 = originals[0]["asset_id"], originals[1]["asset_id"]
    preview1, preview2 = assets[1]["asset_id"], assets[3]["asset_id"]
    source_text = {
        "s1": (a1, 1, "第一部分：综合练习"), "s2": (a1, 1, "月份|产量\n一月|12\n二月|18"),
        "s3": (a1, 1, "x^2 + 1"), "s4": (a1, 1, "示意图"),
        "s5": (a2, 2, "请根据表格与公式回答问题。"), "s6": (a2, 2, "答案：20"),
        "s7": (a2, 2, "教师待核对的附注。"), "s8": (a2, 2, "A. 20"),
        "s9": (a1, 1, "合成视觉内容待教师核对。")}
    segments = []
    for sid, (asset, page, text) in source_text.items():
        is_image = sid in {"s4", "s9"}
        segments.append({"source_id": sid, "asset_id": asset, "page": page,
            "paragraph_id": sid, "bbox": None, "kind": "image" if is_image else "text",
            "asset_ref": embedded["asset_id"] if is_image else None, "text": text,
            **({"visual_fallback": True, "needs_review": True} if sid == "s9" else {})})
    q1a = {"id": "q1a", "number_label": "1", "kind": "solution", "score_x100": 100,
        "blocks": [_block("b-math", "x^2 + 1", "s3", a1, 1, kind="math")],
        "material_ids": ["mat1"], "children": [], "options": []}
    q1b = {"id": "q1b", "number_label": "2", "kind": "short_answer", "score_x100": 100,
        "blocks": [_block("b-q1b", source_text["s5"][2], "s5", a2, 2)],
        "material_ids": ["mat1"], "children": [], "options": []}
    group = {"id": "q1", "number_label": "1-2", "kind": "material_group", "score_x100": 200,
        "blocks": [], "material_ids": ["mat1"], "children": [q1a, q1b], "options": []}
    q2 = {"id": "q2", "number_label": "3", "kind": "short_answer", "score_x100": 100,
        "blocks": [_block("b-image", None, "s4", a1, 1, kind="image", media=embedded["asset_id"])],
        "material_ids": [], "children": [], "options": []}
    q3 = {"id": "q3", "number_label": "4", "kind": "single_choice", "score_x100": 100,
        "blocks": [], "material_ids": [], "children": [], "options": [{"id": "q3a", "label": "A",
            "blocks": [_block("b-option", source_text["s8"][2], "s8", a2, 2)]}]}
    document = {"schema_version": 2, "template_id": template_id, "source_kind": "upload",
        "document": {"id": "synthetic-doc", "title": "【合成测试】结构编辑器示例试卷",
            "duration_minutes": 45, "total_score_x100": 400, "blocks": [
                _block("b-intro", source_text["s1"][2], "s1", a1, 1)], "source_ids": []},
        "sections": [
            {"id": "sec1", "title": "一、【合成测试】综合题", "score_x100": 300, "blocks": [],
             "materials": [{"id": "mat1", "blocks": [_block("b-table", None, "s2", a1, 1,
                 kind="table", rows=[["月份", "产量"], ["一月", "12"], ["二月", "18"]])]}],
             "questions": [group, q2]},
            {"id": "sec2", "title": "二、【合成测试】选择题", "score_x100": 100,
             "blocks": [], "materials": [], "questions": [q3]}],
        "assets": [{"id": item["asset_id"], "filename": item["filename"],
            "media_type": item["media_type"], "role": item["role"]} for item in assets],
        "unresolved": [{"id": "issue-s7", "kind": "unclassified_source", "node_id": None,
            "field": None, "reason": "合成测试：请将附注分类或排除。", "source_ids": ["s7"]},
            {"id": "issue-s9", "kind": "unclassified_source", "node_id": None,
             "field": None, "reason": "合成测试：整页视觉内容待核对。", "source_ids": ["s9"]}],
        "source_handling": [{"source_id": sid, "disposition": disposition,
            "teacher_acknowledged": False, "node_id": node_id, "reason": None}
            for sid, disposition, node_id in [("s1", "document", None), ("s2", "document", "mat1"),
                ("s3", "document", "q1a"), ("s4", "document", "q2"), ("s5", "document", "q1b"),
                ("s6", "answer", "q1a"), ("s7", "unclassified", None), ("s8", "document", "q3a"),
                ("s9", "unclassified", None)]]}
    answer = {"answers": [{"question_id": "q1a", "source_ids": ["s6"], "blocks": [
        _block("b-answer", source_text["s6"][2], "s6", a2, 2)]}], "unclassified": [
            {"source_id": "s7", "text": source_text["s7"][2], "source_anchor": {
                "asset_id": a2, "page": 2, "paragraph_id": "s7", "bbox": None}},
            {"source_id": "s9", "text": "", "kind": "image", "asset_id": embedded["asset_id"],
                "source_anchor": {"asset_id": a1, "page": 1, "paragraph_id": "s9", "bbox": None}}]}
    snapshot = {"template_id": template_id, "template_version": 1, "structure_version": 1,
        "source_kind": "upload", "target_region": {"province_code": "310000", "city_code": "310100",
            "data_version": "synthetic-20261009"}, "source_region": None,
        "curriculum": {"subject": "数学", "grade": "七年级", "textbook_title": "合成测试教材"},
        "purpose": "合成编辑器交互测试", "file_refs": originals, "structure": {},
        "complete": False, "confirmation_id": None, "source_revision": revision}
    bundle = {"schema_version": 1, "assets": assets, "pages": [
        {"asset_id": a1, "page": 1, "preview_asset_id": preview1, "width": 900, "height": 1200,
         "source_ids": ["s1", "s2", "s3", "s4", "s9"]},
        {"asset_id": a2, "page": 2, "preview_asset_id": preview2, "width": 900, "height": 1200,
         "source_ids": ["s5", "s6", "s7", "s8"]}], "segments": segments,
        "errors": [], "complete": True, "manual_check_required": True}
    from services.template_documents.contracts import validate_document
    validate_document(document, template_id, {item["source_id"] for item in segments},
        {item["asset_id"] for item in assets})
    with psycopg.connect(make_conninfo(**cfg)) as conn, conn.transaction():
        if conn.execute("select current_database()").fetchone()[0] != TARGET_DB:
            raise RuntimeError("Connected to the wrong database")
        conn.execute("insert into exam_templates(template_id,current_version,source_kind) values (%s,1,'upload')", (template_id,))
        conn.execute("insert into exam_template_versions(template_id,template_version,structure_version,snapshot) values (%s,1,1,%s::jsonb)",
            (template_id, json.dumps(snapshot, ensure_ascii=False)))
        conn.execute("insert into exam_template_document_sources(template_id,source_revision,source_bundle) values (%s,%s,%s::jsonb)",
            (template_id, revision, json.dumps(bundle, ensure_ascii=False)))
        conn.execute("insert into exam_template_document_drafts(template_id,draft_version,document) values (%s,2,%s::jsonb)",
            (template_id, json.dumps(document, ensure_ascii=False)))
        conn.execute("insert into exam_template_private_answers(template_id,draft_version,answers) values (%s,2,%s::jsonb)",
            (template_id, json.dumps(answer, ensure_ascii=False)))
    return template_id


if __name__ == "__main__":
    print(seed())
