"""Bind every generated shared-material child to its frozen blueprint slot."""


def matches_frozen_group(public: dict, slot: dict) -> bool:
    group_id = slot.get("material_group_id")
    children = public.get("children", [])
    frozen = slot.get("child_slots", [])
    if (not group_id or not isinstance(children, list) or not isinstance(frozen, list)
            or not frozen or len(children) != len(frozen)):
        return False
    for key in ("section_id", "section_title", "section_order", "order", "template_slot_id"):
        if public.get(key) != slot.get(key):
            return False
    if (public.get("material_group_id") != group_id
            or group_id not in public.get("material_ids", [])):
        return False
    for index, (question, source) in enumerate(zip(children, frozen, strict=True), 1):
        if not isinstance(question, dict) or not isinstance(source, dict):
            return False
        if (question.get("local_id") != f"{public['local_id']}.{index}"
                or question.get("kind") != source.get("kind")
                or question.get("score_x100") != source.get("score_x100")
                or question.get("order") != source.get("order")
                or question.get("template_slot_id") != source.get("template_slot_id")
                or source.get("material_group_id") != group_id
                or question.get("material_group_id") != group_id
                or group_id not in question.get("material_ids", [])):
            return False
    return True
