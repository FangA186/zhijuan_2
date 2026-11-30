"""Merge filtered and raw photo OCR rows so color-suppressed print lines return."""
from __future__ import annotations

from .image_geometry import gap_split

COVER_RATIO = 0.4
BACKBONE_CONFIDENCE = float("inf")


def _top_box(row):
    left, bottom, width, height = row["bbox"]
    return (left, 1 - bottom - height, left + width, 1 - bottom)


def _column(box, split):
    if split is None:
        return 0
    return 0 if (box[0] + box[2]) / 2 < split else 1


def _covered(box, confidence, boxes):
    """A raw row yields only to overlapping rows at least as confident, so a wide
    low-confidence handwriting box cannot swallow a clean print line."""
    area = (box[2] - box[0]) * (box[3] - box[1])
    if area <= 0:
        return True
    for other, other_confidence in boxes:
        if other_confidence < confidence:
            continue
        left, top = max(box[0], other[0]), max(box[1], other[1])
        right, bottom = min(box[2], other[2]), min(box[3], other[3])
        if right > left and bottom > top and (right - left) * (bottom - top) >= COVER_RATIO * area:
            return True
    return False


def _clamped(row):
    """Raw-run boxes may poke past the photo edge; clamp or drop before rendering."""
    left, bottom, width, height = row["bbox"]
    left, bottom = max(0.0, left), max(0.0, bottom)
    width, height = min(width, 1 - left), min(height, 1 - bottom)
    if width <= 0 or height <= 0:
        return None
    return dict(row, bbox=[left, bottom, width, height])


def merge_ocr_rows(filtered_rows, raw_rows, width, height):
    """Keep filtered rows as the backbone; fill position-uncovered gaps from the
    raw full-image run, inserted in per-column top-down reading order."""
    merged = [dict(row, row_source="color_filtered") for row in filtered_rows]
    if not raw_rows:
        return merged
    splits = [item for item in gap_split(filtered_rows, width, height) if item["axis"] == 0]
    split = splits[0]["bbox"][2] / width if splits else None
    covered = [(_top_box(row), BACKBONE_CONFIDENCE) for row in filtered_rows]
    for raw_row in sorted(raw_rows, key=lambda item: _top_box(item)[1]):
        row = _clamped(raw_row)
        if row is None:
            continue
        box = _top_box(row)
        confidence = float(row.get("confidence", 0.0))
        if _covered(box, confidence, covered):
            continue
        index = len(merged)
        for position, existing in enumerate(merged):
            if (_column(_top_box(existing), split) == _column(box, split)
                    and _top_box(existing)[1] > box[1]):
                index = position
                break
        merged.insert(index, dict(row, row_source="raw_full_image"))
        covered.append((box, confidence))
    return merged
