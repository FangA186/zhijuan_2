"""Validate compact map references and its section/question tree."""
from services.agent_runtime.validation.schema_validator import validate_template_parse_mapping
from .validation import DocumentUnconfirmable


def check_mapping(mapping, template_id, aliases):
    validate_template_parse_mapping(mapping)
    if mapping["template_id"] != template_id:
        raise DocumentUnconfirmable("模板解析映射template_id不匹配")
    nodes = {node["id"]: node for node in mapping["nodes"]}
    if len(nodes) != len(mapping["nodes"]):
        raise DocumentUnconfirmable("模板解析映射包含重复节点")
    assignments = {}

    def assign(ids, destination, node_id=None, math_ids=()):
        if set(math_ids) - set(ids):
            raise DocumentUnconfirmable("公式来源映射必须属于同一节点")
        for alias in ids:
            if alias in assignments:
                raise DocumentUnconfirmable("同一原文来源被重复映射")
            assignments[alias] = (destination, node_id, alias in math_ids)

    assign(mapping["document_source_ids"], "document")
    for node in nodes.values():
        assign(node["source_ids"], "node", node["id"], node["math_source_ids"])
    for answer in mapping["answer_sources"]:
        assign(answer["source_ids"], "answer", answer["question_id"], answer["math_source_ids"])
    assign(mapping["unclassified_source_ids"], "unclassified")
    if set(assignments) != set(aliases):
        raise DocumentUnconfirmable("模板解析映射未逐段覆盖输入来源")
    _validate_nodes(nodes)
    for destination, node_id, _is_math in assignments.values():
        node = nodes.get(node_id)
        if destination in {"node", "answer"} and not node:
            raise DocumentUnconfirmable("来源映射指向不存在的结构节点")
        if destination == "answer" and node["kind"] != "question":
            raise DocumentUnconfirmable("答案来源必须关联具体题目")
        if destination in {"document", "unclassified"} and node_id is not None:
            raise DocumentUnconfirmable("来源映射不应包含结构节点")
    return nodes, assignments


def _validate_nodes(nodes):
    orders = set()
    for node in nodes.values():
        parent = nodes.get(node["parent_id"])
        kind = node["kind"]
        if node["parent_id"] is not None and parent is None:
            raise DocumentUnconfirmable("模板解析节点引用了不存在的父节点")
        allowed = {"section": {None}, "material": {"section"},
                   "question": {"section", "question"}, "option": {"question"}}[kind]
        if (parent["kind"] if parent else None) not in allowed:
            raise DocumentUnconfirmable("模板解析节点父子关系无效")
        key = (node["parent_id"], kind, node["order"])
        if key in orders:
            raise DocumentUnconfirmable("模板解析同级节点顺序重复")
        orders.add(key)
        if kind == "question" and parent and parent["kind"] == "question" \
                and parent["question_kind"] != "material_group":
            raise DocumentUnconfirmable("非材料组题目不能包含子题")
    for node in nodes.values():
        current, trail = node, set()
        while current["kind"] != "section":
            if current["id"] in trail or current["parent_id"] is None:
                raise DocumentUnconfirmable("模板解析节点无法到达所属大题")
            trail.add(current["id"])
            current = nodes[current["parent_id"]]
    materials = {key for key, value in nodes.items() if value["kind"] == "material"}
    for node in nodes.values():
        if set(node["material_ids"]) - materials:
            raise DocumentUnconfirmable("题目引用了不存在的材料节点")
