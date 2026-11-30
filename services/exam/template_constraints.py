"""Bind Chinese teacher choices and authoring slots to a frozen template."""
def validate_generation_slot(context, slot):
    expected_match = {**(context.get("template_policy", {}).get("curriculum_match") or {}),
                      "source_match": context.get("template_match", {})}
    if slot.get("template_curriculum_match") != expected_match:
        raise ValueError("题槽教材适用性快照与冻结蓝图不一致")
    section = next((item for item in context["structure"]["sections"]
                    if item["section_id"] == slot.get("section_id")), None)
    if not section or section["title"] != slot.get("section_title") or section["order"] != slot.get("section_order"):
        raise ValueError("命题题槽与冻结模板大题不一致")
    if slot["kind"] == "material_group":
        groups = section["material_groups"] or [{"material_group_id": f"{section['section_id']}:material",
                                                   "slots": section["slots"]}]
        group = next((item for item in groups if item["material_group_id"] == slot.get("material_group_id")), None)
        expected = group["slots"] if group else []
        actual = slot.get("child_slots") or []
        if not expected or sum(item["score_x100"] for item in expected) != slot.get("score_x100") or \
                [(item["template_slot_id"], item["kind"], item["score_x100"], item.get("material_group_id")) for item in expected] != [
                (item.get("template_slot_id"), item.get("kind"), item.get("score_x100"), item.get("material_group_id")) for item in actual] or \
                any(item.get("material_group_id") != slot.get("material_group_id") for item in actual):
            raise ValueError("共享材料题组与冻结模板的小题结构不一致")
    else:
        expected = section["slots"] or []
        match = next((item for item in expected if item["template_slot_id"] == slot.get("template_slot_id")), None)
        if not match or match.get("material_group_id") or slot.get("material_group_id") or \
                (match["kind"], match["score_x100"]) != (slot["kind"], slot["score_x100"]):
            raise ValueError("命题题槽与冻结模板的小题结构不一致")
