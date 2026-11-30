"""Conservative region classification and slot-binding completion for reference layouts.

Pure classifier over an extracted layout snapshot.  Every question binding requires exact
source-text evidence: a shipped binding suggestion, a printed number label that maps to
exactly one structure question outside the pre-section preamble, or a sub-question mark
inside its composite parent's zone.  Anything unprovable stays unresolved or unknown and
is reported; nothing is guessed and no check is loosened to raise coverage.
"""
from __future__ import annotations

import re
from collections import Counter

from .region_binding import (adopt_suggestions, derive_material_groups, is_sub_label,
                             label_digits, main_label_candidates, material_region_elements,
                             slot_question_map, structure_index, structure_label_maps)
from .region_geometry import (element_crop, is_ocr_element, normalized_bbox, normalize_text,
                              page_furniture, page_reading_order, sub_label_digits)

_SUB_FIELD = re.compile(r"^[（(]\d{1,2}[）)]$")


def _fixed_handwriting(element):
    value = element.get("handwriting_status")
    return value if value in {"print", "printed", "not_applicable"} else "not_applicable"


def _reading_sequence(pages):
    sequence, by_ref = [], {}
    for page in pages:
        width = (page.get("page_size_pt") or {}).get("width") or 0
        for element in page_reading_order(page.get("elements") or [], width):
            sequence.append((page, element))
            if element.get("question_ref"): by_ref.setdefault(element["question_ref"], element)
    return sequence, by_ref


def _bind_main_candidates(candidates, anchors, bound_slots, question_slot, unresolved_slots, unresolved_elements, unknown_ids):
    for (digits, question_id), group in sorted(candidates.items()):
        slot_id = question_slot.get(question_id)
        if len(group) > 1:
            for element in group:
                unknown_ids.add(element["id"])
                unresolved_elements.append({"element_id": element["id"], "page": None, "reason": "duplicate_label",
                    "text": (element.get("text") or "")[:40], "detail": f"题号 {digits} 出现 {len(group)} 处，禁止双绑，全部保持待确认"})
            if slot_id and slot_id not in bound_slots:
                unresolved_slots.append({"template_slot_id": slot_id, "structure_question_id": question_id,
                    "reason": "duplicate_label", "detail": f"印刷题号 {digits} 对应多个同号区域，证据不足"})
            continue
        element = group[0]
        if element["id"] in anchors: continue
        existing = bound_slots.get(slot_id) if slot_id else None
        ref = element.get("question_ref") or element["id"]
        if existing and existing["question_ref"] != ref:
            unknown_ids.add(element["id"])
            unresolved_elements.append({"element_id": element["id"], "page": None, "reason": "duplicate_label",
                "text": (element.get("text") or "")[:40], "detail": f"题号 {digits} 与已绑定区域冲突，保持待确认"})
            continue
        anchors[element["id"]] = {"ref": ref, "slot_id": slot_id, "question_id": question_id}
        if slot_id and not existing:
            bound_slots[slot_id] = {"question_ref": ref, "structure_question_id": question_id,
                "template_slot_id": slot_id, "evidence": f"printed_label:{digits}"}


def _bind_sub_slots(sequence, slot_questions, bound_slots, anchors, furniture, parents,
                    unresolved_slots, unresolved_elements, unknown_ids):
    """Bind (N) sub slots inside their composite parent's zone: after the parent anchor,
    before the next anchor; multiple or zero marks stay unresolved."""
    anchor_indices = sorted(index for index, (_, element) in enumerate(sequence) if element.get("id") in anchors)
    parent_anchor = {}
    for index, (_, element) in enumerate(sequence):
        entry = anchors.get(element.get("id"))
        if entry: parent_anchor.setdefault(entry["question_id"], index)
    handled = set(row["template_slot_id"] for row in unresolved_slots) | set(bound_slots)
    for slot_id, (question, _) in slot_questions.items():
        if slot_id in handled: continue
        label = str(question.get("number_label") or "")
        if not is_sub_label(label):
            unresolved_slots.append({"template_slot_id": slot_id, "structure_question_id": question.get("id"),
                "reason": "label_not_found", "detail": f"未找到题号 {label} 的唯一印刷区域（可能缺失、重复或被前言区吸收）"})
            continue
        digits = _SUB_FIELD.fullmatch(label).group(0).strip('（）()')
        parent_id = (parents.get(question.get("id")) or {}).get("id")
        start = parent_anchor.get(parent_id)
        if start is None:
            unresolved_slots.append({"template_slot_id": slot_id, "structure_question_id": question.get("id"),
                "reason": "parent_anchor_missing", "detail": f"父题 {parent_id} 的题号行未确认，子题 {label} 无法定位"})
            continue
        later = [index for index in anchor_indices if index > start]
        zone_start, zone_end = start + 1, (later[0] if later else len(sequence))
        found = [element for index, (_, element) in enumerate(sequence) if zone_start <= index < zone_end
                 and not furniture.get(element.get("id")) and sub_label_digits(element) == digits]
        if len(found) == 1:
            element = found[0]
            ref = element.get("question_ref") or element["id"]
            anchors[element["id"]] = {"ref": ref, "slot_id": slot_id, "question_id": question.get("id")}
            bound_slots[slot_id] = {"question_ref": ref, "structure_question_id": question.get("id"),
                "template_slot_id": slot_id, "evidence": f"sub_label_in_parent_zone:{parent_id}"}
            continue
        for element in found:
            unknown_ids.add(element["id"])
            unresolved_elements.append({"element_id": element["id"], "page": None, "reason": "sub_label_ambiguous",
                "text": (element.get("text") or "")[:40],
                "detail": f"父题 {parent_id} 区域内出现多个 {label} 子题行，禁止猜测绑定"})
        unresolved_slots.append({"template_slot_id": slot_id, "structure_question_id": question.get("id"),
            "reason": "sub_label_ambiguous" if found else "sub_label_not_found",
            "detail": f"父题 {parent_id} 区域内{f'出现 {len(found)} 个' if found else '未找到'}子题标记 {label}"})


def _review_rows(sequence, anchors, furniture, heading_ids, heading_start, unknown_ids,
                 unresolved_elements, configurations):
    current_ref, section_intro = None, False
    for index, (page, element) in enumerate(sequence):
        element_id = element.get("id")
        entry = {"id": element_id, "bbox_normalized": normalized_bbox(element, element_crop(page)),
                 "handwriting_status": element.get("handwriting_status")}
        anchor, reason = anchors.get(element_id), furniture.get(element_id)
        if anchor:
            entry.update(role="question", question_ref=anchor["ref"]); current_ref, section_intro = anchor["ref"], False
        elif reason:
            entry.update(role="excluded", exclude_reason=reason)
        elif element_id in heading_ids:
            entry.update(role="fixed", reason="大题标题（印刷结构标记）", handwriting_status=_fixed_handwriting(element))
            current_ref, section_intro = None, True
        elif element_id in unknown_ids:
            entry.update(role="unknown")
        elif heading_start is not None and index < heading_start:
            entry.update(role="fixed", reason="考前说明/卷首信息（印刷固定内容）", handwriting_status=_fixed_handwriting(element))
        elif section_intro and current_ref is None:
            entry.update(role="fixed", reason="大题说明（节标题后的印刷说明）", handwriting_status=_fixed_handwriting(element))
        elif element.get("number_label_candidate"):
            entry.update(role="unknown"); unknown_ids.add(element_id)
            unresolved_elements.append({"element_id": element_id, "page": page.get("page"), "reason": "unmatched_label",
                "text": (element.get("text") or "")[:40],
                "detail": f"元素题号 {element.get('number_label_candidate')} 无结构对应且不属于任何已确认题区"})
        elif current_ref is None:
            entry.update(role="unknown"); unknown_ids.add(element_id)
            unresolved_elements.append({"element_id": element_id, "page": page.get("page"), "reason": "no_anchor_context",
                "text": (element.get("text") or "")[:40], "detail": "无法归属到任何已确认题区（位于首个题锚之前或独立成段）"})
        else:
            entry.update(role="question", question_ref=current_ref)
        configurations.setdefault(page.get("page"), []).append(entry)


def classify_regions(layout, binding_suggestions, structure, plan_slots):
    """Classify layout elements and complete slot bindings; see module docstring.

    Returns question_bindings, per-page element_configurations (apply_candidate_review
    rows), material-group proposals and explicit unresolved/unknown reports.
    """
    pages = layout.get("pages") if isinstance(layout, dict) else list(layout or [])
    unresolved_slots, unresolved_elements, unknown_ids = [], [], set()
    slot_questions = slot_question_map(structure, plan_slots, unresolved_slots)
    _, rows, parents = structure_index(structure)
    known_questions = {question.get("id") for _, question, _ in rows}
    question_slot = {question.get("id"): slot_id for slot_id, (question, _) in slot_questions.items()}
    main_labels, _ = structure_label_maps(rows)
    header_title = (structure.get("header") or {}).get("title")
    sequence, by_ref = _reading_sequence(pages)
    furniture = {element.get("id"): page_furniture(element, header_title) for _, element in sequence}
    titles = [normalize_text(section.get("title")) for section in structure.get("sections", []) if section.get("title")]
    headings = [(index, element.get("id")) for index, (_, element) in enumerate(sequence)
                if any(title and normalize_text(element.get("text")).startswith(title) for title in titles)]
    heading_start = min((index for index, _ in headings), default=None)
    heading_ids = {element_id for _, element_id in headings}
    anchors, bound_slots = {}, {}
    adopt_suggestions(binding_suggestions, by_ref, slot_questions, known_questions,
                      anchors, bound_slots, unresolved_slots)
    candidates = main_label_candidates(sequence, anchors, furniture, heading_start, main_labels,
                                       unresolved_elements, unknown_ids)
    _bind_main_candidates(candidates, anchors, bound_slots, question_slot,
                          unresolved_slots, unresolved_elements, unknown_ids)
    _bind_sub_slots(sequence, slot_questions, bound_slots, anchors, furniture, parents,
                    unresolved_slots, unresolved_elements, unknown_ids)
    configurations = {}
    _review_rows(sequence, anchors, furniture, heading_ids, heading_start, unknown_ids,
                 unresolved_elements, configurations)
    material_bindings, unresolved_groups = derive_material_groups(bound_slots, slot_questions, parents, rows)
    material_regions = material_region_elements(bound_slots, anchors, slot_questions, parents, rows)
    roles = Counter(entry["role"] for rows in configurations.values() for entry in rows)
    return {"question_bindings": sorted(bound_slots.values(), key=lambda row: row["template_slot_id"]),
        "element_configurations": [{"page": page, "elements": rows} for page, rows in sorted(configurations.items())],
        "material_group_bindings": material_bindings, "material_region_elements": material_regions,
        "unresolved_slots": sorted(unresolved_slots, key=lambda row: row["template_slot_id"]),
        "unresolved_elements": unresolved_elements, "unresolved_material_groups": unresolved_groups,
        "summary": {"pages": len(pages), "elements": len(sequence), "plan_leaf_slots": len(slot_questions),
            "bindings": len(bound_slots), "bindings_from_suggestions": sum(
                1 for row in bound_slots.values() if row["evidence"] == "binding_suggestions"),
            "unresolved_slots": len(unresolved_slots),
            "unresolved_slot_reasons": dict(Counter(row["reason"] for row in unresolved_slots)),
            "unresolved_elements": len(unresolved_elements), "unknown_elements": len(unknown_ids),
            "role_counts": dict(roles), "ocr_elements": sum(1 for _, element in sequence if is_ocr_element(element))}}
