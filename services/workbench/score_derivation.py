"""Fill leaf scores only when a section total is known and leaves have none.

This is a deterministic fallback for source papers that print only a section
total ("本题共4小题，共52分") without per-question scores. Equal split with the
remainder on the last leaf is used, and every derived section is reported so the
teacher sees that the split is inferred, never authoritative.
"""


def _leaves(question):
    children = question.get("children") or []
    return [leaf for child in children for leaf in _leaves(child)] if children else [question]


def derive_section_scores(sections):
    derived = []
    for section in sections or []:
        total = section.get("score_x100")
        if type(total) is not int or total <= 0:
            continue
        leaves = [leaf for question in section.get("questions") or [] for leaf in _leaves(question)]
        assigned = [leaf for leaf in leaves if type(leaf.get("score_x100")) is int]
        missing = [leaf for leaf in leaves if leaf.get("score_x100") is None]
        if not missing:
            continue
        remaining = total - sum(leaf["score_x100"] for leaf in assigned)
        if remaining < len(missing):
            continue
        base, extra = divmod(remaining, len(missing))
        for index, leaf in enumerate(missing):
            leaf["score_x100"] = base + (extra if index == len(missing) - 1 else 0)
        derived.append({"section": section.get("title") or section.get("id"),
                        "count": len(missing), "total_x100": remaining,
                        "rule": "EQUAL_SPLIT_REMAINDER_LAST"})
    return derived
