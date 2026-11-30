"""Recognize printable-looking numeric labels as unconfirmed source anchors."""
from __future__ import annotations

import re

MAIN = re.compile(r"^\s*(?:第\s*)?(\d{1,2})\s*[.、．]", re.UNICODE)
SUB = re.compile(r"^\s*[（(](\d{1,2})[）)]", re.UNICODE)


def label_candidate(text, current_parent=None):
    main = MAIN.match(text)
    if main:
        value = main.group(1)
        return {"printed_label": value, "parent_label": None,
                "question_ref": f"q{value}", "next_parent": value}
    sub = SUB.match(text)
    if sub:
        value = sub.group(1)
        return {"printed_label": f"({value})", "parent_label": current_parent,
                "question_ref": f"q{current_parent}.{value}" if current_parent else None,
                "next_parent": current_parent}
    return {"printed_label": None, "parent_label": current_parent,
            "question_ref": None, "next_parent": current_parent}
