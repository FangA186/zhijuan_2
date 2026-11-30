"""Expand high-level curriculum unit/chapter ranges into concrete leaf knowledge points."""
from __future__ import annotations

import re
from typing import List
from services.curriculum import curriculum_service

_NUM_MAP = {
    "一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10,
    "1": 1, "2": 2, "3": 3, "4": 4, "5": 5, "6": 6, "7": 7, "8": 8, "9": 9, "10": 10,
}
_CHAPTER_RE = re.compile(r"^第[一二三四五六七八九十百\d]+[章单元]")
_PREFIX_RE = re.compile(r"^第[一二三四五六七八九十\d]+[框课节]\s*")


def _get_leaf_titles(nodes: list[dict]) -> list[str]:
    leaves = []
    for n in nodes:
        children = n.get("child_nodes") or []
        if children:
            leaves.extend(_get_leaf_titles(children))
        else:
            t = (n.get("title") or "").strip()
            clean = _PREFIX_RE.sub("", t).strip()
            if clean and not _CHAPTER_RE.match(clean):
                leaves.append(clean)
    return leaves


def resolve_curriculum_topics(material_id: str | None, scope_input: List[str]) -> List[str]:
    """Resolve unit/chapter ranges to concrete leaf knowledge points to satisfy planner constraints."""
    if not material_id or not scope_input:
        return scope_input

    tree = curriculum_service.repo.get_chapter_tree(material_id)
    if not tree:
        return scope_input

    text = " ".join(scope_input)
    unit_nums: list[int] = []

    # Check for unit ranges like 第一单元至第二单元, 第一单元到第二单元, 第1-2单元
    range_match = re.search(r"第([一二三四五六七八九十\d]+)[单元章].{0,4}(?:至|到|[-~—])(?:第)?([一二三四五六七八九十\d]+)[单元章]", text)
    if range_match:
        s_val = _NUM_MAP.get(range_match.group(1), 1)
        e_val = _NUM_MAP.get(range_match.group(2), s_val)
        unit_nums = list(range(s_val, e_val + 1))
    else:
        for m in re.finditer(r"第([一二三四五六七八九十\d]+)[单元章]", text):
            v = _NUM_MAP.get(m.group(1))
            if v and v not in unit_nums:
                unit_nums.append(v)

    selected_nodes = []
    if unit_nums:
        for idx, unit in enumerate(tree, 1):
            if idx in unit_nums:
                selected_nodes.append(unit)
    leaves = _get_leaf_titles(selected_nodes)
    # A named poem selects that leaf, not the rest of its containing unit.
    explicit_titles = {
        part.strip() for value in scope_input
        for part in re.split(r"[、，,；;：:+\n《》]", value) if part.strip()
    }
    leaves.extend(title for title in _get_leaf_titles(tree) if title in explicit_titles)
    # Deduplicate while preserving order
    seen = set()
    result = []
    for item in leaves:
        if item not in seen:
            seen.add(item)
            result.append(item)
    return result if result else scope_input
