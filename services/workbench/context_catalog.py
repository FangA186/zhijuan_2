"""Bounded, trusted catalog options for natural-language workbench planning."""
from __future__ import annotations

import json
import re
from pathlib import Path

from services.curriculum import curriculum_service
from services.regions import list_regions

_ROOT = Path(__file__).resolve().parents[2]
_GRADE = re.compile(r"(?:[一二三四五六七八九十]{1,2}年级|初[一二三四]|高[一二三])")
_EDITION = re.compile(r"人教版|外研版|北师大版|苏教版|统编版|译林版")


def _grade_alias(value):
    return {"初一": "七年级", "初二": "八年级", "初三": "九年级"}.get(value, value)


def _vocab_pages(repo, material_id):
    record = repo.get_material_vocab(material_id) or {}
    return [{key: page[key] for key in ("filename", "page_num", "order") if key in page}
        for page in record.get("images", [])[:15] if isinstance(page, dict)]


def _chapters(repo, material_id):
    tree = repo.get_chapter_tree(material_id) or []
    rows = []

    def visit(nodes):
        for node in nodes:
            if not isinstance(node, dict) or len(rows) >= 160: continue
            title = node.get("title") or node.get("name")
            if isinstance(title, str) and title.strip():
                rows.append({"id": str(node.get("id", ""))[:128], "title": title[:160],
                    "order": node.get("order") if isinstance(node.get("order"), int) else None})
            visit(node.get("children") or [])
    visit(tree)
    return rows


def curriculum_options(teacher_text, workflow, spec):
    repo = curriculum_service.repo
    draft = workflow.get("draft") or {}
    stage_text = next((word for word in ("小学", "初中", "高中") if word in teacher_text), None)
    stage_text = stage_text or {"primary": "小学", "junior": "初中", "senior": "高中"}.get((draft or spec).get("stage"))
    grade = _GRADE.search(teacher_text)
    grade_label = _grade_alias(grade.group(0)) if grade else draft.get("grade_label")
    subject = (spec or {}).get("subject_label") or draft.get("subject_label")
    if not subject:
        subject = "英语" if re.search(r"英语|english", teacher_text, re.I) else "语文" if "语文" in teacher_text else None
    edition = _EDITION.search(teacher_text)
    edition_label = edition.group(0) if edition else (draft.get("textbook") or "")
    volume = draft.get("module") or next((word for word in ("上册", "下册", "全一册") if word in teacher_text), None)
    selected_id = draft.get("material_id")
    records = {item.id: item for item in repo.get_all_materials() if item.is_visible}
    for material_id in list(repo._vocab_by_material_id):
        item = repo.get_material_by_id(material_id)
        if item and item.is_visible: records[material_id] = item
    matches = []
    for item in records.values():
        selected = item.id == selected_id
        if not selected:
            if stage_text and not item.stage_name.startswith(stage_text): continue
            if grade_label and grade_label not in {item.grade_name, item.term_name} and grade_label not in item.title: continue
            if subject and subject not in {item.subject_name, item.subject_id}: continue
            if edition_label and edition_label not in {item.edition_name, item.title} and edition_label not in item.title: continue
            if volume and volume not in {item.term_name, item.grade_name} and volume not in item.title: continue
        vocab = _vocab_pages(repo, item.id) if subject in {"英语", "English"} else []
        if subject in {"英语", "English"} and not vocab: continue
        matches.append({"material_id": item.id, "title": item.title, "stage": item.stage_name,
            "grade": item.grade_name, "subject": item.subject_name, "edition": item.edition_name,
            "volume": item.term_name or (item.grade_name if grade_label and item.grade_name != grade_label else ""),
            "has_vocab": bool(vocab), "vocab_pages": vocab})
    selected = next((item for item in matches if item["material_id"] == selected_id), None)
    if selected: selected["chapters"] = _chapters(repo, selected_id)
    return matches[:20]


def region_options(teacher_text):
    catalog = list_regions()
    normalize = lambda value: re.sub(r"(?:壮族|回族|维吾尔)?自治区|特别行政区|[省市]$", "", value)
    province_matches = [p for p in catalog["provinces"]
        if p["name"] in teacher_text or normalize(p["name"]) in teacher_text]
    provinces = province_matches or catalog["provinces"]
    cities = []
    for province in provinces:
        for city in province["cities"]:
            city_name = normalize(city["name"])
            has_city_mention = any(normalize(option["name"]) in teacher_text for option in province["cities"])
            if province_matches and (city["name"] in teacher_text or city_name in teacher_text
                    or not has_city_mention):
                cities.append({"province_code": province["code"], "city_code": city["code"],
                    "province": province["name"], "city": city["name"]})
    return {"data_version": catalog["data_version"],
        "provinces": [{"code": p["code"], "name": p["name"]} for p in provinces[:40]],
        "cities": cities[:40]}


def trusted_command_context(teacher_text, workflow, spec):
    schema = json.loads((_ROOT / "contracts/exam-spec.schema.json").read_text(encoding="utf-8"))
    return {"exam_spec_contract": schema, "curriculum_options": curriculum_options(teacher_text, workflow, spec),
        "english_config_contract": {"vocab_level": "string", "focus_words": "string[]",
            "passage_themes": "string[]", "theme_prompt": "string",
            "active_vocab_images": "only filenames from chosen material vocab_pages", "is_vocab_customized": True},
        "region_options": region_options(teacher_text),
        "selection_rule": "只从给出的公开目录候选中选择material_id和地区代码；没有唯一匹配时先询问，不编造ID。"
        "；英语候选仅列出具有已登记词表图片的教材及文件名，词汇约束由服务端OCR重建。"}
