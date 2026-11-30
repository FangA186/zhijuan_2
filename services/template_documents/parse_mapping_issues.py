"""Attach explicit review issues for missing AI-identified structure fields."""


def add_mapping_issues(document, mapping, assignments, aliases):
    fields = [(document["document"]["id"], "title", mapping["document_title"]),
        (document["document"]["id"], "duration_minutes", mapping["duration_minutes"]),
        (document["document"]["id"], "total_score_x100", mapping["total_score_x100"])]
    for node in mapping["nodes"]:
        if node["kind"] == "section":
            fields.extend(((node["id"], "title", node["title"]),
                           (node["id"], "score_x100", node["score_x100"])))
        elif node["kind"] == "question":
            fields.extend((node["id"], key, node[field]) for key, field in
                (("number_label", "label"), ("question_kind", "question_kind"), ("score_x100", "score_x100")))
    for node_id, field, value in fields:
        if value is not None and value != "":
            continue
        source_ids = document["document"]["source_ids"] if node_id == document["document"]["id"] else [
            aliases[alias] for alias in aliases
            if assignments[alias][0] == "node" and assignments[alias][1] == node_id]
        document["unresolved"].append({"id": f"field:{node_id}:{field}", "kind": "field",
            "node_id": node_id, "field": field, "reason": "此结构字段需要教师核对。",
            "source_ids": source_ids})
