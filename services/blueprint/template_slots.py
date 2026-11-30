"""Expand a confirmed template's safe structure into immutable generation units."""
import re

from .rules import resolve_answer_space_lines, resolve_cognitive_target
from .topic_scope import choose_topic, scoped_section_topics
from services.exam.english_constraints import english_slot_instruction, english_topic_choices, is_english


def _is_chinese(spec):
    return "语文" in spec.get("subject_label", "") or spec.get("subject_code", "").lower() in {"chinese", "zh"}


def _topic_choices(spec, section, kind=None):
    if is_english(spec):
        return english_topic_choices(spec, section)
    chinese = _is_chinese(spec)
    topics = scoped_section_topics(section, spec["taught_scope"], allow_empty=chinese)
    writing_section = kind is None and section["question_type"] == "essay"
    if chinese and (kind == "essay" or writing_section or (kind is None and re.search(r"作文|写作", section["title"]))):
        config = spec.get("chinese_config", {})
        return ["教师作文要求"] if (config.get("writing_prompt") or "").strip() else ["按年级和参考卷题型设计作文"]
    if topics or not chinese:
        return topics
    config = spec.get("chinese_config", {})
    if re.search(r"古诗|诗词|文言|默写", section["title"]):
        return [f"古诗文篇目：{work}" for work in config.get("poetry_list", [])] or ["所选年级与教材适用的古诗文"]
    return ["现代文原创阅读"]


def _binding(spec, section, kind=None):
    if not _is_chinese(spec):
        return None
    config = spec.get("chinese_config", {})
    if kind == "essay":
        if not config.get("writing_prompt", "").strip():
            return None
        return {"kind": "essay", "writing_prompt": config.get("writing_prompt", ""),
                "theme_prompt": config.get("theme_prompt", "")}
    if re.search(r"古诗|诗词|文言|默写", section["title"]) and config.get("poetry_list"):
        return {"kind": "poetry", "allowed_works": list(config.get("poetry_list", []))}
    writing_section = kind is None and section["question_type"] == "essay"
    if kind == "essay" or writing_section or (kind is None and re.search(r"作文|写作", section["title"])):
        if config.get("writing_prompt", "").strip():
            return {"kind": "essay", "writing_prompt": config["writing_prompt"],
                    "theme_prompt": config.get("theme_prompt", "")}
    return None


def _slot_constraints(spec):
    if is_english(spec):
        return [english_slot_instruction(spec)]
    if _is_chinese(spec):
        config = spec.get("chinese_config") or {}
        return ["按所选年级、教材和已确认参考卷题型出题；古诗文引用真实原文，不得仿写，适用篇目需教师复核。",
                *([f"阅读主题：{config['theme_prompt']}"] if config.get("theme_prompt") else [])]
    return []


def build_template_slots(spec, structure):
    configured = {section["id"]: section for section in spec["sections"]}
    if set(configured) != {section["section_id"] for section in structure["sections"]}:
        raise ValueError("出卷规格大题与已确认模板不一致，请重新确认结构")
    slots, topic_counts, chapter_counts = [], {}, {}
    global_order = 1
    for template_section in structure["sections"]:
        section = configured[template_section["section_id"]]
        section = {**section, "title": section.get("title") or template_section["title"]}
        if section["question_type"] != template_section["question_type"] or section["count"] != template_section["count"]:
            raise ValueError(f"大题 {section['id']} 的题型或题数与确认模板不一致")
        scores = template_section["item_scores_x100"] or []
        if not scores:
            scores = [item["score_x100"] for item in template_section["slots"]]
        if not scores and is_group:
            scores = [item["score_x100"] for group in template_section["material_groups"] for item in group["slots"]]
        if not scores:
            total = template_section["total_score_x100"]
            if section["count"] != 1:
                raise ValueError(f"大题 {section['id']} 的逐题分值待核对")
            scores = [total]
        if len(scores) != section["count"] or sum(scores) != template_section["total_score_x100"]:
            raise ValueError(f"大题 {section['id']} 的小题分值与确认模板不一致")
        declared_scores = section.get("item_scores_x100")
        if declared_scores is not None and declared_scores != scores:
            raise ValueError(f"大题 {section['id']} 的教师修正分值与模板确认记录不一致")
        if section.get("total_score_x100", sum(scores)) != sum(scores):
            raise ValueError(f"大题 {section['id']} 总分与模板不一致")
        section_choices = _topic_choices(spec, section, section["question_type"])
        if not section_choices:
            raise ValueError(f"大题 {section['id']} 尚无可用考点或语文约束")

        groups = template_section["material_groups"]
        template_slots = template_section["slots"]
        if not template_slots and groups:
            template_slots = [dict(item, material_group_id=group["material_group_id"])
                              for group in groups for item in group["slots"]]
        item_defs = template_slots or [
            {"template_slot_id": f"{template_section['section_id']}:q{i}", "order": i,
             "kind": section["question_type"], "score_x100": score}
            for i, score in enumerate(scores, 1)]
        if len(item_defs) != section["count"] or [item["score_x100"] for item in item_defs] != scores:
            raise ValueError(f"大题 {section['id']} 的题型/分值组不能与模板结构对应")

        def leaf(item, index, group_id=None, paper_order=None):
            kind = item["kind"]
            choices = _topic_choices(spec, section, kind)
            if not choices:
                raise ValueError(f"题槽 {item['template_slot_id']} 尚无可用考点或语文约束")
            topic = choose_topic(choices, topic_counts, chapter_counts)
            return {"template_slot_id": item["template_slot_id"],
                    **({"native_content_requirements": item["native_content_requirements"]} if "native_content_requirements" in item else {}),
                    "order": paper_order if paper_order is not None else global_order + index - 1,
                    "kind": kind, "source_kind": item.get("source_kind", kind),
                    "score_x100": item["score_x100"], "target_topic": topic,
                    "knowledge_ids": [topic], "cognitive_target": resolve_cognitive_target(kind, index - 1, len(item_defs),
                        spec.get('subject_label') or spec.get('subject_code', '')),
                    "estimated_difficulty": "medium",
                    "answer_space_lines": item.get("answer_space_lines", resolve_answer_space_lines(kind)),
                    **({"material_group_id": group_id} if group_id else {}),
                    "constraints": ([f"保留原参考题型语义：{item.get('source_kind')}，生成类型映射为{kind}。"]
                        if item.get("source_kind") and item.get("source_kind") != kind else []),
                    "chinese_binding": _binding(spec, section, kind)}

        groups_by_id = {group["material_group_id"]: group for group in groups}
        if len(groups_by_id) != len(groups):
            raise ValueError(f"大题 {section['id']} 的材料组ID重复")
        assigned_groups = {item.get("material_group_id") for item in item_defs if item.get("material_group_id")}
        if assigned_groups != set(groups_by_id):
            raise ValueError(f"大题 {section['id']} 的材料组与题槽关联不一致")
        index = 0
        while index < len(item_defs):
            item = item_defs[index]
            group_id = item.get("material_group_id")
            paper_order = global_order
            if group_id:
                end = index + 1
                while end < len(item_defs) and item_defs[end].get("material_group_id") == group_id:
                    end += 1
                run = item_defs[index:end]
                group = groups_by_id[group_id]
                children = [leaf(child, child_index, group_id, paper_order + child_index - 1)
                            for child_index, child in enumerate(run, 1)]
                expected = group["slots"]
                if [(x["template_slot_id"], x["kind"], x["score_x100"]) for x in run] != [
                        (x["template_slot_id"], x["kind"], x["score_x100"]) for x in expected]:
                    raise ValueError(f"大题 {section['id']} 的材料组与题槽类型、分值或顺序不一致")
                slots.append({"slot_id": f"slot_{len(slots) + 1:03d}", "order": paper_order,
                    "section_id": template_section["section_id"], "section_title": template_section["title"],
                    "section_order": template_section["order"], "kind": "material_group",
                    "score_x100": sum(child["score_x100"] for child in children),
                    "target_topic": "、".join(section_choices), "knowledge_ids": list(section_choices),
                    "cognitive_target": "共享材料综合理解", "estimated_difficulty": "medium",
                    "answer_space_lines": group.get("answer_space_lines", max(child["answer_space_lines"] for child in children)),
                    "template_slot_id": group_id, "material_group_id": group_id,
                    "child_slots": children, "constraints": _slot_constraints(spec),
                    **({"native_content_requirements": group["native_content_requirements"]} if "native_content_requirements" in group else {}),
                    "chinese_binding": _binding(spec, section, "material_group")})
                index = end
            else:
                child = leaf(item, index + 1, paper_order=paper_order)
                child.update(slot_id=f"slot_{len(slots) + 1:03d}", section_id=template_section["section_id"],
                             section_title=template_section["title"], section_order=template_section["order"],
                             constraints=[*_slot_constraints(spec), *child.get("constraints", [])])
                slots.append(child)
                index += 1
            global_order += len(children) if group_id else 1
        if sum(slot["score_x100"] for slot in slots if slot["section_id"] == section["id"]) != sum(scores):
            raise ValueError(f"大题 {section['id']} 的总分与确认模板不一致")
    return slots
