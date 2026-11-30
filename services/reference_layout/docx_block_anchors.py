"""Anchor DOCX paragraph blocks to rendered PDF lines without inventing geometry.

Exact single-line containment stays the primary rule. When a paragraph wraps over
several rendered lines, the block is anchored only if one forward, contiguous run
of lines reproduces its whole text; anything ambiguous stays unlocated so the
layout keeps its explicit gap.
"""

import re


def _norm(value):
    return "".join(str(value or "").split())


def _union(rows):
    xs = [row["bbox"][0] for row in rows]
    ys = [row["bbox"][1] for row in rows]
    x1 = [row["bbox"][2] for row in rows]
    y1 = [row["bbox"][3] for row in rows]
    return {"x": min(xs), "y": min(ys), "width": max(x1) - min(xs), "height": max(y1) - min(ys)}


def _line_rows(bbox_pages):
    rows = []
    for page_number, page in enumerate(bbox_pages, 1):
        for index, line in enumerate(page["lines"]):
            text = _norm(line.get("text"))
            if not text:
                continue
            rows.append({"page": page_number, "index": index, "text": text,
                         "bbox": line["bbox"]})
    rows.sort(key=lambda row: (row["page"], row["bbox"][1], row["bbox"][0]))
    return rows


def _after(rows, cursor):
    if cursor is None:
        return rows
    return [row for row in rows
            if (row["page"], row["bbox"][1], row["bbox"][0]) >= cursor]


def _runs(rows, text):
    """Every contiguous run of forward lines whose joined text equals the block text."""
    minimum = 2 if len(text) >= 12 else min(4, len(text))
    found = []
    for start in range(len(rows)):
        if len(rows[start]["text"]) < minimum or not text.startswith(rows[start]["text"]):
            continue
        joined, members = "", []
        for row in rows[start:start + 12]:
            joined += row["text"]
            members.append(row)
            if joined == text:
                found.append(members)
                break
            if not text.startswith(joined):
                break
    return found


_OPTION_MARK = re.compile(r'[A-D][.．、]')
_FIGURE_MARK = re.compile(r'（第\d+题图）')


def _segments(text):
    """Split an option run or a caption run into its printed pieces, in order."""
    for mark in (_OPTION_MARK, _FIGURE_MARK):
        positions = [match.start() for match in mark.finditer(text)]
        if len(positions) >= 2 and positions[0] == 0:
            return [text[start:end] for start, end in zip(positions, positions[1:] + [len(text)])]
    return []


def _segment_rows(rows, text):
    parts = [_norm(part) for part in _segments(text)]
    if len(parts) < 2 or any(not part for part in parts):
        return []
    chosen, start = [], 0
    for part in parts:
        found = [(index, row) for index, row in enumerate(rows[start:], start)
                 if part == row["text"] or part in row["text"]]
        if len(found) != 1:
            return []
        index, row = found[0]
        chosen.append(row)
        start = index + 1
    return chosen


def _table_texts(block):
    texts = []
    for row in block.get("rows") or []:
        for cell in row:
            value = _norm(cell)
            if len(value) >= 2:
                texts.append(value)
    return texts


def anchor_blocks(blocks, bbox_pages):
    """Return ({block_source_id: [line rows]}, unlocated_count)."""
    rows = _line_rows(bbox_pages)
    anchors, cursor, unlocated = {}, None, 0
    for block in blocks:
        if block.get("page"):
            continue
        text = _norm(block.get("text"))
        if block.get("type") == "table":
            candidates = []
            for cell in _table_texts(block):
                candidates.extend(row for row in _after(rows, cursor) if cell in row["text"])
                if candidates:
                    break
        elif len(text) >= 4:
            exact = [row for row in _after(rows, cursor) if text in row["text"]]
            if len(exact) > 1:
                equal = [row for row in exact if row["text"] == text]
                # A long paragraph repeated verbatim is almost always the next
                # question of the same shape; short labels stay ambiguous.
                exact = [equal[0]] if len(text) >= 8 and equal else equal
            candidates = exact if len(exact) == 1 else []
            if not candidates:
                forward = _after(rows, cursor)
                segments = _segment_rows(forward, text)
                if segments:
                    candidates = segments
                else:
                    runs = _runs(forward, text)
                    candidates = runs[0] if len(runs) == 1 else []
        else:
            candidates = []
        if not candidates:
            unlocated += 1
            continue
        anchors[block["source_id"]] = candidates
        last = candidates[-1]
        cursor = (last["page"], last["bbox"][1], last["bbox"][0])
    return anchors, unlocated


def anchor_bbox(candidates):
    return _union(candidates)
